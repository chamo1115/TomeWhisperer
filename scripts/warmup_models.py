#!/usr/bin/env python3
"""One-time download of embedding + reranker weights (ModelScope or Hugging Face)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from app.embedder import resolve_embedding_model_path, warmup_embedding_model
from app.reranker import reranker_enabled, resolve_reranker_model_path, warmup_reranker


def main() -> None:
    print("Embedding model path:", resolve_embedding_model_path())
    warmup_embedding_model()
    print("Embedding model loaded OK.")
    if reranker_enabled():
        print("Reranker model path:", resolve_reranker_model_path())
        warmup_reranker()
        print("Reranker model loaded OK.")
    else:
        print("Reranker disabled (RERANKER_ENABLED=0 or CATALOG_SOURCE!=openlibrary).")
    print("Done — models are cached for future runs.")


if __name__ == "__main__":
    main()
