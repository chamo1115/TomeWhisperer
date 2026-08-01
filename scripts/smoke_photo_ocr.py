#!/usr/bin/env python3
"""Slice A smoke: run OCR on photo_ingest fixtures.

Usage:
  source tomewhisperer/bin/activate
  python scripts/smoke_photo_ocr.py --all
  python scripts/smoke_photo_ocr.py --image tests/fixtures/photo_ingest/cover_01.jpg
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.photo_ocr import (  # noqa: E402
    evaluate_ocr_against_fixture,
    fixture_dir,
    ocr_image,
    resolve_photo_ocr_model_path,
)


def main() -> int:
    ap = argparse.ArgumentParser(description="M1.9 Slice A — OCR smoke")
    ap.add_argument("--image", type=Path, help="Single image path")
    ap.add_argument("--all", action="store_true", help="Run all fixtures in photo_ingest/")
    ap.add_argument("--json", action="store_true", help="Print full JSON results")
    args = ap.parse_args()

    backend = os.getenv("PHOTO_OCR_BACKEND", "").strip() or "(default)"
    print(f"PHOTO_OCR_BACKEND={backend}", flush=True)
    try:
        if (os.getenv("PHOTO_OCR_BACKEND") or "").strip().lower() in {
            "paddleocr_vl",
            "paddle",
            "vl",
        }:
            model_path = resolve_photo_ocr_model_path()
            print(f"MODEL_PATH={model_path}", flush=True)
        else:
            print("MODEL_PATH=apple-vision/ocrmac", flush=True)
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        return 2

    paths: list[Path]
    if args.all:
        d = fixture_dir()
        paths = sorted(d.glob("*.jpg")) + sorted(d.glob("*.png"))
        if not paths:
            print(f"No fixtures in {d}", file=sys.stderr)
            return 2
    elif args.image:
        paths = [args.image]
    else:
        ap.print_help()
        return 2

    all_pass = True
    summaries = []
    for p in paths:
        print(f"\n=== OCR {p.name} ===", flush=True)
        result = ocr_image(p)
        if result.error:
            print(f"ERROR: {result.error}", file=sys.stderr)
            all_pass = False
        print(f"elapsed_ms={result.elapsed_ms}")
        print("--- raw_text ---")
        print(result.raw_text or "(empty)")
        print("--- candidates ---")
        for i, c in enumerate(result.candidates, 1):
            auth = f" — {c.author}" if c.author else ""
            print(f"{i:2d}. [{c.confidence:.2f}] {c.title}{auth}")

        ev = evaluate_ocr_against_fixture(p.name, result)
        summaries.append(ev)
        status = "PASS" if ev.get("pass") else "FAIL"
        print(f"--- gate: {status} {ev}")
        if not ev.get("pass"):
            all_pass = False

        if args.json:
            print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))

    print("\n=== SUMMARY ===")
    for s in summaries:
        print(s)
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
