"""Sentence-transformers embedding helper."""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np

_model = None

DEFAULT_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def modelscope_cache_dir(model_id: str) -> Path:
    base = Path(os.getenv("MODELSCOPE_CACHE", Path.home() / ".cache" / "modelscope" / "hub"))
    return base / "models" / model_id


def _dir_has_weights(path: Path) -> bool:
    if not path.is_dir():
        return False
    names = {p.name for p in path.iterdir()}
    return bool(
        names & {"model.safetensors", "pytorch_model.bin", "config.json", "modules.json"}
    )


def resolve_embedding_model_path() -> str:
    """Return a local directory or Hugging Face model id for SentenceTransformer."""
    local = os.getenv("EMBEDDING_MODEL_PATH", "").strip()
    if local and Path(local).is_dir():
        return local

    model_id = os.getenv("EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)
    source = os.getenv("EMBEDDING_DOWNLOAD_SOURCE", "huggingface").strip().lower()

    if source == "modelscope":
        ms_id = os.getenv("MODELSCOPE_EMBEDDING_MODEL", model_id)
        cached = modelscope_cache_dir(ms_id)
        if _dir_has_weights(cached):
            return str(cached)

        from modelscope import snapshot_download

        print(f"Downloading embedding model from ModelScope (one-time): {ms_id}")
        return snapshot_download(ms_id)

    return model_id


def warmup_embedding_model() -> None:
    """Load weights into memory. Call once at process startup, not on first user message."""
    get_embedding_model()


def get_embedding_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        model_path = resolve_embedding_model_path()
        _model = SentenceTransformer(model_path)
    return _model


def embed_text(text: str) -> np.ndarray:
    model = get_embedding_model()
    vec = model.encode(text, normalize_embeddings=True)
    return np.asarray(vec, dtype=np.float32)


def _embed_char_limit(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if raw.isdigit():
        return max(1, int(raw))
    return default


def book_embed_text(title: str, author: str, genres: str, description: str) -> str:
    """
  Build text for catalog embedding. MiniLM-L6 allows ~256 tokens total; we cap
  genre blob shorter so more of the budget goes to description.
  """
    genre_cap = _embed_char_limit("BOOK_EMBED_GENRES_CHARS", 120)
    desc_cap = _embed_char_limit("BOOK_EMBED_DESCRIPTION_CHARS", 600)
    genre_blob = (genres or "unknown")[:genre_cap]
    desc = (description or "")[:desc_cap]
    return f"{title} by {author}. Subjects: {genre_blob}. {desc}"


def catalog_embed_text(row: dict) -> str:
    """Prefer M1.75c synthetic embed_text when present."""
    synthetic = (row.get("embed_text") or "").strip()
    if synthetic:
        cap = _embed_char_limit("BOOK_EMBED_DESCRIPTION_CHARS", 600) + 400
        return synthetic[:cap]
    return book_embed_text(
        row.get("title") or "",
        row.get("author") or "",
        row.get("genres") or row.get("subjects") or "",
        row.get("description") or "",
    )
