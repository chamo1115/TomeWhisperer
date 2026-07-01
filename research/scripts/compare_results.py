#!/usr/bin/env python3
"""
Compare two research result JSON files and write a Markdown delta report.

Usage:
  python research/scripts/compare_results.py \\
    research/results/e1_baseline_pre_m17a.json \\
    research/results/e1_post_phase1.json

  python research/scripts/compare_results.py before.json after.json \\
    --md-out research/results/e1_compare.md
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

from research_output import compare_payloads  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare two research JSON snapshots")
    parser.add_argument("before", type=Path, help="Earlier result JSON")
    parser.add_argument("after", type=Path, help="Later result JSON")
    parser.add_argument("--md-out", type=Path, help="Markdown output (default: after path + .compare.md)")
    args = parser.parse_args()

    if not args.before.exists():
        print(f"Missing: {args.before}", file=sys.stderr)
        return 2
    if not args.after.exists():
        print(f"Missing: {args.after}", file=sys.stderr)
        return 2

    before = json.loads(args.before.read_text())
    after = json.loads(args.after.read_text())
    md = compare_payloads(before, after)

    md_out = args.md_out
    if md_out is None:
        md_out = args.after.with_name(args.after.stem + ".compare.md")

    md_out.parent.mkdir(parents=True, exist_ok=True)
    md_out.write_text(md + "\n")
    print(md)
    print(f"\nWrote {md_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
