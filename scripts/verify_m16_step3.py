#!/usr/bin/env python3
"""
M1.6 retrieve smoke test: dense vs hybrid vs rerank on golden queries.

Usage:
  python scripts/verify_m16_step3.py --known-anchors
  python scripts/verify_m16_step3.py --query "survival sci-fi like The Martian"
  REC_QUERY_DECOMPOSE_LLM=1 python scripts/verify_m16_step3.py --known-anchors

Requires: data/tomewhisperer.db with books_ol enrichment (init_db_ol --append).
Set CATALOG_SOURCE=openlibrary in .env (this script defaults it if unset).
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("CATALOG_SOURCE", "openlibrary")

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")
os.environ.setdefault("CATALOG_SOURCE", "openlibrary")
os.environ.setdefault("REC_QUERY_DECOMPOSE_LLM", "0")

from app.embedder import embed_text, warmup_embedding_model
from app.rec_constraints import build_retrieve_query
from app.rec_query_decompose import build_retrieve_query_context
from app.reranker import recall_top_k, rerank_candidates, rerank_top_k, reranker_enabled, warmup_reranker
from app.retrieve_pipeline import run_retrieve_pipeline
from app.store import Store, get_db_path

# Queries paired with titles verified in books_ol (see --check-anchors).
KNOWN_ANCHOR_QUERIES: tuple[tuple[str, dict[str, str], str], ...] = (
    (
        "Survival and hard sci-fi like The Martian — something similarly grounded",
        {"rec_want": "survival hard sci-fi", "rec_avoid": ""},
        "The Martian",
    ),
    (
        "Historically inclined and suspenseful like The Da Vinci Code but set in Latin America",
        {"rec_want": "historical thriller Latin America", "rec_avoid": ""},
        "The Da Vinci Code",
    ),
    (
        "Space opera with political intrigue like Dune",
        {"rec_want": "space opera political intrigue", "rec_avoid": ""},
        "Dune",
    ),
    (
        "First-contact survival like Project Hail Mary",
        {"rec_want": "survival first contact sci-fi", "rec_avoid": ""},
        "Project Hail Mary",
    ),
)

LEGACY_GOLDEN_QUERIES: tuple[tuple[str, dict[str, str]], ...] = (
    (
        "Psychological depth as seen in Crime and Punishment",
        {"rec_want": "psychological depth", "rec_avoid": ""},
    ),
    (
        "Recommend my next read from my reading history",
        {"rec_want": "next book from reading history", "rec_avoid": ""},
    ),
)


def _tropes_preview(book: dict[str, Any], limit: int = 4) -> str:
    tropes = book.get("tropes") or []
    if isinstance(tropes, str):
        tropes = [t.strip() for t in tropes.split(",") if t.strip()]
    if not tropes:
        return "—"
    shown = ", ".join(tropes[:limit])
    if len(tropes) > limit:
        shown += "…"
    return shown


def _format_row(rank: int, book: dict[str, Any]) -> str:
    title = (book.get("title") or "?")[:48]
    author = (book.get("author") or "?").split(",")[0][:24]
    tropes = _tropes_preview(book)
    tier = book.get("enrichment_tier") or "?"
    score = book.get("score")
    rerank = book.get("rerank_score")
    score_s = f"{score:.4f}" if isinstance(score, (int, float)) else "—"
    if isinstance(rerank, (int, float)):
        score_s = f"rerank={rerank:.3f}"
    return (
        f"  {rank}. [{score_s}] {title} — {author} (tier {tier})\n"
        f"      tropes: {tropes}"
    )


async def _enrichment_stats(store: Store) -> tuple[int, int, int]:
    async with store.connection() as conn:
        cur = await conn.execute("SELECT COUNT(*) AS c FROM books_ol")
        total = (await cur.fetchone())["c"]
        cur = await conn.execute(
            """
            SELECT COUNT(*) AS c FROM books_ol
            WHERE search_text_blob IS NOT NULL AND TRIM(search_text_blob) != ''
            """
        )
        with_blob = (await cur.fetchone())["c"]
        cur = await conn.execute(
            """
            SELECT COUNT(*) AS c FROM books_ol
            WHERE tropes IS NOT NULL AND TRIM(tropes) NOT IN ('', '[]')
            """
        )
        with_tropes = (await cur.fetchone())["c"]
    return int(total), int(with_blob), int(with_tropes)


async def check_anchors(store: Store, titles: list[str]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for title in titles:
        rows = await store.search_books_by_title_author(title, limit=3)
        if not rows:
            found.append({"title": title, "in_catalog": False})
            continue
        best = rows[0]
        found.append(
            {
                "title": title,
                "in_catalog": True,
                "id": best.get("id"),
                "matched_title": best.get("title"),
                "tropes": best.get("tropes"),
                "themes": best.get("themes"),
                "tier": best.get("enrichment_tier"),
            }
        )
    return found


async def compare_query(
    store: Store,
    user_msg: str,
    entities: dict[str, str],
    *,
    top_k: int,
    read_list: list[dict[str, Any]],
    expected_anchor: str = "",
) -> None:
    query_ctx = await build_retrieve_query_context(
        store,
        user_msg,
        entities,
        read_list,
        taste_summary="",
        catalog_read_books=None,
    )
    query = build_retrieve_query(
        entities,
        user_msg,
        retrieve_query_blob=query_ctx.blob,
    )
    query_vec = embed_text(query)
    recall_k = recall_top_k() if reranker_enabled() else args.top_k
    pool = await store.fetch_rating_pool(exclude_ids=set())

    print("─" * 72)
    print(f"Query: {user_msg}")
    if expected_anchor:
        status = "✓" if query_ctx.anchor_in_catalog else "✗"
        print(f"Expected anchor «{expected_anchor}»: {status} (source={query_ctx.source})")
    else:
        print(f"Decompose source: {query_ctx.source} | anchor in catalog: {query_ctx.anchor_in_catalog}")
    if query_ctx.anchor_book:
        anchor = query_ctx.anchor_book
        print(
            f"Anchor row: {(anchor.get('title') or '?')[:40]} | "
            f"tropes: {_tropes_preview(anchor)} | tier: {anchor.get('enrichment_tier') or '?'}"
        )
    print(f"retrieve_query_blob:\n  {query_ctx.blob[:320]}{'…' if len(query_ctx.blob) > 320 else ''}")
    print("  (Note: result tropes below are on each *candidate book*, not extracted into the blob.)")
    print()

    prev_hybrid = os.environ.get("HYBRID_RETRIEVE", "1")
    try:
        os.environ["HYBRID_RETRIEVE"] = "0"
        dense = run_retrieve_pipeline(
            query_vec,
            pool,
            read_list=read_list,
            entities=entities,
            user_msg=user_msg,
            top_k=recall_k,
            retrieve_query_blob=query_ctx.blob,
        )
        os.environ["HYBRID_RETRIEVE"] = "1"
        hybrid = run_retrieve_pipeline(
            query_vec,
            pool,
            read_list=read_list,
            entities=entities,
            user_msg=user_msg,
            top_k=recall_k,
            retrieve_query_blob=query_ctx.blob,
        )
    finally:
        os.environ["HYBRID_RETRIEVE"] = prev_hybrid

    dense_ids = {b["id"] for b in dense[:top_k]}
    hybrid_ids = {b["id"] for b in hybrid[:top_k]}
    overlap = len(dense_ids & hybrid_ids)

    print(f"DENSE ONLY (HYBRID_RETRIEVE=0) — top {min(top_k, recall_k)}")
    for i, book in enumerate(dense[:top_k], 1):
        print(_format_row(i, book))
    print()
    print(f"HYBRID BM25+RRF (HYBRID_RETRIEVE=1) — top {min(top_k, recall_k)}")
    for i, book in enumerate(hybrid[:top_k], 1):
        print(_format_row(i, book))
    print()
    print(f"Overlap in top {top_k}: {overlap}/{top_k}")
    only_hybrid = [b for b in hybrid if b["id"] not in dense_ids]
    if only_hybrid:
        print("New in hybrid (not in dense top):")
        for book in only_hybrid[:3]:
            print(
                f"  + {(book.get('title') or '?')[:50]} (tier {book.get('enrichment_tier') or '?'})"
                f" — {_tropes_preview(book)}"
            )

    if reranker_enabled() and query_ctx.blob.strip() and hybrid:
        reranked = rerank_candidates(query_ctx.blob, hybrid, top_k=rerank_top_k())
        print()
        print(f"RERANKED (cross-encoder, top {rerank_top_k()}) — final locked picks")
        for i, book in enumerate(reranked, 1):
            print(_format_row(i, book))
    print()


async def run(args: argparse.Namespace) -> int:
    db_path = args.db or get_db_path()
    if not db_path.exists():
        print(f"Database not found: {db_path}", file=sys.stderr)
        print("Run init_db_ol.py first.", file=sys.stderr)
        return 1

    store = Store(db_path)
    await store.init_schema()
    total, with_blob, with_tropes = await _enrichment_stats(store)
    print(f"Catalog: {db_path}")
    print(f"books_ol: {total} rows | search_text_blob: {with_blob} | tropes: {with_tropes}")
    print(f"CATALOG_SOURCE={os.getenv('CATALOG_SOURCE')} | REC_QUERY_DECOMPOSE_LLM={os.getenv('REC_QUERY_DECOMPOSE_LLM')}")
    print()

    if args.check_anchors or args.known_anchors:
        titles = [q[2] for q in KNOWN_ANCHOR_QUERIES]
        print("Anchor title check:")
        for row in await check_anchors(store, titles):
            if not row["in_catalog"]:
                print(f"  ✗ NOT IN CATALOG: {row['title']}")
            else:
                print(
                    f"  ✓ id={row['id']} «{row['matched_title']}» tier={row['tier']} "
                    f"tropes={row['tropes']}"
                )
        print()

    if with_blob < 100:
        print("Warning: few enriched rows — hybrid may not help much.", file=sys.stderr)

    print("Loading embedding model…")
    warmup_embedding_model()
    if reranker_enabled():
        print("Loading reranker…")
        warmup_reranker()
    print("Ready.\n")

    read_list: list[dict[str, Any]] = []
    if args.phone:
        read_list = await store.get_read_list(args.phone)
        if read_list:
            print(f"Read list for {args.phone}: {len(read_list)} books (excluded from pool)\n")

    if args.query:
        queries: list[tuple[str, dict[str, str], str]] = [
            (args.query, {"rec_want": args.rec_want or "", "rec_avoid": ""}, "")
        ]
    elif args.known_anchors:
        queries = list(KNOWN_ANCHOR_QUERIES)
    else:
        queries = [(m, e, "") for m, e in LEGACY_GOLDEN_QUERIES]

    for user_msg, entities, expected_anchor in queries:
        await compare_query(
            store,
            user_msg,
            entities,
            top_k=args.top_k,
            read_list=read_list,
            expected_anchor=expected_anchor,
        )

    print("Done.")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare dense-only vs M1.6 hybrid retrieve")
    parser.add_argument("--db", type=Path, default=None, help="SQLite path (default: DATABASE_PATH)")
    parser.add_argument("--query", type=str, default="", help="Single custom query")
    parser.add_argument("--rec-want", type=str, default="", help="rec_want entity for --query")
    parser.add_argument("--top-k", type=int, default=5, help="Results per channel (default 5)")
    parser.add_argument(
        "--phone",
        type=str,
        default="",
        help="Optional phone — load read list to exclude those books",
    )
    parser.add_argument(
        "--known-anchors",
        action="store_true",
        help="Run queries anchored to titles verified in books_ol",
    )
    parser.add_argument(
        "--check-anchors",
        action="store_true",
        help="Print anchor title catalog lookup only (no retrieve)",
    )
    args = parser.parse_args()
    if args.check_anchors and not args.known_anchors and not args.query:
        args.known_anchors = False
    raise SystemExit(asyncio.run(run(args)))


if __name__ == "__main__":
    main()
