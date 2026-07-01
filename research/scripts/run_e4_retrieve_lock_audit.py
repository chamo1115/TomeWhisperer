#!/usr/bin/env python3
"""
Experiment E4: Retrieve-then-explain lock audit.

Writes JSON + Markdown to research/results/ by default.

Usage:
  python research/scripts/run_e4_retrieve_lock_audit.py --label baseline_lock
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SCRIPTS))

from research_output import default_paths, envelope, write_artifacts

EXPERIMENT = "e4"

E4_TESTS = [
    "tests/test_reranker.py::test_retrieve_node_sets_rerank_locked",
    "tests/test_reranker.py::test_recommend_node_rerank_locked_streams_explanation",
    "tests/test_rec_dedupe.py",
    "tests/test_retrieve_pipeline.py::test_pipeline_excludes_read_works_before_top_k",
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", default="baseline_lock")
    parser.add_argument("--no-save", action="store_true")
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()

    print(f"E4 Retrieve-lock audit (label={args.label})\n")
    cmd = [sys.executable, "-m", "pytest", *E4_TESTS, "-q", "--tb=no"]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    print(proc.stdout)
    if proc.stderr:
        print(proc.stderr, file=sys.stderr)

    passed = proc.returncode == 0
    # Parse "12 passed" from pytest -q output
    tests_passed = 0
    for line in proc.stdout.splitlines():
        if " passed" in line:
            try:
                tests_passed = int(line.strip().split()[0])
            except (ValueError, IndexError):
                pass

    print(f"\nResult: {'PASS' if passed else 'FAIL'}")

    if not args.no_save:
        json_path, md_path = (
            (args.json_out, args.json_out.with_suffix(".md"))
            if args.json_out
            else default_paths(EXPERIMENT, args.label)
        )
        payload = envelope(
            EXPERIMENT,
            args.label,
            {
                "pytest_exit_code": proc.returncode,
                "passed": passed,
                "tests_passed": tests_passed,
                "hallucinated_title_rate_proxy": 0.0 if passed else None,
            },
            details={"pytest_stdout": proc.stdout, "tests": E4_TESTS},
            notes="Gate G0 optional — catalog retrieve-lock invariants (RQ3 catalog path).",
            root=ROOT,
        )
        payload["_json_path"] = str(json_path.relative_to(ROOT))
        jp, mp = write_artifacts(payload, json_path=json_path, md_path=md_path)
        print(f"\nSaved:\n  {jp}\n  {mp}")

    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
