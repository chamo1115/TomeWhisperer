#!/usr/bin/env python3
"""M1.75c-POC: enrich books_catalog_ol.jsonl with structured metadata (local Ollama, $0)."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

from app.catalog_enrichment import (
    ENRICHMENT_VERSION,
    BookEnrichment,
    ENRICH_SYSTEM,
    apply_enrichment_to_row,
    build_enrich_user_prompt,
    enrichment_tier,
    skip_enrichment_row,
    subjects_only_fallback,
)
from app.llm import _extract_json, call_ollama

DEFAULT_JSONL = ROOT / "data" / "books_catalog_ol.jsonl"


def load_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: Path, rows: list[dict]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    tmp.replace(path)


async def enrich_one(
    row: dict,
    *,
    model: str | None,
    semaphore: asyncio.Semaphore,
) -> dict:
    if skip_enrichment_row(row):
        return row

    tier = enrichment_tier(row.get("description"))
    if tier == "C":
        return subjects_only_fallback(row)

    user = build_enrich_user_prompt(row, tier=tier)
    async with semaphore:
        try:
            raw = await call_ollama(ENRICH_SYSTEM, user, model=model, temperature=0.1)
            data = _extract_json(raw)
            enrichment = BookEnrichment.model_validate(data)
            return apply_enrichment_to_row(row, enrichment)
        except Exception as exc:
            fallback = dict(row)
            fallback["enrichment_error"] = str(exc)[:200]
            fallback["enrichment_version"] = f"{ENRICHMENT_VERSION}-failed"
            return fallback


async def run_enrich(
    jsonl_path: Path,
    *,
    limit: int | None,
    resume: bool,
    concurrency: int,
    model: str | None,
    start: int,
) -> None:
    rows = load_jsonl(jsonl_path)
    total = len(rows)
    print(f"Loaded {total} rows from {jsonl_path.name}")

    if resume:
        already = sum(1 for r in rows if skip_enrichment_row(r))
        print(f"Resume: {already} rows already at {ENRICHMENT_VERSION}")

    end = total if limit is None else min(total, start + limit)
    indices = range(start, end)
    work = [i for i in indices if not (resume and skip_enrichment_row(rows[i]))]
    print(f"Enriching {len(work)} rows (indices {start}..{end - 1}), concurrency={concurrency}")

    semaphore = asyncio.Semaphore(max(1, concurrency))
    batch_size = max(1, concurrency * 2)
    done = 0

    for batch_start in range(0, len(work), batch_size):
        batch_idx = work[batch_start : batch_start + batch_size]
        tasks = [
            enrich_one(rows[i], model=model, semaphore=semaphore) for i in batch_idx
        ]
        results = await asyncio.gather(*tasks)
        for i, enriched in zip(batch_idx, results):
            rows[i] = enriched
        done += len(batch_idx)
        write_jsonl(jsonl_path, rows)
        print(f"  saved progress {done}/{len(work)} enriched in this run")

    ok = sum(1 for r in rows if r.get("enrichment_version") == ENRICHMENT_VERSION)
    failed = sum(1 for r in rows if str(r.get("enrichment_version", "")).endswith("-failed"))
    print(f"Done. enriched_ok={ok} failed={failed} total={total}")
    print("Next: python scripts/init_db_ol.py --append")


def main() -> None:
    parser = argparse.ArgumentParser(description="M1.75c-POC catalog enrichment ($0 Ollama)")
    parser.add_argument("--jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--limit", type=int, default=None, help="Max rows to process this run")
    parser.add_argument("--start", type=int, default=0, help="Start index in JSONL")
    parser.add_argument("--resume", action="store_true", help="Skip rows already enriched")
    parser.add_argument("--concurrency", type=int, default=2, help="Parallel Ollama calls")
    parser.add_argument(
        "--model",
        type=str,
        default=os.getenv("ENRICH_OLLAMA_MODEL", "").strip() or None,
        help="Ollama model (default: OLLAMA_MODEL from .env)",
    )
    args = parser.parse_args()

    if not args.jsonl.exists():
        raise SystemExit(f"Not found: {args.jsonl}")

    if args.concurrency > 4:
        print("Warning: concurrency>4 may overload local Ollama on M3; 2 is safer.")

    asyncio.run(
        run_enrich(
            args.jsonl,
            limit=args.limit,
            resume=args.resume,
            concurrency=args.concurrency,
            model=args.model,
            start=args.start,
        )
    )


if __name__ == "__main__":
    main()
