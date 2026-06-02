"""Case- and punctuation-insensitive title matching for list operations."""

from __future__ import annotations

import re


def normalize_title_key(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def title_matches_query(query: str, catalog_title: str) -> bool:
    """
    True when query refers to the same book title (any casing/punctuation).
    e.g. 'call me ishmal', 'Call Me Ishmael', 'CALL ME ISHMAEL' all match.
    """
    q = normalize_title_key(query)
    t = normalize_title_key(catalog_title)
    if not q or not t:
        return False
    if q == t:
        return True
    if len(q) >= 4 and (q in t or t in q):
        return True
    # Allow small typos on short titles (e.g. ishmal → ishmael)
    if len(q) >= 5 and len(t) >= 5:
        from difflib import SequenceMatcher

        if SequenceMatcher(None, q, t).ratio() >= 0.88:
            return True
    return False
