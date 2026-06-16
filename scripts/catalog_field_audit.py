#!/usr/bin/env python3
"""M1.75b: report field coverage on books_ol for M2b input-contract planning."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.store import Store, get_db_path

CANDIDATE_FIELDS = (
    "description",
    "subjects",
    "genres",
    "first_publish_year",
    "avg_rating",
    "isbn13",
    "raw_source_json",
)


async def audit(db_path: Path) -> dict:
    store = Store(db_path)
    await store.init_schema()
    report: dict = {"table": "books_ol", "fields": {}, "total": 0}

    async with store.connection() as conn:
        cur = await conn.execute("SELECT COUNT(*) AS cnt FROM books_ol")
        report["total"] = (await cur.fetchone())["cnt"]

        for field in CANDIDATE_FIELDS:
            cur = await conn.execute(
                f"""
                SELECT COUNT(*) AS filled FROM books_ol
                WHERE {field} IS NOT NULL AND TRIM(CAST({field} AS TEXT)) != ''
                """
            )
            filled = (await cur.fetchone())["filled"]
            pct = (100.0 * filled / report["total"]) if report["total"] else 0.0
            report["fields"][field] = {"filled": filled, "pct": round(pct, 1)}

        cur = await conn.execute(
            """
            SELECT COUNT(*) AS cnt FROM books_ol
            WHERE description IS NOT NULL AND LENGTH(description) >= 120
            """
        )
        long_desc = (await cur.fetchone())["cnt"]
        report["description_len_ge_120"] = long_desc

    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON report path")
    args = parser.parse_args()

    report = asyncio.run(audit(args.db or get_db_path()))
    text = json.dumps(report, indent=2)
    print(text)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
        print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
