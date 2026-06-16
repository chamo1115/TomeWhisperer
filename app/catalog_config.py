"""Catalog source selection (Goodreads legacy vs Open Library)."""

from __future__ import annotations

import os

BOOKS_TABLE_GOODREADS = "books"
BOOKS_TABLE_OPENLIBRARY = "books_ol"


def catalog_source() -> str:
    """Active catalog source name (read from env each call)."""
    raw = os.getenv("CATALOG_SOURCE", "goodreads").strip().lower()
    if raw in ("openlibrary", "ol", "open_library"):
        return "openlibrary"
    return "goodreads"


def books_table() -> str:
    """SQLite table used for catalog reads/writes (retrieve, search, embeddings)."""
    if catalog_source() == "openlibrary":
        return BOOKS_TABLE_OPENLIBRARY
    return BOOKS_TABLE_GOODREADS


def using_openlibrary_catalog() -> bool:
    return books_table() == BOOKS_TABLE_OPENLIBRARY


def vector_candidate_pool_size() -> int:
    """
    Rows loaded for vector similarity before ranking.
    OL beta catalog (~5k works) uses a smaller default than Goodreads (~300k).
    """
    raw = os.getenv("VECTOR_CANDIDATE_POOL", "").strip()
    if raw.isdigit():
        return max(1, int(raw))
    return 500 if using_openlibrary_catalog() else 25000
