"""Canonical work identity for dedupe, exclusion, and same-title matching."""

from __future__ import annotations

import re

from app.list_match_utils import normalize_title_key, title_matches_query

# Collection / anthology stems: "Selected Stories of Author" → "selected stories"
_COLLECTION_STEMS = (
    "selected stories",
    "collected stories",
    "complete stories",
    "short stories",
    "great short works",
    "selected works",
    "complete works",
    "collected works",
    "the portable",
    "essential stories",
)

_EDITION_SUFFIX_RE = re.compile(
    r"\s+(media tie in|movie tie in|special edition|anniversary edition|tie in edition).*$"
)


def _primary_author_key(author: str | None) -> str:
    if not author:
        return ""
    return normalize_title_key(author.split(",")[0])


def normalize_work_key(title: str, author: str | None = None) -> str:
    """
    Canonical key for one literary work across edition / anthology title variants.
    e.g. 'Selected Stories' and 'Selected Stories of Anton Chekhov' → 'selected stories'
    """
    key = normalize_title_key(title)
    key = re.sub(r"\s#\s*\d+.*$", "", key).strip()
    key = re.sub(r"\s+\(\s*book\s+\d+.*\)$", "", key).strip()
    key = _EDITION_SUFFIX_RE.sub("", key).strip()
    key = re.sub(r"\s+volume\s+[ivx\d]+.*$", "", key).strip()

    for stem in _COLLECTION_STEMS:
        if key == stem or key.startswith(stem + " of "):
            return stem

    author_key = _primary_author_key(author)
    if author_key and key.endswith(" of " + author_key):
        prefix = key[: -len(" of " + author_key)].strip()
        if prefix:
            for stem in _COLLECTION_STEMS:
                if prefix == stem or prefix.startswith(stem + " "):
                    return stem
            if len(prefix.split()) >= 2:
                return prefix

    # "Great Short Works of Fyodor Dostoevsky" → "great short works"
    m = re.match(r"^(.+?)\s+of\s+([a-z][a-z\s]{2,})$", key)
    if m:
        prefix, suffix = m.group(1).strip(), m.group(2).strip()
        for stem in _COLLECTION_STEMS:
            if prefix == stem or prefix.startswith(stem):
                return stem
        if author_key and (suffix == author_key or suffix in author_key or author_key in suffix):
            if len(prefix.split()) >= 2:
                return prefix

    return key


def titles_refer_to_same_work(
    title_a: str,
    title_b: str,
    *,
    author_a: str | None = None,
    author_b: str | None = None,
) -> bool:
    """True when two catalog titles refer to the same work (any edition/anthology label)."""
    if not title_a or not title_b:
        return False

    ka = normalize_work_key(title_a, author_a)
    kb = normalize_work_key(title_b, author_b)
    if ka == kb:
        return True

    if len(ka) >= 8 and len(kb) >= 8:
        short, long = (ka, kb) if len(ka) <= len(kb) else (kb, ka)
        if long == short or long.startswith(short + " "):
            if len(short.split()) >= 2:
                return True

    if title_matches_query(title_a, title_b) or title_matches_query(title_b, title_a):
        return True

    return False


def work_key_for_book(book: dict) -> str:
    return normalize_work_key(book.get("title") or "", book.get("author"))
