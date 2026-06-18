"""M1.6 P1.7b: cross-encoder rerank over hybrid recall pool."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable

from app.bm25_retrieve import bm25_query_from_blob
from app.catalog_config import using_openlibrary_catalog
from app.catalog_pitches import enrichment_pitch_for_book
from app.embedder import modelscope_cache_dir

DEFAULT_RERANKER_MODEL = "BAAI/bge-reranker-v2-m3"
DEFAULT_MODELSCOPE_RERANKER_MODEL = "BAAI/bge-reranker-v2-m3"
DEFAULT_RECALL_TOP_K = 30
DEFAULT_RERANK_TOP_K = 3

_cross_encoder = None
_score_fn: Callable[[list[tuple[str, str]]], list[float]] | None = None


def _dir_has_weights(path: Path) -> bool:
    if not path.is_dir():
        return False
    names = {p.name for p in path.iterdir()}
    return bool(
        names & {"model.safetensors", "pytorch_model.bin", "config.json", "modules.json"}
    )


def resolve_reranker_model_path() -> str:
    """Local ModelScope/HF cache — one-time download, then fully offline."""
    local = os.getenv("RERANKER_MODEL_PATH", "").strip()
    if local and Path(local).is_dir() and _dir_has_weights(Path(local)):
        return local

    model_id = reranker_model_name()
    source = os.getenv("RERANKER_DOWNLOAD_SOURCE", "modelscope").strip().lower()

    if source == "modelscope":
        ms_id = os.getenv("MODELSCOPE_RERANKER_MODEL", DEFAULT_MODELSCOPE_RERANKER_MODEL)
        cached = modelscope_cache_dir(ms_id)
        if _dir_has_weights(cached):
            return str(cached)
        from modelscope import snapshot_download

        print(f"Downloading reranker from ModelScope (one-time): {ms_id}")
        return snapshot_download(ms_id)

    from huggingface_hub import snapshot_download

    try:
        return snapshot_download(model_id, local_files_only=True)
    except Exception:
        print(
            f"Downloading reranker from Hugging Face (one-time): {model_id}\n"
            "Tip: set HF_TOKEN in .env for faster downloads; or RERANKER_ENABLED=0 to skip."
        )
        return snapshot_download(model_id)


def reranker_enabled() -> bool:
    raw = os.getenv("RERANKER_ENABLED", "1").strip().lower()
    if raw in ("0", "false", "no"):
        return False
    return using_openlibrary_catalog()


def recall_top_k() -> int:
    raw = os.getenv("RETRIEVE_RECALL_TOP_K", "").strip()
    return int(raw) if raw.isdigit() else DEFAULT_RECALL_TOP_K


def rerank_top_k() -> int:
    raw = os.getenv("RERANK_TOP_K", "").strip()
    return int(raw) if raw.isdigit() else DEFAULT_RERANK_TOP_K


def reranker_model_name() -> str:
    return os.getenv("RERANKER_MODEL", DEFAULT_RERANKER_MODEL).strip() or DEFAULT_RERANKER_MODEL


def set_rerank_scorer(fn: Callable[[list[tuple[str, str]]], list[float]] | None) -> None:
    """Test hook — inject deterministic scores without loading CrossEncoder."""
    global _score_fn
    _score_fn = fn


def _resolve_cross_encoder():
    global _cross_encoder
    if _cross_encoder is None:
        from sentence_transformers import CrossEncoder

        model_path = resolve_reranker_model_path()
        _cross_encoder = CrossEncoder(model_path)
    return _cross_encoder


def warmup_reranker() -> None:
    """Load cross-encoder weights at process startup (not on first user message)."""
    if not reranker_enabled():
        return
    print("Loading reranker model (cached locally after first run)...")
    _resolve_cross_encoder()


def score_rerank_pairs(pairs: list[tuple[str, str]]) -> list[float]:
    if not pairs:
        return []
    if _score_fn is not None:
        return [float(s) for s in _score_fn(pairs)]
    model = _resolve_cross_encoder()
    raw = model.predict(pairs)
    return [float(s) for s in raw]


def rerank_query_text(query_blob: str) -> str:
    return bm25_query_from_blob(query_blob) or query_blob.strip()


def candidate_rerank_text(book: dict[str, Any]) -> str:
    """Document text for cross-encoder: pitch + search blob + title."""
    parts: list[str] = []
    pitch = enrichment_pitch_for_book(book)
    if pitch:
        parts.append(pitch)
    blob = (book.get("search_text_blob") or "").strip()
    if blob:
        parts.append(blob)
    title = (book.get("title") or "").strip()
    author = (book.get("author") or "").strip()
    if title:
        parts.append(f"{title} by {author}" if author else title)
    tropes = book.get("tropes") or []
    if isinstance(tropes, list) and tropes:
        parts.append("tropes: " + ", ".join(tropes))
    elif isinstance(tropes, str) and tropes.strip():
        parts.append(f"tropes: {tropes}")
    if not parts:
        parts.append((book.get("description") or book.get("genres") or "fiction")[:800])
    text = " ".join(parts)
    return text[:2000]


def rerank_candidates(
    query_blob: str,
    books: list[dict[str, Any]],
    *,
    top_k: int | None = None,
) -> list[dict[str, Any]]:
    """Score query vs each candidate; return top_k by rerank_score."""
    top_k = top_k if top_k is not None else rerank_top_k()
    if not books:
        return []
    if len(books) <= top_k:
        return [dict(b) for b in books]

    query = rerank_query_text(query_blob)
    if not query:
        return [dict(b) for b in books[:top_k]]

    pairs = [(query, candidate_rerank_text(book)) for book in books]
    scores = score_rerank_pairs(pairs)

    scored: list[dict[str, Any]] = []
    for book, score in zip(books, scores):
        row = dict(book)
        row["rerank_score"] = float(score)
        scored.append(row)
    scored.sort(key=lambda b: (-float(b.get("rerank_score", 0.0)), -float(b.get("score", 0.0))))
    return scored[:top_k]
