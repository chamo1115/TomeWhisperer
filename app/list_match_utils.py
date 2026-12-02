"""Case- and punctuation-insensitive title matching for list operations."""

from __future__ import annotations

import re


def normalize_title_key(title: str) -> str:
    from app.ingest_title import fold_accents

    folded = fold_accents(title or "").lower()
    # Angels & Demons ≈ Angels and Demons
    folded = folded.replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", " ", folded).strip()


def title_sql_like_needles(title: str) -> list[str]:
    """SQL LIKE needles so ``and`` / ``&`` title variants still hit catalog rows."""
    from app.ingest_title import title_for_catalog_search

    raw = title_for_catalog_search(title).lower().strip()
    if not raw:
        return []
    needles = [raw]
    if " and " in raw:
        needles.append(raw.replace(" and ", " & "))
    if " & " in raw:
        needles.append(raw.replace(" & ", " and "))
    # Collapse spaced ampersand variants already covered; keep order, drop dups.
    out: list[str] = []
    seen: set[str] = set()
    for n in needles:
        n = re.sub(r"\s+", " ", n).strip()
        if n and n not in seen:
            seen.add(n)
            out.append(n)
    return out


def _strip_leading_article(title: str) -> str:
    return re.sub(r"^(?:the|a|an)\s+", "", title.strip(), flags=re.I)


def _is_token_prefix_extension(a: str, b: str) -> bool:
    """True when one title is the other plus extra trailing token(s).

    Catches false friends like ``My Local Zine Title`` vs ``… Title Two``
    and ``Dune`` vs ``Dune Messiah`` that SequenceMatcher otherwise conflates.
    """
    ta, tb = a.split(), b.split()
    if not ta or not tb or len(ta) == len(tb):
        return False
    shorter, longer = (ta, tb) if len(ta) < len(tb) else (tb, ta)
    return longer[: len(shorter)] == shorter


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

    shorter, longer = (q, t) if len(q) <= len(t) else (t, q)
    # Bare title re-import matches stored "Title by Author" custom rows.
    if len(shorter) >= 4 and longer.startswith(shorter + " by "):
        return True

    # Distinct books that share a prefix must not collapse (Zine / Zine Two).
    if _is_token_prefix_extension(q, t):
        return False

    from difflib import SequenceMatcher

    if len(q) >= 5 and len(t) >= 5:
        if SequenceMatcher(None, q, t).ratio() >= 0.88:
            return True

    if len(shorter) >= 4 and shorter in longer:
        if len(shorter) / len(longer) >= 0.85:
            return True

    return False
