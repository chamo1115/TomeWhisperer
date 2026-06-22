#!/usr/bin/env python3
"""Sync books_ol enrichment from JSONL; re-embed only changed/new rows."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

import numpy as np
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

from app.books_ol_enrichment import ENRICHMENT_DB_COLUMNS, extract_enrichment_for_db
from app.author_normalize import normalize_catalog_row_authors
from app.catalog_text_hygiene import sanitize_catalog_row
from app.embedder import catalog_embed_text, get_embedding_model
from app.store import Store, embedding_to_blob, get_db_path

DEFAULT_JSONL = ROOT / "data" / "books_catalog_ol.jsonl"

ENRICHMENT_UPDATE_SQL = ", ".join(f"{col}=?" for col in ENRICHMENT_DB_COLUMNS)


def load_jsonl_map(path: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            key = row.get("ol_work_key")
            if key:
                out[key] = row
    return out


async def sync(jsonl: Path, db_path: Path, *, reembed_all: bool = False) -> None:
    rows_by_key = load_jsonl_map(jsonl)
    store = Store(db_path)
    await store.init_schema()
    get_embedding_model()

    updated = 0
    embedded = 0
    inserted = 0

    async with store.connection() as conn:
        cur = await conn.execute("SELECT ol_work_key FROM books_ol")
        existing = {row["ol_work_key"] for row in await cur.fetchall()}

        for key, row in rows_by_key.items():
            row = sanitize_catalog_row(normalize_catalog_row_authors(row))
            enrichment = extract_enrichment_for_db(row)
            values = [enrichment[col] for col in ENRICHMENT_DB_COLUMNS]

            if key in existing:
                await conn.execute(
                    """
                    UPDATE books_ol SET
                        title = ?,
                        author = ?,
                        description = ?,
                        genres = ?,
                        subjects = ?,
                        """
                    + ENRICHMENT_UPDATE_SQL
                    + " WHERE ol_work_key = ?",
                    (
                        row.get("title") or "Untitled",
                        row.get("author") or "Unknown",
                        row.get("description"),
                        row.get("genres"),
                        row.get("subjects"),
                        *values,
                        key,
                    ),
                )
                updated += 1
                version = enrichment.get("enrichment_version") or ""
                needs_embed = reembed_all or version.startswith("m1.75f")
                if needs_embed:
                    vec = get_embedding_model().encode(
                        [catalog_embed_text(row)],
                        normalize_embeddings=True,
                        show_progress_bar=False,
                    )[0]
                    blob = embedding_to_blob(np.asarray(vec, dtype=np.float32))
                    await conn.execute(
                        "UPDATE books_ol SET embedding = ? WHERE ol_work_key = ?",
                        (blob, key),
                    )
                    embedded += 1
            else:
                from app.subject_clean import apply_clean_genres_subjects, strip_spam_description

                row = sanitize_catalog_row(
                    normalize_catalog_row_authors(apply_clean_genres_subjects(row))
                )
                row["description"] = strip_spam_description(row.get("description"))
                vec = get_embedding_model().encode(
                    [catalog_embed_text(row)],
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )[0]
                blob = embedding_to_blob(np.asarray(vec, dtype=np.float32))
                publish_date = row.get("publish_date")
                if not publish_date and row.get("first_publish_year"):
                    publish_date = str(row["first_publish_year"])
                cols = (
                    "ol_work_key, title, author, isbn13, genres, subjects, avg_rating, page_count, "
                    "description, language_code, publish_date, first_publish_year, source, source_id, "
                    "source_priority, ingested_at, updated_at, embedding, "
                    + ", ".join(ENRICHMENT_DB_COLUMNS)
                )
                placeholders = ", ".join("?" * (18 + len(ENRICHMENT_DB_COLUMNS)))
                await conn.execute(
                    f"INSERT INTO books_ol ({cols}) VALUES ({placeholders})",
                    (
                        key,
                        row.get("title") or "Untitled",
                        row.get("author") or "Unknown",
                        row.get("isbn13"),
                        row.get("genres"),
                        row.get("subjects"),
                        row.get("avg_rating"),
                        row.get("page_count"),
                        row.get("description"),
                        row.get("language_code"),
                        publish_date,
                        row.get("first_publish_year"),
                        row.get("source") or "openlibrary",
                        row.get("source_id") or key,
                        row.get("source_priority"),
                        row.get("ingested_at"),
                        row.get("updated_at"),
                        blob,
                        *values,
                    ),
                )
                inserted += 1
                embedded += 1

        await conn.commit()

    print(f"Updated enrichment: {updated}")
    print(f"Re-embedded: {embedded}")
    print(f"Inserted new: {inserted}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync JSONL enrichment to books_ol")
    parser.add_argument("--jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--db", type=Path, default=None)
    parser.add_argument("--reembed-all", action="store_true")
    args = parser.parse_args()
    asyncio.run(sync(args.jsonl, args.db or get_db_path(), reembed_all=args.reembed_all))


if __name__ == "__main__":
    main()
