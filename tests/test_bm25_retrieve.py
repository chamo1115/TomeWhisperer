"""M1.6 Step 3: BM25 + RRF hybrid retrieval tests."""

from __future__ import annotations

import numpy as np
import pytest

from app.bm25_retrieve import (
    BM25Index,
    bm25_query_from_blob,
    hybrid_fuse_dense_bm25,
    reciprocal_rank_fusion,
    score_bm25_pool,
    tokenize,
)
from app.retrieve_pipeline import run_retrieve_pipeline


def test_tokenize_keeps_hyphenated_tropes():
    assert "found-family" in tokenize("Emphasize tropes: found-family, slow-burn")


def test_bm25_query_strips_anchor_line():
    blob = (
        "Anchor reference (do not recommend this title): Crime and Punishment. "
        "Emphasize tropes: psychological-thriller, literary-fiction"
    )
    q = bm25_query_from_blob(blob)
    assert "Crime and Punishment" not in q
    assert "psychological-thriller" in q


def test_reciprocal_rank_fusion_prefers_dual_channel_hits():
    dense = [1, 2, 3]
    sparse = [2, 1, 4]
    scores = reciprocal_rank_fusion([dense, sparse], k=60)
    assert scores[2] > scores[3]
    assert scores[1] > 0 and scores[2] > 0


def test_bm25_index_ranks_trope_match():
    docs = [
        tokenize("Dune Frank Herbert survival political-intrigue"),
        tokenize("psychological-thriller literary-fiction guilt redemption dostoevsky"),
    ]
    index = BM25Index(docs)
    scores = index.score(tokenize("psychological-thriller literary-fiction guilt"))
    assert scores[1] > scores[0]


def test_score_bm25_pool_orders_by_trope_blob():
    books = [
        {
            "id": 1,
            "title": "Wrong Pick",
            "search_text_blob": "space opera aliens distant planet",
        },
        {
            "id": 2,
            "title": "Right Pick",
            "search_text_blob": "psychological-thriller literary-fiction guilt morally-grey-protagonist",
        },
    ]
    ranked = score_bm25_pool(books, "Emphasize tropes: psychological-thriller, literary-fiction")
    assert ranked[0]["id"] == 2


def _book_with_vec(
    bid: int,
    title: str,
    *,
    search_blob: str,
    vec_direction: np.ndarray,
) -> dict:
    vec = vec_direction.astype(np.float32)
    vec /= np.linalg.norm(vec) + 1e-8
    return {
        "id": bid,
        "title": title,
        "author": "Author",
        "genres": "fiction",
        "avg_rating": 4.0,
        "description": title,
        "search_text_blob": search_blob,
        "embedding": vec.tobytes(),
    }


@pytest.mark.asyncio
async def test_hybrid_rrf_beats_dense_only_on_trope_query(monkeypatch):
    """BM25 should lift trope-matching book above dense-only winner."""
    monkeypatch.setenv("CATALOG_SOURCE", "openlibrary")
    monkeypatch.setenv("HYBRID_RETRIEVE", "1")

    query_dir = np.zeros(384, dtype=np.float32)
    query_dir[0] = 0.95
    query_dir[1] = 0.31
    query_dir /= np.linalg.norm(query_dir)
    dense_winner_dir = np.zeros(384, dtype=np.float32)
    dense_winner_dir[0] = 1.0
    trope_dir = np.zeros(384, dtype=np.float32)
    trope_dir[1] = 0.95
    trope_dir[0] = 0.31

    pool = [
        _book_with_vec(
            1,
            "Dense Winner",
            search_blob="generic adventure travel memoir",
            vec_direction=dense_winner_dir,
        ),
        _book_with_vec(
            2,
            "Trope Match",
            search_blob="psychological-thriller literary-fiction guilt redemption",
            vec_direction=trope_dir,
        ),
        _book_with_vec(
            3,
            "Filler Three",
            search_blob="cooking recipes kitchen",
            vec_direction=np.ones(384),
        ),
        _book_with_vec(
            4,
            "Filler Four",
            search_blob="sports biography",
            vec_direction=np.ones(384) * 0.5,
        ),
    ]

    blob = "Emphasize tropes: psychological-thriller, literary-fiction. Emphasize themes: guilt"

    dense_only = run_retrieve_pipeline(
        query_dir,
        pool,
        read_list=[],
        entities={},
        user_msg="psychological depth",
        top_k=1,
        retrieve_query_blob="",
    )
    hybrid = run_retrieve_pipeline(
        query_dir,
        pool,
        read_list=[],
        entities={},
        user_msg="psychological depth",
        top_k=1,
        retrieve_query_blob=blob,
    )

    assert dense_only[0]["id"] == 1
    assert hybrid[0]["id"] == 2


def test_hybrid_fuse_attaches_rrf_score():
    books = [
        {"id": 1, "title": "A", "search_text_blob": "psychological-thriller"},
        {"id": 2, "title": "B", "search_text_blob": "space-opera"},
    ]
    dense_scored = [
        {"id": 1, "title": "A", "score": 0.9, "_vec": np.array([1.0, 0.0])},
        {"id": 2, "title": "B", "score": 0.5, "_vec": np.array([0.0, 1.0])},
    ]
    fused = hybrid_fuse_dense_bm25(
        dense_scored,
        books,
        "Emphasize tropes: psychological-thriller",
        channel_k=2,
    )
    assert fused[0]["id"] == 1
    assert fused[0]["rrf_score"] > 0
