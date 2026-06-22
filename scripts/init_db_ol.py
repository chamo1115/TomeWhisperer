#!/usr/bin/env python3
"""Load books_catalog_ol.jsonl into books_ol with embeddings (parallel to Goodreads catalog)."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

from app.author_normalize import normalize_catalog_row_authors
from app.catalog_text_hygiene import sanitize_catalog_row
from app.books_ol_enrichment import ENRICHMENT_DB_COLUMNS, extract_enrichment_for_db
from app.embedder import catalog_embed_text, get_embedding_model
from app.store import Store, embedding_to_blob, get_db_path
from app.subject_clean import apply_clean_genres_subjects, strip_spam_description

DEFAULT_JSONL = ROOT / "data" / "books_catalog_ol.jsonl"

_ENRICHMENT_COLS_SQL = ", ".join(ENRICHMENT_DB_COLUMNS)
_ENRICHMENT_PLACEHOLDERS = ", ".join("?" * len(ENRICHMENT_DB_COLUMNS))
_ENRICHMENT_UPDATE = ", ".join(f"{col}=excluded.{col}" for col in ENRICHMENT_DB_COLUMNS)


def load_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    if not rows:
        raise SystemExit(f"No rows in {path}")
    return rows


async def init_books_ol(
    jsonl_path: Path,
    db_path: Path | None = None,
    batch_size: int = 64,
    *,
    replace: bool = True,
) -> None:
    rows = load_jsonl(jsonl_path)
    print(f"Loading {len(rows)} Open Library works from {jsonl_path.name}...")

    store = Store(db_path)
    await store.init_schema()
    get_embedding_model()

    now = datetime.now(timezone.utc).isoformat()
    enriched_count = 0

    async with store.connection() as conn:
        if replace:
            await conn.execute("DELETE FROM books_ol")
            await conn.commit()

        for start in range(0, len(rows), batch_size):
            batch = rows[start : start + batch_size]
            texts = [catalog_embed_text(r) for r in batch]
            model = get_embedding_model()
            vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)

            for row, vec in zip(batch, vectors):
                row = sanitize_catalog_row(
                    normalize_catalog_row_authors(apply_clean_genres_subjects(row))
                )
                row["description"] = strip_spam_description(row.get("description"))
                raw = row.get("raw_source_json")
                if isinstance(raw, dict):
                    raw = json.dumps(raw, ensure_ascii=False)

                publish_date = row.get("publish_date")
                if not publish_date and row.get("first_publish_year"):
                    publish_date = str(row["first_publish_year"])

                enrichment = extract_enrichment_for_db(row)
                if enrichment.get("search_text_blob") or enrichment.get("llm_pitch_snippet"):
                    enriched_count += 1

                blob = embedding_to_blob(np.asarray(vec, dtype=np.float32))
                await conn.execute(
                    f"""
                    INSERT INTO books_ol (
                        ol_work_key, title, author, isbn13, genres, subjects,
                        avg_rating, page_count, description, language_code,
                        publish_date, first_publish_year,
                        source, source_id, source_priority,
                        ingested_at, updated_at, raw_source_json, embedding,
                        {_ENRICHMENT_COLS_SQL}
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, {_ENRICHMENT_PLACEHOLDERS})
                    ON CONFLICT(ol_work_key) DO UPDATE SET
                        title=excluded.title,
                        author=excluded.author,
                        isbn13=excluded.isbn13,
                        genres=excluded.genres,
                        subjects=excluded.subjects,
                        avg_rating=excluded.avg_rating,
                        description=excluded.description,
                        publish_date=excluded.publish_date,
                        first_publish_year=excluded.first_publish_year,
                        updated_at=excluded.updated_at,
                        raw_source_json=excluded.raw_source_json,
                        embedding=excluded.embedding,
                        {_ENRICHMENT_UPDATE}
                    """,
                    (
                        row["ol_work_key"],
                        row.get("title") or "Untitled",
                        row.get("author") or "Unknown",
                        row.get("isbn13"),
                        row.get("genres"),
                        row.get("subjects"),
                        row.get("avg_rating"),
                        row.get("page_count"),
                        row.get("description"),
                        row.get("language_code") or "eng",
                        publish_date,
                        row.get("first_publish_year"),
                        row.get("source") or "openlibrary",
                        row.get("source_id") or row["ol_work_key"],
                        row.get("source_priority") or 1,
                        row.get("ingested_at") or now,
                        row.get("updated_at") or now,
                        raw,
                        blob,
                        *[enrichment[col] for col in ENRICHMENT_DB_COLUMNS],
                    ),
                )
            await conn.commit()
            print(f"  embedded {min(start + batch_size, len(rows))}/{len(rows)}")

    async with store.connection() as conn:
        cur = await conn.execute("SELECT COUNT(*) AS cnt FROM books_ol")
        count = (await cur.fetchone())["cnt"]
        cur = await conn.execute(
            """
            SELECT COUNT(*) AS cnt FROM books_ol
            WHERE search_text_blob IS NOT NULL AND TRIM(search_text_blob) != ''
            """
        )
        with_blob = (await cur.fetchone())["cnt"]
    print(f"Done — {count} rows in books_ol ({store.db_path})")
    print(f"Enrichment columns populated on {with_blob} rows (JSONL signal on {enriched_count} upserts)")
    print("To test: set CATALOG_SOURCE=openlibrary in .env and restart the bot/CLI")


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize books_ol from Open Library JSONL")
    parser.add_argument("--jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--db", type=Path, default=None)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument(
        "--append",
        action="store_true",
        help="Upsert without deleting existing books_ol rows first",
    )
    args = parser.parse_args()

    if not args.jsonl.exists():
        raise SystemExit(
            f"JSONL not found: {args.jsonl}\n"
            "Run: python scripts/ingest_openlibrary.py"
        )

    asyncio.run(
        init_books_ol(
            args.jsonl,
            args.db or get_db_path(),
            batch_size=args.batch_size,
            replace=not args.append,
        )
    )


if __name__ == "__main__":
    main()
