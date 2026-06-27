#!/usr/bin/env python3
"""
M1.68 Phases 8–9 regression gate: welcome API, memory-first copy, import formatting.

Runs the focused pytest suite plus a whisper copy smoke check. Use after any
onboarding/import copy change to confirm Phases 8–9 did not break M1.68 capture.

Usage:
  python scripts/verify_m168_phase89.py
  python scripts/verify_m168_phase89.py --pytest-only
  python scripts/verify_m168_phase89.py --smoke-only
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Phase 8–9 guards + M1.68 cross-milestone regression (R1–R8 automated coverage).
PYTEST_TARGETS = [
    "tests/test_onboarding.py",
    "tests/test_welcome_routing.py",
    "tests/test_onboarding_import.py",
    "tests/test_read_note_capture.py",
    "tests/test_paste_import_phase6.py",
    "tests/test_read_note_store.py",
    "tests/test_list_display.py",
    "tests/test_chat_cli_input.py",
    "tests/test_compound_actions.py",
    "tests/test_golden_transcripts.py",
    "tests/test_e2e.py::test_us5_help",
    "tests/test_e2e.py::test_us1_add_read_martian",
    "tests/test_e2e.py::test_compound_recommend_before_log_read",
]


def run_pytest() -> int:
    cmd = [sys.executable, "-m", "pytest", "-q", *PYTEST_TARGETS]
    print("Running:", " ".join(cmd))
    result = subprocess.run(cmd, cwd=ROOT)
    return int(result.returncode)


def run_smoke_checks() -> int:
    from app.onboarding import render_welcome

    print("\n--- Whisper smoke (author + sender note) ---")
    text = render_welcome(
        "whisper",
        sender_name="Benny",
        book_title="Dune",
        book_author="Frank Herbert",
        sender_note="the worldbuilding is incredible",
    )
    print(text)
    print()

    checks = [
        ("Benny", "sender name"),
        ("Dune", "book title"),
        ("Frank Herbert", "author"),
        ("thinks you'll like it because the worldbuilding is incredible", "sender note"),
        ("reading memory", "memory-first CTA"),
    ]
    failed = False
    for needle, label in checks:
        if needle not in text:
            print(f"FAIL: missing {label!r} ({needle!r})")
            failed = True
    if failed:
        return 1
    print("Whisper smoke: OK")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="M1.68 Phases 8–9 regression gate")
    parser.add_argument("--pytest-only", action="store_true")
    parser.add_argument("--smoke-only", action="store_true")
    args = parser.parse_args()

    code = 0
    if not args.smoke_only:
        code = run_pytest()
        if code != 0:
            return code
    if not args.pytest_only:
        smoke = run_smoke_checks()
        if smoke != 0:
            return smoke
    print("\nM1.68 Phases 8–9 gate: PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
