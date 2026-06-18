"""M1.6 P1.7a: BM25 sparse retrieval + reciprocal rank fusion with dense channel."""

from __future__ import annotations

import math
import os
import re
from typing import Any

from app.books_ol_enrichment import normalize_enrichment_fields
from app.catalog_config import using_openlibrary_catalog

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

DEFAULT_RRF_K = 60
DEFAULT_CHANNEL_TOP_K = 50


def hybrid_retrieve_enabled(books: list[dict[str, Any]]) -> bool:
    """Use BM25+RRF when OL catalog enrichment is present (HYBRID_RETRIEVE=1)."""
    raw = os.getenv("HYBRID_RETRIEVE", "1").strip().lower()
    if raw in ("0", "false", "no"):
        return False
    if not using_openlibrary_catalog():
        return False
    if not books:
        return False
    with_signal = sum(
        1
        for b in books
        if (b.get("search_text_blob") or "").strip()
        or (b.get("tropes") or "").strip()
    )
    return with_signal >= min(3, len(books))


def rrf_k() -> int:
    raw = os.getenv("HYBRID_RRF_K", "").strip()
    return int(raw) if raw.isdigit() else DEFAULT_RRF_K


def channel_top_k() -> int:
    raw = os.getenv("HYBRID_CHANNEL_TOP_K", "").strip()
    return int(raw) if raw.isdigit() else DEFAULT_CHANNEL_TOP_K


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall((text or "").lower())


def bm25_document_text(book: dict[str, Any]) -> str:
    """Corpus document: prefer search_text_blob, else compose from enrichment + core fields."""
    blob = (book.get("search_text_blob") or "").strip()
    if blob:
        return blob
    row = normalize_enrichment_fields(book)
    parts = [
        str(book.get("title") or ""),
        str(book.get("author") or ""),
        " ".join(row.get("tropes") or []),
        " ".join(row.get("themes") or []),
        str(book.get("subjects") or ""),
        str(book.get("description") or ""),
        str(book.get("genres") or ""),
    ]
    return " ".join(p for p in parts if p).strip()


def bm25_query_from_blob(blob: str) -> str:
    """BM25 query text — omit anchor title line so we match facets, not the reference work."""
    if not blob.strip():
        return ""
    kept: list[str] = []
    for part in blob.split(". "):
        if part.startswith("Anchor reference"):
            continue
        kept.append(part)
    return ". ".join(kept).strip()


class BM25Index:
    """Okapi BM25 over tokenized documents (built per retrieve on filtered pool)."""

    def __init__(
        self,
        corpus: list[list[str]],
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self.corpus = corpus
        self.k1 = k1
        self.b = b
        self.n_docs = len(corpus)
        self.doc_lens = [len(doc) for doc in corpus]
        self.avgdl = sum(self.doc_lens) / self.n_docs if self.n_docs else 0.0
        self.df: dict[str, int] = {}
        for doc in corpus:
            for term in set(doc):
                self.df[term] = self.df.get(term, 0) + 1

    def score(self, query_tokens: list[str]) -> list[float]:
        if not self.n_docs or not query_tokens:
            return [0.0] * self.n_docs
        scores = [0.0] * self.n_docs
        for term in query_tokens:
            df = self.df.get(term)
            if not df:
                continue
            idf = math.log((self.n_docs - df + 0.5) / (df + 0.5) + 1.0)
            for i, doc in enumerate(self.corpus):
                tf = doc.count(term)
                if tf == 0:
                    continue
                dl = self.doc_lens[i]
                denom = tf + self.k1 * (1.0 - self.b + self.b * dl / max(self.avgdl, 1e-8))
                scores[i] += idf * (tf * (self.k1 + 1.0)) / denom
        return scores


def reciprocal_rank_fusion(
    ranked_id_lists: list[list[int]],
    *,
    k: int | None = None,
) -> dict[int, float]:
    """Merge ranked lists with RRF: sum 1 / (k + rank)."""
    k = k if k is not None else rrf_k()
    scores: dict[int, float] = {}
    for ranking in ranked_id_lists:
        for rank, book_id in enumerate(ranking, start=1):
            scores[book_id] = scores.get(book_id, 0.0) + 1.0 / (k + rank)
    return scores


def score_bm25_pool(
    books: list[dict[str, Any]],
    query_text: str,
) -> list[dict[str, Any]]:
    """Attach bm25_score to each book row (same order as input)."""
    if not books or not query_text.strip():
        return []

    docs = [tokenize(bm25_document_text(b)) for b in books]
    index = BM25Index(docs)
    q_tokens = tokenize(query_text)
    raw_scores = index.score(q_tokens)

    scored: list[dict[str, Any]] = []
    for book, bm25_score in zip(books, raw_scores):
        row = dict(book)
        row["bm25_score"] = float(bm25_score)
        scored.append(row)
    scored.sort(key=lambda b: -float(b.get("bm25_score", 0.0)))
    return scored


def _top_ranked_ids(
    scored: list[dict[str, Any]],
    score_key: str,
    *,
    channel_k: int,
) -> list[int]:
    """Ranked ids for one channel — prefer rows with positive score when any exist."""
    positive = [b for b in scored if float(b.get(score_key) or 0.0) > 0.0]
    ranked = positive[:channel_k] if positive else scored[:channel_k]
    return [int(b["id"]) for b in ranked if b.get("id") is not None]


def hybrid_fuse_dense_bm25(
    dense_scored: list[dict[str, Any]],
    books: list[dict[str, Any]],
    query_blob: str,
    *,
    channel_k: int | None = None,
) -> list[dict[str, Any]]:
    """
    RRF merge dense + BM25 channels.
    dense_scored must already include score (cosine) and optional _vec.
    """
    channel_k = channel_k if channel_k is not None else channel_top_k()
    query_text = bm25_query_from_blob(query_blob)

    bm25_scored = score_bm25_pool(books, query_text)
    if not bm25_scored:
        return dense_scored

    dense_ranked = _top_ranked_ids(dense_scored, "score", channel_k=channel_k)
    bm25_ranked = _top_ranked_ids(bm25_scored, "bm25_score", channel_k=channel_k)
    rrf_scores = reciprocal_rank_fusion([dense_ranked, bm25_ranked])

    dense_by_id = {int(b["id"]): float(b.get("score") or 0.0) for b in dense_scored if b.get("id") is not None}
    bm25_by_id = {int(b["id"]): float(b.get("bm25_score") or 0.0) for b in bm25_scored if b.get("id") is not None}
    by_id = {int(b["id"]): b for b in dense_scored if b.get("id") is not None}
    for row in bm25_scored:
        bid = row.get("id")
        if bid is None:
            continue
        bid = int(bid)
        if bid not in by_id:
            by_id[bid] = {k: v for k, v in row.items() if k != "bm25_score"}

    fused: list[dict[str, Any]] = []
    for book_id in sorted(
        rrf_scores.keys(),
        key=lambda bid: (
            -rrf_scores[bid],
            -bm25_by_id.get(bid, 0.0),
            -dense_by_id.get(bid, 0.0),
        ),
    ):
        base = dict(by_id.get(book_id, {}))
        if not base:
            continue
        rrf_score = rrf_scores[book_id]
        base["score"] = rrf_score
        base["rrf_score"] = rrf_score
        base["bm25_score"] = bm25_by_id.get(book_id, 0.0)
        fused.append(base)

    if not fused:
        return dense_scored
    return fused
