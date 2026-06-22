#!/usr/bin/env python3
"""Dedupe genres/subjects and light-clean descriptions in books_catalog_ol.jsonl."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.author_normalize import normalize_catalog_row_authors
from app.catalog_text_hygiene import sanitize_catalog_row
from app.subject_clean import apply_clean_genres_subjects, strip_spam_description

DEFAULT_IN = ROOT / "data" / "books_catalog_ol.jsonl"


def _subjects_from_row(row: dict) -> list[str] | str | None:
    """Prefer OL subject arrays in raw_source_json over comma-joined strings."""
    raw = row.get("raw_source_json")
    if raw:
        try:
            payload = json.loads(raw) if isinstance(raw, str) else raw
            for key in ("work", "search_doc"):
                block = payload.get(key) or {}
                subj = block.get("subjects") or block.get("subject")
                if subj:
                    return subj
        except (json.JSONDecodeError, TypeError, AttributeError):
            pass
    return row.get("subjects") or row.get("genres")


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean OL catalog JSONL in place")
    parser.add_argument("--in", dest="in_path", type=Path, default=DEFAULT_IN)
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output path (default: overwrite --in)",
    )
    args = parser.parse_args()

    in_path = args.in_path
    out_path = args.out or in_path
    if not in_path.exists():
        raise SystemExit(f"Not found: {in_path}")

    rows: list[dict] = []
    with in_path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))

    cleaned_rows: list[dict] = []
    for row in rows:
        subject_source = _subjects_from_row(row)
        row = sanitize_catalog_row(
            normalize_catalog_row_authors(apply_clean_genres_subjects({**row, "subject": subject_source}))
        )
        row["description"] = strip_spam_description(row.get("description"))
        cleaned_rows.append(row)

    tmp = out_path.with_suffix(out_path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for row in cleaned_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    tmp.replace(out_path)

    print(f"Cleaned {len(cleaned_rows)} rows -> {out_path}")
    print("Next: python scripts/init_db_ol.py")


if __name__ == "__main__":
    main()
