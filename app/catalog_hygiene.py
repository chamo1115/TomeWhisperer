"""Filter bogus or misleading catalog rows before retrieval."""

from __future__ import annotations

import re
from typing import Any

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


def is_bad_catalog_row(book: dict[str, Any]) -> bool:
    """True when this row should never surface as a recommendation."""
    bid = book.get("id")
    if bid is not None and int(bid) in CATALOG_BLOCKLIST_IDS:
        return True
    title = str(book.get("title") or "")
    author = book.get("author")
    if is_title_author_mirror(title, author):
        return True
    return False


def filter_catalog_rows(books: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [b for b in books if not is_bad_catalog_row(b)]
