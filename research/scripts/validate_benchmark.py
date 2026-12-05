#!/usr/bin/env python3
"""Validate backlog_benchmark_v1 and write a 20% hand-check sample."""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from research.lib.benchmark import BACKLOG_SIZES, NOTE_COVERAGES, N_PROFILE_SEEDS, QUERY_TYPES  # noqa: E402


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def validate(out: Path) -> list[str]:
    errors: list[str] = []
    profiles = {p["profile_id"]: p for p in load_jsonl(out / "profiles.jsonl")}
    queries = load_jsonl(out / "queries.jsonl")
    expected_n = len(BACKLOG_SIZES) * len(NOTE_COVERAGES) * N_PROFILE_SEEDS
    if len(profiles) != expected_n:
        errors.append(f"expected {expected_n} profiles, got {len(profiles)}")
    if len(queries) != expected_n * len(QUERY_TYPES):
        errors.append(f"expected {expected_n * len(QUERY_TYPES)} queries, got {len(queries)}")

    sizes = Counter(p["factors"]["backlog_size"] for p in profiles.values())
    covs = Counter(p["factors"]["note_coverage"] for p in profiles.values())
    for s in BACKLOG_SIZES:
        if sizes[s] != expected_n // len(BACKLOG_SIZES):
            errors.append(f"backlog_size {s} count {sizes[s]}")
    for c in NOTE_COVERAGES:
        if covs[c] != expected_n // len(NOTE_COVERAGES):
            errors.append(f"note_coverage {c} count {covs[c]}")

    for q in queries:
        p = profiles.get(q["profile_id"])
        if p is None:
            errors.append(f"missing profile {q['profile_id']}")
            continue
        want_titles = {w["title"] for w in p["want_list"]}
        read_titles = {r["title"] for r in p["read_list"]}
        if want_titles & read_titles:
            errors.append(f"{p['profile_id']} want/read overlap")
        if len(p["want_list"]) != p["factors"]["backlog_size"]:
            errors.append(f"{p['profile_id']} want size mismatch")
        idx = p["evidence_index"]
        for eid in q["gold_evidence_ids"]:
            if eid not in idx:
                errors.append(f"{q['query_id']} gold id {eid} missing from evidence_index")
        for title in q["gold_candidates"]:
            if title not in want_titles:
                errors.append(f"{q['query_id']} gold {title} not on want list")
            if title in q.get("decoys", []):
                errors.append(f"{q['query_id']} gold leaked into decoys")
        if q["abstention_probe"]:
            if q["gold_evidence_ids"] or q["gold_candidates"]:
                errors.append(f"{q['query_id']} abstention probe still has gold")
        else:
            if not q["gold_candidates"]:
                errors.append(f"{q['query_id']} missing gold candidates")
            if not q["gold_evidence_ids"]:
                errors.append(f"{q['query_id']} missing gold evidence")
        for row in p["read_list"]:
            if row.get("date_source") != "synthetic_planted":
                errors.append(f"{p['profile_id']} read missing synthetic_planted")
            if not row.get("finished_at"):
                errors.append(f"{p['profile_id']} read missing finished_at")
        finishes = [r["finished_at"] for r in p["read_list"]]
        if len(set(finishes)) < 2:
            errors.append(f"{p['profile_id']} finished_at not staggered")
    return errors


def write_hand_check(out: Path, queries: list[dict], seed: int = 0) -> Path:
    rng = random.Random(seed)
    n = max(1, int(round(0.2 * len(queries))))
    sample = rng.sample(queries, n)
    path = out / "hand_check_sample.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(
            fh,
            fieldnames=[
                "query_id",
                "profile_id",
                "query_type",
                "message",
                "gold_candidates",
                "gold_evidence_ids",
                "abstention_probe",
                "ok",
                "bad",
                "notes",
            ],
        )
        w.writeheader()
        for q in sample:
            w.writerow(
                {
                    "query_id": q["query_id"],
                    "profile_id": q["profile_id"],
                    "query_type": q["query_type"],
                    "message": q["message"],
                    "gold_candidates": "|".join(q["gold_candidates"]),
                    "gold_evidence_ids": "|".join(q["gold_evidence_ids"]),
                    "abstention_probe": q["abstention_probe"],
                    "ok": "",
                    "bad": "",
                    "notes": "",
                }
            )
    return path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dir",
        type=Path,
        default=ROOT / "research" / "scenarios" / "backlog_benchmark_v1",
    )
    args = parser.parse_args()
    errors = validate(args.dir)
    queries = load_jsonl(args.dir / "queries.jsonl")
    sample_path = write_hand_check(args.dir, queries)
    print("Factor counts: 4 sizes × 4 coverages × 3 seeds = 48 profiles; 5 queries each = 240")
    print(f"Hand-check sample: {sample_path} ({max(1, int(round(0.2 * len(queries))))} rows)")
    if errors:
        print("FAIL")
        for e in errors[:40]:
            print(" -", e)
        if len(errors) > 40:
            print(f" ... {len(errors) - 40} more")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
