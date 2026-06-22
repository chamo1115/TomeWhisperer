"""M1.5–M1.6 retrieval: filter-before-rank with optional BM25 + dense RRF hybrid."""

from __future__ import annotations

import os
from typing import Any

import numpy as np

from app.audience_filter import filter_by_reader_audience
from app.reader_mode import (
    ReaderModeContext,
    apply_mode_affinity,
    filter_by_reader_mode,
    infer_reader_mode,
    mmr_lambda_for_mode,
)
from app.bm25_retrieve import hybrid_fuse_dense_bm25, hybrid_retrieve_enabled
from app.catalog_hygiene import filter_catalog_rows
from app.books_ol_enrichment import has_enrichment_in_db
from app.rec_constraints import (
    avoid_hit_count,
    filter_candidates_for_request,
    filter_out_prior_recommendations,
    filter_out_read_books,
    infer_avoid_from_message,
    parse_avoid_terms,
    titles_refer_to_same_work,
)
from app.store import blob_to_embedding
from app.work_match import work_key_for_book


def _author_key(author: str | None) -> str:
    if not author:
        return ""
    return author.split(",")[0].strip().lower()


def _catalog_row_rank(book: dict[str, Any]) -> tuple[float, int, int]:
    """Sort key for dedupe: prefer higher rating, then enrichment, then tier A/B/C."""
    rating = float(book.get("avg_rating") or 0)
    enriched = 1 if has_enrichment_in_db(book) else 0
    tier = str(book.get("enrichment_tier") or "").upper()
    tier_rank = {"A": 3, "B": 2, "C": 1}.get(tier, 0)
    return (rating, enriched, tier_rank)


