#!/usr/bin/env python3
"""Fetch English fiction works from Open Library and write books_catalog_ol.jsonl."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

from app.openlibrary_client import enrich_work, search_fiction_works

DEFAULT_OUT = ROOT / "data" / "books_catalog_ol.jsonl"


def _load_completed_keys(path: Path) -> set[str]:
    """Keys already written to JSONL (for --resume)."""
    if not path.exists():
        return set()
    done: set[str] = set()
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            key = row.get("ol_work_key")
            if key:
                done.add(str(key))
    return done


def _append_row(path: Path, row: dict) -> None:
    payload = dict(row)
    if isinstance(payload.get("raw_source_json"), dict):
        payload["raw_source_json"] = json.dumps(payload["raw_source_json"], ensure_ascii=False)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")
        f.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest Open Library fiction works (one row per work)")
    parser.add_argument(
        "--max-works",
        type=int,
        default=5000,
        help="Maximum unique works to fetch (default: 5000 prototype slice)",
    )
    parser.add_argument(
        "--min-year",
        type=int,
        default=1990,
        help="Skip works with first_publish_year before this (default: 1990)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT,
        help=f"Output JSONL path (default: {DEFAULT_OUT})",
    )
    parser.add_argument(
        "--rate-limit",
        type=float,
        default=0.25,
        help="Seconds between OL API calls during enrichment (default: 0.25)",
    )
    parser.add_argument(
        "--skip-enrich",
        action="store_true",
        help="Only write search results (faster; thinner descriptions)",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Append to existing JSONL and skip ol_work_keys already written",
    )
    args = parser.parse_args()

    print(f"Searching Open Library (fiction, English, max={args.max_works})...")
    seeds = search_fiction_works(
        max_works=args.max_works,
        min_year=args.min_year,
        rate_limit_s=args.rate_limit,
    )
    print(f"  found {len(seeds)} unique works")

    now = datetime.now(timezone.utc).isoformat()
    args.out.parent.mkdir(parents=True, exist_ok=True)

    completed = _load_completed_keys(args.out) if args.resume else set()
    if args.resume and completed:
        print(f"  resuming: {len(completed)} rows already in {args.out.name}")
    elif not args.skip_enrich and not args.resume and args.out.exists():
        args.out.unlink()

    written = 0
    skipped = 0

    if args.skip_enrich:
        mode = "a" if args.resume else "w"
        with args.out.open(mode, encoding="utf-8") as f:
            for seed in seeds:
                key = seed.get("ol_work_key")
                if key in completed:
                    skipped += 1
                    continue
                search_doc = seed.pop("search_doc", {})
                row = {
                    **seed,
                    "language_code": "eng",
                    "ingested_at": now,
                    "updated_at": now,
                    "raw_source_json": json.dumps({"search_doc": search_doc}, ensure_ascii=False),
                }
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                written += 1
    else:
        with httpx.Client(
            timeout=30.0,
            headers={"User-Agent": "TomeWhisperer/0.1 (catalog-ingest)"},
            follow_redirects=True,
        ) as client:
            for i, seed in enumerate(seeds, 1):
                key = seed.get("ol_work_key")
                if key in completed:
                    skipped += 1
                    continue
                row = enrich_work(client, seed, args.rate_limit)
                row["language_code"] = "eng"
                row["ingested_at"] = now
                row["updated_at"] = now
                if not isinstance(row.get("raw_source_json"), dict):
                    row["raw_source_json"] = {"search_doc": seed.get("search_doc", {})}
                _append_row(args.out, row)
                completed.add(row.get("ol_work_key") or key or "")
                written += 1
                if written % 50 == 0:
                    print(f"  enriched {written} new ({i}/{len(seeds)} scanned, {skipped} skipped)")

    total = len(_load_completed_keys(args.out))
    print(f"Wrote {written} new rows ({skipped} skipped); {total} total in {args.out}")
    print("Next: python scripts/init_db_ol.py")


if __name__ == "__main__":
    main()
