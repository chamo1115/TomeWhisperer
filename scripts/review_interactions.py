#!/usr/bin/env python3
"""CLI review of recent TomeWhisperer turns (beta observability)."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.store import Store


def _pct(n: float) -> str:
    return f"{n * 100:.1f}%"


async def main() -> None:
    parser = argparse.ArgumentParser(description="Review interaction logs")
    parser.add_argument("--limit", type=int, default=15, help="Recent turns to print")
    parser.add_argument("--phone", type=str, default=None, help="Filter by user phone")
    parser.add_argument("--feedback-only", action="store_true")
    parser.add_argument("--json", action="store_true", help="Print summary as JSON")
    args = parser.parse_args()

    store = Store()
    await store.init_schema()
    metrics = await store.get_interaction_metrics()
    rows = await store.list_interactions(
        limit=args.limit,
        phone=args.phone,
        feedback_only=args.feedback_only,
    )

    if args.json:
        print(json.dumps({"metrics": metrics, "interactions": rows}, indent=2, default=str))
        return

    total = metrics.get("total") or 0
    print("=== TomeWhisperer interaction review ===\n")
    print(f"Total turns:     {total}")
    if total:
        print(f"Parse fail rate: {_pct(metrics.get('parse_fail_rate') or 0)}")
        print(f"Avg latency:     {int(metrics.get('avg_latency_ms') or 0)} ms")
        print(f"P95 latency:     {int(metrics.get('p95_latency_ms') or 0)} ms")
        print(f"User flags:      {metrics.get('feedback_count', 0)}")
        print(f"Weak matches:    {metrics.get('weak_match_count', 0)}")
        print(f"Discuss guards:  {metrics.get('discuss_guard_count', 0)}")
        print("\nBy intent:")
        for intent, cnt in (metrics.get("by_intent") or {}).items():
            print(f"  {intent}: {cnt}")
        print("\nTop action plans:")
        for plan, cnt in list((metrics.get("by_action_plan") or {}).items())[:8]:
            print(f"  {plan}: {cnt}")

    print(f"\n--- Last {len(rows)} turns ---\n")
    for row in rows:
        fb = f" [{row['user_feedback']}]" if row.get("user_feedback") else ""
        flags = []
        if row.get("parse_fail"):
            flags.append("parse_fail")
        if row.get("weak_match"):
            flags.append("weak_match")
        if row.get("discuss_guard_triggered"):
            flags.append("discuss_guard")
        flag_s = f" ({', '.join(flags)})" if flags else ""
        plan = row.get("action_plan") or []
        entities = row.get("entities") or {}
        rec_want = entities.get("rec_want") or entities.get("rec_query") or ""
        print(
            f"#{row['id']} {row['timestamp']} {row['user_phone']}{fb}{flag_s}\n"
            f"  plan={plan} intent={row['intent']} {row.get('latency_ms')}ms\n"
            f"  user: {row['user_msg'][:120]}\n"
            f"  bot:  {(row['bot_msg'] or '')[:160]}…"
        )
        if rec_want:
            print(f"  rec_want: {rec_want[:100]}")
        if row.get("book_ids_recommended"):
            print(f"  book_ids: {row['book_ids_recommended']}")
        print()


if __name__ == "__main__":
    asyncio.run(main())
