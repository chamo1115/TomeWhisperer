#!/usr/bin/env python3
"""M1.75f: hygiene pass on books_catalog_ol.jsonl (titles, dedupe, IP tags, rules enrich)."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.catalog_hygiene_ol import hygiene_pass

DEFAULT_JSONL = ROOT / "data" / "books_catalog_ol.jsonl"


def load_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: Path, rows: list[dict]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    tmp.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description="M1.75f catalog hygiene on OL JSONL")
    parser.add_argument("--jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--dry-run", action="store_true", help="Print stats only; do not write")
    parser.add_argument("--no-backup", action="store_true")
    args = parser.parse_args()

    if not args.jsonl.exists():
        raise SystemExit(f"Not found: {args.jsonl}")

    rows = load_jsonl(args.jsonl)
    result = hygiene_pass(rows)
    stats = result["stats"]

    print("M1.75f catalog hygiene")
    for key, val in stats.items():
        print(f"  {key}: {val}")

    if args.dry_run:
        return

    if not args.no_backup:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = args.jsonl.with_name(f"{args.jsonl.stem}.pre_hygiene_{stamp}.jsonl")
        shutil.copy2(args.jsonl, backup)
        print(f"Backup: {backup}")

    write_jsonl(args.jsonl, result["rows"])
    print(f"Wrote {stats['output']} rows → {args.jsonl}")
    print("Next: python scripts/sync_ol_enrichment_to_db.py && python scripts/prune_db_ol_orphans.py")


if __name__ == "__main__":
    main()
