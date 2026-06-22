"""Filter bogus or misleading catalog rows before retrieval."""

from __future__ import annotations

import re
from typing import Any

from app.books_ol_enrichment import parse_json_list_field
from app.catalog_config import using_openlibrary_catalog
from app.catalog_text_hygiene import (
    is_corrupt_catalog_row,
    is_junk_catalog_text,
)
from app.list_match_utils import normalize_title_key

# Known-bad Goodreads rows (anthology mislabeled as a single work, etc.)
CATALOG_BLOCKLIST_IDS: frozenset[int] = frozenset({11147})

_AUTHOR_LIKE_TITLE_RE = re.compile(
    r"^[a-z][a-z\s\.]{1,40}$"
)


def _primary_author_key(author: str | None) -> str:
    if not author:
        return ""
    return normalize_title_key(author.split(",")[0])


def is_title_author_mirror(title: str, author: str | None) -> bool:
    """Title is essentially the author name (e.g. 'C.S. Lewis' by C.S. Lewis)."""
    title_key = normalize_title_key(title)
    author_key = _primary_author_key(author)
    if not title_key or not author_key or len(title_key) < 4:
        return False
    if title_key == author_key:
        return True
    if title_key in author_key or author_key in title_key:
        if len(title_key.split()) <= 3 and _AUTHOR_LIKE_TITLE_RE.match(title_key):
            return True
    return False


def is_weak_retrieve_row(book: dict[str, Any]) -> bool:
    """Tier C / empty enrichment — poor hybrid and dense matches."""
    pitch = (book.get("llm_pitch_snippet") or "").strip()
    if pitch and is_junk_catalog_text(pitch, min_meaningful_len=25):
        return True
    if not (book.get("search_text_blob") or "").strip():
        return True
    tropes = parse_json_list_field(book.get("tropes"))
    tier = str(book.get("enrichment_tier") or "").upper()
    if tier == "C" and not tropes:
        return True
    return False


def is_bad_catalog_row(book: dict[str, Any]) -> bool:
    """True when this row should never surface as a recommendation."""
    bid = book.get("id")
    if bid is not None and int(bid) in CATALOG_BLOCKLIST_IDS:
        return True
    title = str(book.get("title") or "")
    author = book.get("author")
    if is_title_author_mirror(title, author):
        return True
    if using_openlibrary_catalog() and is_corrupt_catalog_row(book):
        return True
    return False


def filter_catalog_rows(books: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for book in books:
        if is_bad_catalog_row(book):
            continue
        if using_openlibrary_catalog() and is_weak_retrieve_row(book):
            continue
        out.append(book)
    return out
