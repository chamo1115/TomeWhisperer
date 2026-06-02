"""M1.5 retrieval: filter-before-rank pipeline with work dedupe and diversity."""

from __future__ import annotations

from typing import Any

import numpy as np

from app.catalog_hygiene import filter_catalog_rows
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


def dedupe_pool_by_work(books: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep one catalog row per work — highest avg_rating wins."""
    by_work: dict[str, dict[str, Any]] = {}
    for book in books:
        key = work_key_for_book(book)
        if not key:
            continue
        existing = by_work.get(key)
        if existing is None:
            by_work[key] = book
            continue
        rating = float(book.get("avg_rating") or 0)
        existing_rating = float(existing.get("avg_rating") or 0)
        if rating > existing_rating:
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
    cleaned: list[dict[str, Any]] = []
    for book in books:
        row = {k: v for k, v in book.items() if k not in ("embedding", "_vec")}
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
) -> list[dict[str, Any]]:
    """
    P1.4 order: work dedupe → read exclusion → prior rec exclusion → avoid drop
    → genre filter → score all → diverse top-k.
    """
    prior_books = prior_books or []
    if not pool:
        return []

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

    scored = score_candidate_pool(query_vec, books)
    if not scored:
        return []

    diverse = select_diverse_top_k(scored, top_k=top_k)
    return strip_pipeline_internals(diverse)
