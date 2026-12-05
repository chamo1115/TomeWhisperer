#!/usr/bin/env python3
"""Generate research/scenarios/backlog_benchmark_v1 (deterministic)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from research.lib.benchmark import generate_benchmark, schema_document, write_jsonl  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Build synthetic backlog benchmark v1")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "research" / "scenarios" / "backlog_benchmark_v1",
    )
    parser.add_argument(
        "--paraphrase",
        action="store_true",
        help="Optional LLM paraphrase of notes via llm_client (off by default; tests stay offline)",
    )
    args = parser.parse_args()
    if args.paraphrase:
        print("Paraphrase requested but skipped in v1 (templates only).", file=sys.stderr)

    profiles, queries = generate_benchmark(base_seed=args.seed)
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    (out / "schema.json").write_text(json.dumps(schema_document(), indent=2) + "\n")
    write_jsonl(out / "profiles.jsonl", profiles)
    write_jsonl(out / "queries.jsonl", queries)
    print(f"Wrote {len(profiles)} profiles and {len(queries)} queries to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
