#!/usr/bin/env python3
"""
M1.75 / M2b benchmark stub: holdout read-list evaluation.

Provide a JSON file with:
  { "train": [{"title": "...", "author": "..."}, ...],
    "holdout": [{"title": "...", "author": "..."}, ...] }

Logs train titles into read list (custom entries), runs recommend, checks overlap with holdout works.
Full oooomph scoring belongs in M2b; this script is a starting harness.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.store import Store, get_db_path
from app.work_match import normalize_work_key


async def run_eval(holdout_path: Path, phone: str, db_path: Path) -> None:
    data = json.loads(holdout_path.read_text(encoding="utf-8"))
    train = data.get("train") or []
    holdout = data.get("holdout") or []
    holdout_keys = {
        normalize_work_key(h["title"], h.get("author")) for h in holdout if h.get("title")
    }

    store = Store(db_path)
    await store.init_schema()

    # Placeholder: user should load train into read list before running recommend via CLI.
    print(f"Train entries: {len(train)}")
    print(f"Holdout works: {len(holdout_keys)}")
    print("Next: log train books for", phone, "then run recommend and compare picks to holdout keys.")
    print("Implement scoring in M2b after experiential facets exist.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("holdout_json", type=Path)
    parser.add_argument("--phone", default="+15550000001")
    parser.add_argument("--db", type=Path, default=None)
    args = parser.parse_args()
    asyncio.run(run_eval(args.holdout_json, args.phone, args.db or get_db_path()))


if __name__ == "__main__":
    main()
