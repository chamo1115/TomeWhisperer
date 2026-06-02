#!/usr/bin/env python3
"""One-time setup: create tables, load CSV, generate embeddings."""

from __future__ import annotations

import argparse
import asyncio
import csv
import sys
from pathlib import Path

import numpy as np
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

from app.embedder import book_embed_text, embed_text, get_embedding_model
from app.store import Store, embedding_to_blob, get_db_path

DEFAULT_JSONL = ROOT / "data" / "books_catalog.jsonl"
DEFAULT_CSV = ROOT / "data" / "goodreads_10k.csv"  # legacy; use JSONL


def _pick(row: dict, *keys: str, default: str = "") -> str:
    for key in keys:
        if key in row and row[key] not in (None, ""):
            return str(row[key]).strip()
    return default


def _parse_float(val: str) -> float | None:
    try:
        return float(val) if val else None
    except ValueError:
        return None


def _parse_int(val: str) -> int | None:
    try:
        return int(float(val)) if val else None
    except ValueError:
        return None


def load_csv_rows(csv_path: Path) -> list[dict]:
    with csv_path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    if not rows:
        raise SystemExit(f"No rows found in {csv_path}")
    return rows


def load_jsonl_rows(jsonl_path: Path) -> list[dict]:
    import json

    rows: list[dict] = []
    with jsonl_path.open(encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    if not rows:
        raise SystemExit(f"No rows found in {jsonl_path}")
    return rows


def row_to_book(row: dict, idx: int) -> dict:
    book_id = _parse_int(_pick(row, "bookID", "book_id", "id")) or (idx + 1)
    goodreads_id = _parse_int(_pick(row, "goodreads_id", "bookID", "book_id"))
    title = _pick(row, "title", "Title") or f"Untitled {book_id}"
    author = _pick(row, "author", "Author", "authors") or "Unknown"
    isbn13 = _pick(row, "isbn13", "isbn", "ISBN13", "ISBN")
    genres = _pick(row, "genres", "genre", "Genres")
    avg_rating = _parse_float(_pick(row, "average_rating", "avg_rating", "rating"))
    page_count = _parse_int(_pick(row, "num_pages", "page_count", "pages"))
    description = _pick(row, "description", "summary", "desc", "Description")

    return {
        "id": book_id,
        "goodreads_id": goodreads_id,
        "title": title,
        "author": author,
        "isbn13": isbn13 or None,
        "genres": genres or None,
        "avg_rating": avg_rating,
        "page_count": page_count,
        "description": description or None,
    }


async def init_db(csv_path: Path, db_path: Path | None = None, batch_size: int = 100) -> None:
    rows = load_csv_rows(csv_path)
    print(f"Loading {len(rows)} books from {csv_path.name}...")
    await init_db_from_rows(rows, db_path, batch_size)


async def init_db_jsonl(jsonl_path: Path, db_path: Path | None = None, batch_size: int = 100) -> None:
    rows = load_jsonl_rows(jsonl_path)
    print(f"Loading {len(rows)} books from {jsonl_path.name}...")
    await init_db_from_rows(rows, db_path, batch_size)


async def init_db_from_rows(rows: list[dict], db_path: Path | None = None, batch_size: int = 100) -> None:
    store = Store(db_path)
    await store.init_schema()

    get_embedding_model()

    async with store.connection() as conn:
        # User read/want lists reference books(id). Deleting all books would violate
        # FK constraints. IDs are stable Goodreads book_ids — safe to swap catalog
        # with FK checks off; lists keep working when those IDs exist in the new file.
        await conn.execute("PRAGMA foreign_keys = OFF")
        await conn.execute("DELETE FROM books")
        await conn.commit()

        books = [row_to_book(row, i) for i, row in enumerate(rows)]
        for start in range(0, len(books), batch_size):
            batch = books[start : start + batch_size]
            texts = [
                book_embed_text(b["title"], b["author"], b["genres"] or "", b["description"] or "")
                for b in batch
            ]
            model = get_embedding_model()
            vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)

            for book, vec in zip(batch, vectors):
                blob = embedding_to_blob(np.asarray(vec, dtype=np.float32))
                await conn.execute(
                    """
                    INSERT INTO books
                        (id, goodreads_id, title, author, isbn13, genres, avg_rating, page_count, description, embedding)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        book["id"],
                        book["goodreads_id"],
                        book["title"],
                        book["author"],
                        book["isbn13"],
                        book["genres"],
                        book["avg_rating"],
                        book["page_count"],
                        book["description"],
                        blob,
                    ),
                )
            await conn.commit()
            print(f"  embedded {min(start + batch_size, len(books))}/{len(books)}")

        await conn.execute("PRAGMA foreign_keys = ON")
        await conn.commit()

    count = await store.count_books()
    print(f"Done — {count} books in {store.db_path}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Initialize TomeWhisperer database from books_catalog.jsonl (or legacy CSV)"
    )
    parser.add_argument(
        "--jsonl",
        type=Path,
        default=DEFAULT_JSONL,
        help=f"Path to pruned JSONL from prune_goodreads.py (default: {DEFAULT_JSONL})",
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=None,
        help="Optional legacy CSV path (overrides --jsonl)",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=None,
        help="SQLite database path (default: DATABASE_PATH env or data/tomewhisperer.db)",
    )
    args = parser.parse_args()

    db_path = args.db or get_db_path()

    if args.csv:
        if not args.csv.exists():
            raise SystemExit(f"CSV not found: {args.csv}")
        asyncio.run(init_db(args.csv, db_path))
        return

    jsonl_path = args.jsonl
    if not jsonl_path.exists():
        raise SystemExit(
            f"JSONL not found: {jsonl_path}\n"
            "Generate it with:\n"
            "  python scripts/prune_goodreads.py"
        )
    asyncio.run(init_db_jsonl(jsonl_path, db_path))


if __name__ == "__main__":
    main()