def dedupe_pool_by_work(books: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep one catalog row per work — best rating + enrichment wins."""
    by_work: dict[str, dict[str, Any]] = {}
    for book in books:
        key = work_key_for_book(book)
        if not key:
            continue
        existing = by_work.get(key)
        if existing is None:
            by_work[key] = book
            continue
        if _catalog_row_rank(book) > _catalog_row_rank(existing):
            by_work[key] = book
    return list(by_work.values())


def hard_drop_avoid_candidates(
    candidates: list[dict[str, Any]],
    rec_avoid: str | None,
    *,
    hard_drop_at: int = 1,
) -> list[dict[str, Any]]:
    """Remove books that strongly match avoid terms before similarity ranking."""
    terms = parse_avoid_terms(rec_avoid)
    if not terms or not candidates:
        return candidates

    kept = [b for b in candidates if avoid_hit_count(b, terms) < hard_drop_at]
    if kept:
        return kept

    # Fallback: keep least-bad matches rather than returning nothing.
    return sorted(candidates, key=lambda b: (avoid_hit_count(b, terms), -float(b.get("avg_rating") or 0)))[
        : max(5, len(candidates) // 4)
    ]


def score_candidate_pool(
    query_vec: np.ndarray,
    books: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Attach similarity score (and temp _vec) to each book row."""
    if not books:
        return []

    query = query_vec.astype(np.float32)
    query = query / (np.linalg.norm(query) + 1e-8)
    scored: list[dict[str, Any]] = []

    for book in books:
        blob = book.get("embedding")
        if not blob:
            continue
        vec = blob_to_embedding(blob).astype(np.float32)
        norm = np.linalg.norm(vec) + 1e-8
        unit = vec / norm
        row = dict(book)
        row["score"] = float(np.dot(unit, query))
        row["_vec"] = unit
        scored.append(row)

    scored.sort(key=lambda b: -float(b.get("score", 0.0)))
    return scored


def _diversity_similarity(a: dict[str, Any], b: dict[str, Any]) -> float:
    if titles_refer_to_same_work(
        a.get("title") or "",
        b.get("title") or "",
        author_a=a.get("author"),
        author_b=b.get("author"),
    ):
        return 1.0
    if _author_key(a.get("author")) and _author_key(a.get("author")) == _author_key(b.get("author")):
        return 0.5
    va = a.get("_vec")
    vb = b.get("_vec")
    if va is not None and vb is not None:
        return max(0.0, float(np.dot(va, vb)))
    return 0.0


def select_diverse_top_k(
    scored: list[dict[str, Any]],
    *,
    top_k: int = 10,
    lambda_param: float = 0.65,
) -> list[dict[str, Any]]:
    """MMR-style selection: relevance minus redundancy vs already picked."""
    if not scored:
        return []

    remaining = list(scored)
    selected: list[dict[str, Any]] = []

    while remaining and len(selected) < top_k:
        if not selected:
            selected.append(remaining.pop(0))
            continue

        best_idx = 0
        best_mmr = float("-inf")
        for idx, cand in enumerate(remaining):
            max_sim = max(_diversity_similarity(cand, picked) for picked in selected)
            mmr = lambda_param * float(cand.get("score", 0.0)) - (1.0 - lambda_param) * max_sim
            if mmr > best_mmr:
                best_mmr = mmr
                best_idx = idx
        selected.append(remaining.pop(best_idx))

    return selected


def strip_pipeline_internals(books: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Remove embedding blobs and temp vectors before passing to graph state."""
    drop = ("embedding", "_vec", "bm25_score", "rrf_score", "rerank_score", "mode_affinity")
    cleaned: list[dict[str, Any]] = []
    for book in books:
        row = {k: v for k, v in book.items() if k not in drop}
        cleaned.append(row)
    return cleaned


def run_retrieve_pipeline(
    query_vec: np.ndarray,
    pool: list[dict[str, Any]],
    *,
    read_list: list[dict[str, Any]],
    prior_books: list[dict[str, Any]] | None = None,
    entities: dict[str, Any],
    user_msg: str,
    top_k: int = 10,
    retrieve_query_blob: str = "",
    reader_mode_ctx: ReaderModeContext | None = None,
) -> list[dict[str, Any]]:
    """
    P1.4 order: work dedupe → read exclusion → prior rec exclusion → avoid drop
    → genre filter → score (hybrid RRF or dense-only) → diverse top-k.
    """
    prior_books = prior_books or []
    if not pool:
        return []

    mode_ctx = reader_mode_ctx or infer_reader_mode(
        read_list,
        user_msg,
        entities=entities,
    )

    pool = filter_catalog_rows(pool)
    books = dedupe_pool_by_work(pool)
    books = filter_out_read_books(books, read_list)
    books = filter_out_prior_recommendations(books, prior_books)

    avoid_merged = entities.get("rec_avoid")
    avoid_msg = infer_avoid_from_message(user_msg) or ""
    if avoid_msg:
        avoid_merged = f"{avoid_merged or ''}; {avoid_msg}".strip("; ")
    books = hard_drop_avoid_candidates(books, avoid_merged, hard_drop_at=1)
    books = filter_candidates_for_request(books, entities, user_msg)
    books = filter_by_reader_mode(
        books,
        mode_ctx,
        read_list,
        explicit_audience=entities.get("target_audience"),
    )

    scored = score_candidate_pool(query_vec, books)
    if not scored:
        return []

    use_hybrid = (
        hybrid_retrieve_enabled(books)
        and retrieve_query_blob.strip()
    )
    if use_hybrid:
        scored = hybrid_fuse_dense_bm25(scored, books, retrieve_query_blob)
        if os.getenv("DEBUG_RETRIEVE", "").strip() in ("1", "true", "yes"):
            import sys

            print(
                f"[retrieve] hybrid RRF on {len(books)} books, blob={retrieve_query_blob[:120]}…",
                file=sys.stderr,
            )

    scored = apply_mode_affinity(scored, mode_ctx)
    mmr_lambda = mmr_lambda_for_mode(
        mode_ctx,
        exclude_prior=bool(entities.get("exclude_prior_recommendations")),
    )
    diverse = select_diverse_top_k(scored, top_k=top_k, lambda_param=mmr_lambda)
    return strip_pipeline_internals(diverse)
