#!/usr/bin/env python3
"""Verify Phase 5.1C discuss synthesis goldens (routing + contrast ranking)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.discuss_utils import classify_discuss_intent, classify_discuss_submode
from app.memory_retrieve import pick_read_contrast_titles
from app.prompts import get_discuss_system

GOLD = ROOT / "research" / "scenarios" / "discuss_synthesis_gold.json"


def main() -> int:
    data = json.loads(GOLD.read_text(encoding="utf-8"))
    failed = 0

    print("=== Intent / submode routing ===")
    for sc in data["scenarios"]:
        intent = classify_discuss_intent(sc["message"])
        sub = classify_discuss_submode(sc["message"], intent)
        ok_intent = intent == sc["expected_intent"]
        expected_sub = sc.get("expected_submode")
        ok_sub = (sub == expected_sub) if expected_sub is not None else True
        status = "OK" if ok_intent and ok_sub else "FAIL"
        if status != "OK":
            failed += 1
        print(
            f"  [{status}] {sc['id']}: intent={intent} "
            f"(want {sc['expected_intent']}) submode={sub} "
            f"(want {expected_sub})"
        )

    print("\n=== Contrast ranking (PHM-like pick) ===")
    case = data["contrast_case"]
    chosen = pick_read_contrast_titles(case["pick"], case["reads"], limit=2)
    titles = [r["title"] for r in chosen]
    print(f"  Chosen: {titles}")
    must_any = case.get("must_include_any") or []
    must_excl = case.get("must_exclude") or []
    if must_any and not any(t in titles for t in must_any):
        print(f"  FAIL: expected one of {must_any}")
        failed += 1
    else:
        print(f"  OK: includes thematic match from {must_any}")
    for bad in must_excl:
        if bad in titles:
            print(f"  FAIL: unexpectedly included {bad}")
            failed += 1
        else:
            print(f"  OK: excluded {bad}")

    print("\n=== Prompt addenda contain cross-book rules ===")
    justify = get_discuss_system("justify_prior")
    pick = get_discuss_system("last_rec", discuss_submode="pick_synthesis")
    if "CROSS-BOOK FIT RULES" in justify and "CROSS-BOOK FIT RULES" in pick:
        print("  OK: JUSTIFY + PICK carry Phase C rules")
    else:
        print("  FAIL: missing CROSS-BOOK FIT RULES")
        failed += 1

    print()
    if failed:
        print(f"FAILED ({failed} check(s))")
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
