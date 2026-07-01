#!/usr/bin/env python3
"""
Experiment E3: Catalog retrieval ablation (fallback tier baseline).

Writes JSON + Markdown to research/results/ by default.

Usage:
  python research/scripts/run_e3_catalog_ablation.py --label baseline_catalog
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SCRIPTS))

os.environ.setdefault("CATALOG_SOURCE", "openlibrary")

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from app.embedder import embed_text, warmup_embedding_model
from app.rec_constraints import build_retrieve_query
from app.rec_query_decompose import build_retrieve_query_context
from app.reranker import recall_top_k, rerank_candidates, rerank_top_k, reranker_enabled, warmup_reranker
from app.retrieve_pipeline import run_retrieve_pipeline
from app.store import Store, get_db_path
from research_output import default_paths, envelope, write_artifacts
from scripts.verify_m16_step3 import KNOWN_ANCHOR_QUERIES

EXPERIMENT = "e3"

CONFIGS = [
    {"name": "dense_only", "HYBRID_RETRIEVE": "0", "RERANKER_ENABLED": "0"},
    {"name": "hybrid_rrf", "HYBRID_RETRIEVE": "1", "RERANKER_ENABLED": "0"},
    {"name": "hybrid_rerank", "HYBRID_RETRIEVE": "1", "RERANKER_ENABLED": "1"},
]


def hit_at_k(titles: list[str], anchor: str, k: int) -> bool:
    anchor_l = anchor.lower()
    return any(anchor_l in (t or "").lower() for t in titles[:k])


def mrr_score(titles: list[str], anchor: str) -> float:
    anchor_l = anchor.lower()
    for i, t in enumerate(titles, start=1):
        if anchor_l in (t or "").lower():
            return 1.0 / i
    return 0.0


async def retrieve_top_titles(
    store: Store,
    user_msg: str,
    entities: dict[str, str],
    *,
    top_k: int = 10,
) -> list[str]:
    read_list: list[dict[str, Any]] = []
    query_ctx = await build_retrieve_query_context(
        store, user_msg, entities, read_list, taste_summary="", catalog_read_books=None
    )
    query = build_retrieve_query(entities, user_msg, retrieve_query_blob=query_ctx.blob)
    query_vec = embed_text(query)
    pool = await store.fetch_rating_pool(exclude_ids=set())
    recall_k = recall_top_k() if reranker_enabled() else top_k

    books = run_retrieve_pipeline(
        query_vec,
        pool,
        read_list=read_list,
        entities=entities,
        user_msg=user_msg,
        top_k=recall_k,
        retrieve_query_blob=query_ctx.blob,
    )
    if reranker_enabled() and query_ctx.blob.strip() and books:
        books = rerank_candidates(query_ctx.blob, books, top_k=rerank_top_k())
    return [(b.get("title") or "") for b in books[:top_k]]


async def run_config(store: Store, name: str, env_overrides: dict) -> dict:
    for k, v in env_overrides.items():
        os.environ[k] = v

    hits1 = hits3 = 0
    mrr_sum = 0.0
    details = []
    for user_msg, entities, anchor in KNOWN_ANCHOR_QUERIES:
        titles = await retrieve_top_titles(store, user_msg, entities)
        h1 = hit_at_k(titles, anchor, 1)
        h3 = hit_at_k(titles, anchor, 3)
        rr = mrr_score(titles, anchor)
        hits1 += int(h1)
        hits3 += int(h3)
        mrr_sum += rr
        details.append(
            {"query": user_msg[:80], "anchor": anchor, "top3": titles[:3], "hit@1": h1, "hit@3": h3, "mrr": rr}
        )
    n = len(KNOWN_ANCHOR_QUERIES)
    return {
        "config": name,
        "n_queries": n,
        "hit@1": hits1 / n,
        "hit@3": hits3 / n,
        "mrr": mrr_sum / n,
        "query_details": details,
    }


async def main_async(args: argparse.Namespace) -> int:
    db_path = get_db_path()
    if not db_path.exists():
        print(f"SKIP: {db_path} not found — run init_db_ol.py first")
        return 2

    store = Store(db_path)
    await store.init_schema()
    print("Loading models…")
    warmup_embedding_model()
    if os.getenv("RERANKER_ENABLED", "1") == "1":
        warmup_reranker()

    results = []
    for cfg in CONFIGS:
        print(f"Config: {cfg['name']}…")
        results.append(await run_config(store, cfg["name"], cfg))

    print(f"\nE3 Catalog ablation (label={args.label})")
    print(f"{'config':<18} {'Hit@1':>8} {'Hit@3':>8} {'MRR':>8}")
    for r in results:
        print(f"{r['config']:<18} {r['hit@1']:>8.2f} {r['hit@3']:>8.2f} {r['mrr']:>8.2f}")

    best = max(results, key=lambda x: x["mrr"])
    metrics = {
        "n_queries": results[0]["n_queries"],
        "best_config": best["config"],
        "best_hit@1": best["hit@1"],
        "best_hit@3": best["hit@3"],
        "best_mrr": best["mrr"],
    }
    for r in results:
        prefix = r["config"]
        metrics[f"{prefix}_hit@1"] = r["hit@1"]
        metrics[f"{prefix}_hit@3"] = r["hit@3"]
        metrics[f"{prefix}_mrr"] = r["mrr"]

    if not args.no_save:
        json_path, md_path = (
            (args.json_out, args.json_out.with_suffix(".md"))
            if args.json_out
            else default_paths(EXPERIMENT, args.label)
        )
        payload = envelope(
            EXPERIMENT,
            args.label,
            metrics,
            details=results,
            notes="Gate G0 optional — catalog fallback tier baseline (RQ5). Run once, then freeze M1.6.",
            root=ROOT,
        )
        payload["_json_path"] = str(json_path.relative_to(ROOT))
        jp, mp = write_artifacts(payload, json_path=json_path, md_path=md_path)
        print(f"\nSaved:\n  {jp}\n  {mp}")

    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", default="baseline_catalog")
    parser.add_argument("--no-save", action="store_true")
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    raise SystemExit(main())
