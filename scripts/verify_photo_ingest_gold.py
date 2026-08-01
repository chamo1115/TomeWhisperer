#!/usr/bin/env python3
"""Locked photo-ingest gold pack verifier (post-playtest regression gate).

Usage:
  source tomewhisperer/bin/activate
  python scripts/verify_photo_ingest_gold.py --locked
  python scripts/verify_photo_ingest_gold.py --all
  python scripts/verify_photo_ingest_gold.py --id PP-PHOTO-021

Exit 0 only if every selected case passes its recall / confident / forbidden checks.
Requires macOS Vision OCR + data/tomewhisperer.db (same as playtest).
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
    score_preview_against_gold,
)
from app.photo_ocr import ocr_image  # noqa: E402
from app.store import Store  # noqa: E402

FIXTURE_DIR = ROOT / "tests" / "fixtures" / "photo_ingest"
MANIFEST_PATH = FIXTURE_DIR / "MANIFEST.json"


def _load_manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def _load_gold(image: str) -> list[dict]:
    gold_path = FIXTURE_DIR / image
    # screenshot_07.png → screenshot_07.gold.json
    stem = gold_path.stem
    path = FIXTURE_DIR / f"{stem}.gold.json"
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def _check_forbidden(preview, case: dict) -> list[str]:
    errs: list[str] = []
    titles = [(r.ocr_title or "").casefold() for r in preview.rows]
    authors = [(r.ocr_author or "").casefold() for r in preview.rows]
    for bad in case.get("forbidden_candidates") or []:
        b = bad.casefold()
        if any(t == b or b in t for t in titles):
            errs.append(f"forbidden candidate present: {bad!r}")
    for bad in case.get("forbidden_authors") or []:
        b = bad.casefold()
        if any(b in a for a in authors if a):
            errs.append(f"forbidden author present: {bad!r}")
    req = (case.get("required_author_substr") or "").casefold()
    if req:
        ok = any(req in (r.ocr_author or "").casefold() for r in preview.rows)
        if not ok:
            errs.append(f"required author substr missing: {req!r}")
    return errs


async def _eval_case(store: Store, case: dict) -> dict:
    image = case["image"]
    path = FIXTURE_DIR / image
    out = {
        "id": case.get("id"),
        "image": image,
        "pass": False,
        "errors": [],
    }
    if not path.exists():
        out["errors"].append(f"missing image: {path}")
        return out

    ocr = ocr_image(str(path))
    if ocr.error:
        out["errors"].append(f"ocr error: {ocr.error}")
        return out

    preview = await build_photo_import_preview(store, ocr)
    gold = _load_gold(image)
    min_recall = float(case.get("min_catalog_hit_recall", 0.5))
    if gold:
        score = score_preview_against_gold(preview, gold)
        out["score"] = score
        if score["catalog_hit_recall"] < min_recall:
            out["errors"].append(
                f"catalog_hit_recall={score['catalog_hit_recall']} "
                f"(need ≥{min_recall}); missed={score['missed_gold']}"
            )
    else:
        if not preview.rows:
            out["errors"].append("no gold and empty preview")

    min_conf = case.get("min_confident_rows")
    if min_conf is not None:
        conf_n = sum(1 for r in preview.rows if not r.needs_review)
        out["confident_rows"] = conf_n
        if conf_n < int(min_conf):
            out["errors"].append(f"confident_rows={conf_n} (need ≥{min_conf})")

    out["errors"].extend(_check_forbidden(preview, case))
    out["pass"] = not out["errors"]
    out["rows"] = [
        {
            "title": r.ocr_title,
            "author": r.ocr_author,
            "confident": not r.needs_review,
            "catalog": r.catalog_title,
        }
        for r in preview.rows
    ]
    return out


async def _main(args: argparse.Namespace) -> int:
    manifest = _load_manifest()
    cases = list(manifest.get("locked") or [])
    if args.all:
        cases.extend(manifest.get("extended") or [])
    if args.id:
        cases = [c for c in cases if c.get("id") == args.id]
        if not cases:
            print(f"No case with id={args.id}", file=sys.stderr)
            return 2

    db = ROOT / "data" / "tomewhisperer.db"
    if not db.exists():
        print(f"Missing catalog DB: {db}", file=sys.stderr)
        return 2

    store = Store(db)
    results = []
    for case in cases:
        print(f"\n=== {case.get('id')}  {case.get('image')} ===", flush=True)
        result = await _eval_case(store, case)
        results.append(result)
        status = "PASS" if result["pass"] else "FAIL"
        print(status, flush=True)
        for e in result.get("errors") or []:
            print(f"  - {e}", flush=True)
        if args.verbose:
            for row in result.get("rows") or []:
                flag = "CONF" if row["confident"] else "…"
                print(f"  [{flag}] {row['title']!r} | {row['author']!r} -> {row['catalog']!r}")

    failed = [r for r in results if not r["pass"]]
    print(f"\n{len(results) - len(failed)}/{len(results)} passed", flush=True)
    return 1 if failed else 0


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--locked", action="store_true", default=True, help="Run locked pack (default)")
    p.add_argument("--all", action="store_true", help="Locked + extended")
    p.add_argument("--id", help="Single case id (e.g. PP-PHOTO-021)")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args()
    raise SystemExit(asyncio.run(_main(args)))


if __name__ == "__main__":
    main()
