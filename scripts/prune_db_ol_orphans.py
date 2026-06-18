#!/usr/bin/env python3
"""Remove books_ol rows whose ol_work_key is no longer in the JSONL catalog."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.store import Store, get_db_path

DEFAULT_JSONL = ROOT / "data" / "books_catalog_ol.jsonl"


def load_keys(path: Path) -> set[str]:
    keys: set[str] = set()
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            key = row.get("ol_work_key")
            if key:
                keys.add(key)
    return keys


async def prune(jsonl: Path, db_path: Path) -> int:
    keys = load_keys(jsonl)
    store = Store(db_path)
    await store.init_schema()
    async with store.connection() as conn:
        cur = await conn.execute("SELECT ol_work_key FROM books_ol")
        db_keys = [row["ol_work_key"] for row in await cur.fetchall()]
        orphans = [k for k in db_keys if k and k not in keys]
        if not orphans:
            return 0
        placeholders = ",".join("?" * len(orphans))
        await conn.execute(
            f"DELETE FROM books_ol WHERE ol_work_key IN ({placeholders})",
            orphans,
        )
        await conn.commit()
    return len(orphans)


def main() -> None:
    parser = argparse.ArgumentParser(description="Prune books_ol rows missing from JSONL")
    parser.add_argument("--jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--db", type=Path, default=None)
    args = parser.parse_args()
    removed = asyncio.run(prune(args.jsonl, args.db or get_db_path()))
    print(f"Removed {removed} orphan books_ol row(s)")


if __name__ == "__main__":
    main()
