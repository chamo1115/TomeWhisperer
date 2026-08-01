#!/usr/bin/env python3
"""Slice B smoke: OCR → (optional cleaner) → catalog match preview.

Usage:
  source tomewhisperer/bin/activate
  python scripts/smoke_photo_import_preview.py --shelves
  python scripts/smoke_photo_import_preview.py --shelves --cleaner qwen2.5:3b
  PHOTO_CANDIDATE_CLEANER=qwen2.5:3b python scripts/smoke_photo_import_preview.py --shelves
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

from app.photo_import_preview import (  # noqa: E402
    build_photo_import_preview,
    evaluate_preview_against_fixture,
    get_candidate_cleaner,
)
from app.photo_ocr import fixture_dir, ocr_image  # noqa: E402
from app.store import Store  # noqa: E402


async def _run_one(store: Store, path: Path, *, cleaner, show_rows: bool) -> dict:
    print(f"\n=== PREVIEW {path.name} ===", flush=True)
    ocr = ocr_image(path)
    if ocr.error:
        print(f"OCR ERROR: {ocr.error}", file=sys.stderr)
    preview = await build_photo_import_preview(store, ocr, cleaner=cleaner)
    print(
        f"cleaner={preview.cleaner_name} rows={len(preview.rows)} "
        f"ocr_ms={ocr.elapsed_ms} match_ms={preview.elapsed_ms}",
        flush=True,
    )
    if show_rows:
        for i, r in enumerate(preview.rows, 1):
            cat = (
                f" → [{r.match_tier}] {r.catalog_title} | {r.catalog_author}"
                if r.catalog_book_id
                else f" → [{r.match_tier}] (custom)"
            )
            auth = f" — {r.ocr_author}" if r.ocr_author else ""
            rev = " needs_review" if r.needs_review else ""
            print(f"{i:2d}. {r.ocr_title}{auth}{cat}{rev}")

    ev = evaluate_preview_against_fixture(path.name, preview)
    print(
        f"--- eval: PASS={ev.get('pass')} "
        f"catalog_hit_recall={ev.get('catalog_hit_recall')} "
        f"any_hit_recall={ev.get('any_hit_recall')} "
        f"catalog_match_precision={ev.get('catalog_match_precision')} ---",
        flush=True,
    )
    if ev.get("missed_gold"):
        print(f"missed_gold: {ev['missed_gold']}")
    if ev.get("matched_gold"):
        print(f"matched_gold: {ev['matched_gold']}")
    if ev.get("custom_only_gold"):
        print(f"custom_only_gold: {ev['custom_only_gold']}")
    return ev


async def _amain(args: argparse.Namespace) -> int:
    paths: list[Path]
    if args.shelves:
        d = fixture_dir()
        paths = [d / f"shelf_0{i}.jpg" for i in (1, 2, 3)]
        paths = [p for p in paths if p.is_file()]
        if not paths:
            print(f"No shelf_0*.jpg in {d}", file=sys.stderr)
            return 2
    elif args.image:
        paths = [args.image]
    else:
        return 2

    cleaner = get_candidate_cleaner(args.cleaner)
    store = Store()
    print(f"DB={store.db_path} cleaner={cleaner.name}", flush=True)

    results = []
    for p in paths:
        results.append(
            await _run_one(
                store, p, cleaner=cleaner, show_rows=not args.summary_only
            )
        )

    gold_runs = [r for r in results if r.get("catalog_hit_recall") is not None]
    if gold_runs:
        mean_cat = sum(r["catalog_hit_recall"] for r in gold_runs) / len(gold_runs)
        mean_any = sum(r["any_hit_recall"] for r in gold_runs) / len(gold_runs)
        mean_prec = sum(
            r.get("catalog_match_precision") or 0.0 for r in gold_runs
        ) / len(gold_runs)
        print(f"\n=== MEAN ({cleaner.name}) ===")
        print(f"fixtures={len(gold_runs)}")
        print(f"mean_catalog_hit_recall={round(mean_cat, 3)}  ← primary metric")
        print(f"mean_any_hit_recall={round(mean_any, 3)}")
        print(f"mean_catalog_match_precision={round(mean_prec, 3)}")
        print("Identity baseline to beat: mean_catalog_hit_recall ≈ 0.306")

    if args.json:
        print(json.dumps(results, indent=2))

    if any(r.get("error") for r in results):
        return 1
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="M1.9 Slice B — import preview smoke")
    ap.add_argument("--image", type=Path, help="Single image path")
    ap.add_argument(
        "--shelves",
        action="store_true",
        help="Run shelf_01/02/03 fixtures",
    )
    ap.add_argument(
        "--cleaner",
        default=None,
        help="identity | qwen2.5:3b | ollama:MODEL (or PHOTO_CANDIDATE_CLEANER)",
    )
    ap.add_argument("--summary-only", action="store_true", help="Hide per-row dump")
    ap.add_argument("--json", action="store_true", help="Print eval JSON")
    args = ap.parse_args()
    if not args.image and not args.shelves:
        ap.print_help()
        return 2
    return asyncio.run(_amain(args))


if __name__ == "__main__":
    raise SystemExit(main())
