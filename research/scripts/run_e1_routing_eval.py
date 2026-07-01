#!/usr/bin/env python3
"""
Experiment E1: Routing accuracy on labeled scenarios.

Always writes JSON + Markdown to research/results/ unless --no-save.

Usage:
  python research/scripts/run_e1_routing_eval.py --label baseline_pre_m17a
  python research/scripts/run_e1_routing_eval.py --label post_phase1

Compare:
  python research/scripts/compare_results.py \\
    research/results/e1_baseline_pre_m17a.json \\
    research/results/e1_post_phase1.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SCRIPTS))

from app.actions import infer_actions_from_message  # noqa: E402
from research_output import default_paths, envelope, write_artifacts  # noqa: E402

SCENARIOS_PATH = ROOT / "research" / "scenarios" / "routing_gold.json"
EXPERIMENT = "e1"


def infer_memory_source_for_eval(message: str, context: str, actions: list[str]) -> str | None:
    """Uses product infer_recommend_mode when available; else research stub."""
    if "log_read" in actions or actions == ["list"] or actions == ["help"]:
        return "non_rec"
    if actions == ["discuss"]:
        return "memory_discuss"
    if actions != ["recommend"]:
        return None

    try:
        from app.memory_retrieve import infer_recommend_mode  # noqa: WPS433

        mode = infer_recommend_mode(message, context, actions)
        mapping = {
            "backlog": "personal_backlog",
            "catalog": "catalog_discovery",
            "read_history": "read_history_profile",
            "discuss": "memory_discuss",
        }
        return mapping.get(mode, mode)
    except ImportError:
        pass

    lower = message.lower()
    if "read books to recommend" in lower or "from my reads" in lower:
        return "read_history_profile"
    if "something new" in lower or "haven't heard" in lower:
        return "catalog_discovery"
    if "like dune" in lower or "recommend something like" in lower:
        return "catalog_discovery"
    if "what should i read next" in lower or "unread list" in lower or "my backlog" in lower:
        return "personal_backlog"
    if "recommend" in lower and "my list" in lower:
        return "personal_backlog"
    return "catalog_discovery"


def main() -> int:
    parser = argparse.ArgumentParser(description="E1 routing evaluation")
    parser.add_argument(
        "--label",
        type=str,
        default="run",
        help="Snapshot label for filenames (e.g. baseline_pre_m17a, post_phase1)",
    )
    parser.add_argument("--no-save", action="store_true", help="Console only, no files")
    parser.add_argument("--json-out", type=Path, help="Override JSON path")
    args = parser.parse_args()

    data = json.loads(SCENARIOS_PATH.read_text())
    scenarios = data["scenarios"]

    intent_ok = 0
    source_ok = 0
    source_pending = 0
    rows: list[dict] = []

    for s in scenarios:
        ctx = s.get("context") or ""
        if ctx:
            ctx = f"Recent conversation:\n{ctx}\n"
        actions = infer_actions_from_message(s["message"], {}, conversation_context=ctx)
        expected_actions = s["expected_intent_actions"]
        intent_match = actions == expected_actions
        if intent_match:
            intent_ok += 1

        predicted_source = infer_memory_source_for_eval(s["message"], ctx, actions)
        expected_source = s["expected_memory_source"]
        if predicted_source is None:
            source_pending += 1
            source_match = None
        else:
            source_match = predicted_source == expected_source
            if source_match:
                source_ok += 1

        rows.append(
            {
                "id": s["id"],
                "message": s["message"],
                "expected_actions": expected_actions,
                "predicted_actions": actions,
                "intent_match": intent_match,
                "expected_memory_source": expected_source,
                "predicted_memory_source": predicted_source,
                "memory_source_match": source_match,
                "query_type": s.get("query_type"),
            }
        )

    n = len(scenarios)
    source_scored = n - source_pending
    intent_acc = intent_ok / n
    source_acc = source_ok / source_scored if source_scored else None

    print(f"E1 Routing eval — {n} scenarios (label={args.label})")
    print(f"  Intent action accuracy: {intent_ok}/{n} ({100 * intent_acc:.1f}%)")
    if source_scored:
        print(f"  Memory-source accuracy: {source_ok}/{source_scored} ({100 * source_acc:.1f}%)")
    print(f"  Memory-source pending: {source_pending}")

    failed = [r for r in rows if not r["intent_match"]]
    if failed:
        print("\nIntent mismatches:")
        for r in failed:
            print(f"  {r['id']}: expected {r['expected_actions']} got {r['predicted_actions']}")

    source_fail = [r for r in rows if r["memory_source_match"] is False]
    if source_fail:
        print("\nMemory-source mismatches:")
        for r in source_fail:
            print(f"  {r['id']}: expected {r['expected_memory_source']} got {r['predicted_memory_source']}")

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
                "intent_accuracy": intent_acc,
                "intent_correct": intent_ok,
                "memory_source_accuracy": source_acc,
                "memory_source_correct": source_ok,
                "memory_source_scored": source_scored,
                "memory_source_pending": source_pending,
                "n_scenarios": n,
            },
            rows=rows,
            notes="Gate G1 baseline or G2 post Phase 1. Target memory_source_accuracy >= 0.85.",
            root=ROOT,
        )
        payload["_json_path"] = str(json_path.relative_to(ROOT))
        jp, mp = write_artifacts(payload, json_path=json_path, md_path=md_path)
        print(f"\nSaved:\n  {jp}\n  {mp}")

    # Exit 0 if memory source passes when scored; intent may lag until planner wired
    if source_scored and source_acc is not None and source_acc >= 0.85:
        return 0
    if args.label.startswith("baseline"):
        return 0  # baseline capture always succeeds
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
