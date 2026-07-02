"""Case- and punctuation-insensitive title matching for list operations."""

from __future__ import annotations

import re


def normalize_title_key(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def _strip_leading_article(title: str) -> str:
    return re.sub(r"^(?:the|a|an)\s+", "", title.strip(), flags=re.I)


def title_matches_query(query: str, catalog_title: str) -> bool:
    """
    True when query refers to the same book title (any casing/punctuation).
    e.g. 'call me ishmal', 'Call Me Ishmael', 'CALL ME ISHMAEL' all match.

  Substring containment only applies when titles are nearly the same length —
  avoids 'Deep Learning' matching 'Understanding Deep Learning'.
    """
    q = normalize_title_key(_strip_leading_article(query))
    t = normalize_title_key(_strip_leading_article(catalog_title))
    if not q or not t:
        return False
    if q == t:
        return True

    from difflib import SequenceMatcher

    if len(q) >= 5 and len(t) >= 5:
        if SequenceMatcher(None, q, t).ratio() >= 0.88:
            return True

    shorter, longer = (q, t) if len(q) <= len(t) else (t, q)
    if len(shorter) >= 4 and shorter in longer:
        if len(shorter) / len(longer) >= 0.85:
            return True
        # Bare title re-import matches stored "Title by Author" custom rows.
        if longer.startswith(shorter + " by "):
            return True

    return False
