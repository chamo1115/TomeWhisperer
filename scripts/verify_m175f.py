#!/usr/bin/env python3
"""Spot-check M1.75f catalog tags on JSONL or books_ol."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DEFAULT_JSONL = ROOT / "data" / "books_catalog_ol.jsonl"


def load_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def print_stats(rows: list[dict]) -> None:
    origins = Counter(r.get("work_origin") or "missing" for r in rows)
    franchises = Counter(r.get("franchise_key") for r in rows if r.get("franchise_key"))
    versions = Counter(r.get("enrichment_version") or "missing" for r in rows)
    mg = sum(1 for r in rows if r.get("target_audience") == "Middle Grade")

    print(f"Rows: {len(rows)}")
    print(f"Middle Grade: {mg}")
    print("work_origin:", dict(origins))
    print("Top franchises:", franchises.most_common(10))
    print("enrichment_version:", dict(versions.most_common(5)))

    samples = [
        ("Star Wars", lambda r: (r.get("franchise_key") == "star_wars")),
        ("Harry Potter", lambda r: r.get("franchise_key") == "harry_potter"),
        ("Dune", lambda r: (r.get("title") or "").lower() == "dune"),
    ]
    print("\nSamples:")
    for label, pred in samples:
        hit = next((r for r in rows if pred(r)), None)
        if not hit:
            print(f"  {label}: not found")
            continue
        print(
            f"  {label}: origin={hit.get('work_origin')} "
            f"franchise={hit.get('franchise_key')} "
            f"audience={hit.get('target_audience')} "
            f"version={hit.get('enrichment_version')}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify M1.75f IP tags")
    parser.add_argument("--jsonl", type=Path, default=DEFAULT_JSONL)
    args = parser.parse_args()
    if not args.jsonl.exists():
        print(f"Missing {args.jsonl}; run hygiene_catalog_ol.py first.")
        sys.exit(1)
    print_stats(load_jsonl(args.jsonl))


if __name__ == "__main__":
    main()
