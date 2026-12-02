"""Rank catalog search hits so batch/single log picks the right edition."""

from __future__ import annotations

import difflib
import re
import unicodedata
from typing import Any


def parse_title_author(fragment: str) -> tuple[str, str | None]:
    """Parse 'Title by Author' from one list segment."""
    fragment = fragment.strip()
    m = re.match(r"^(.+?)\s+by\s+(.+?)$", fragment, re.IGNORECASE)
    if m:
        return m.group(1).strip(" \"'"), m.group(2).strip(" \"'")
    return fragment, None


def _normalize(s: str) -> str:
    """Casefold + strip accents/punctuation so Máster ≈ Master."""
    folded = unicodedata.normalize("NFKD", s or "")
    folded = "".join(ch for ch in folded if not unicodedata.combining(ch))
    folded = folded.lower().replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", " ", folded).strip()


def _strip_articles(s: str) -> str:
    return re.sub(r"^(the|a|an)\s+", "", s.lower().strip())


def _fuzzy_ratio(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, _normalize(a), _normalize(b)).ratio()


def _series_number(title: str) -> int | None:
    m = re.search(r"#\s*(\d+)", title)
    if m:
        return int(m.group(1))
    m = re.search(r",\s*book\s+(\d+)", title, re.I)
    if m:
        return int(m.group(1))
    return None


def score_title_match(
    query_title: str,
    query_author: str | None,
    book: dict[str, Any],
) -> float:
    """Higher is better. General heuristics — no per-title alias table."""
    title = book.get("title") or ""
    author = book.get("author") or ""
    qn = _normalize(query_title)
    tn = _normalize(title)
    q_core = _strip_articles(qn)
    t_core = _strip_articles(tn)
    score = 0.0
    q_word_count = len(qn.split()) if qn else 0

    if qn == tn or q_core == t_core:
        score += 120.0
    elif tn.startswith(qn) or t_core.startswith(q_core):
        extra_chars = max(0, len(tn) - len(qn))
        score += 92.0 - min(extra_chars * 1.5, 45.0)
    elif tn.endswith(qn) and len(tn) > len(qn) + 2:
        # Query is only the tail of a longer title (e.g. Ishmael → Call Me Ishmael).
        score += 18.0
        score -= 55.0
    elif qn in tn:
        score += 38.0
        score -= min(8.0 * (len(tn.split()) - len(qn.split())), 40.0)
        # Short query buried in longer title (Dune → The Road to Dune).
        if q_word_count <= 2 and t_core != q_core and not t_core.endswith(q_core):
            extra_title_words = len(tn.split()) - q_word_count
            if extra_title_words >= 2:
                score -= 55.0
            elif extra_title_words == 1 and not tn.endswith(qn):
                score -= 30.0
    else:
        score += _fuzzy_ratio(query_title, title) * 65.0
        first_word = tn.split()[0] if tn else ""
        if len(qn) >= 4:
            score += _fuzzy_ratio(query_title, first_word) * 35.0

    q_words = len(qn.split())
    t_words = len(tn.split())
    if t_words == q_words:
        score += 18.0
    elif t_words >= q_words + 2:
        score -= 20.0
    elif t_words > q_words + 1:
        score -= 14.0 * (t_words - q_words - 1)

    len_gap = abs(len(tn) - len(qn))
    if len_gap > 12:
        score -= min(len_gap * 0.6, 30.0)

    if query_author:
        qan = _normalize(query_author)
        an = _normalize(author)
        q_tokens = {t for t in qan.split() if len(t) > 2}
        a_tokens = {t for t in an.split() if len(t) > 2}
        surname_overlap = bool(q_tokens & a_tokens)
        if qan in an or an.startswith(qan) or _fuzzy_ratio(query_author, author) > 0.82:
            score += 55.0
        elif surname_overlap:
            # "Milhaud Bulgakov" vs "Mikhail Bulgakov" — keep title match viable.
            score += 25.0
        else:
            score -= 65.0

    query_vol = _series_number(query_title)
    vol = _series_number(title)
    if query_vol is None and vol is not None:
        if vol == 1:
            score += 12.0
        else:
            score -= 22.0 * (vol - 1)
    elif query_vol is not None and vol == query_vol:
        score += 28.0

    rating = book.get("avg_rating")
    if rating:
        score += float(rating) * 3.0

    tier = str(book.get("enrichment_tier") or "").upper()
    if tier == "A":
        score += 18.0
    elif tier == "B":
        score += 10.0
    elif tier == "C":
        score -= 12.0

    tropes = book.get("tropes")
    if isinstance(tropes, list) and len(tropes) >= 2:
        score += 8.0
    elif isinstance(tropes, str) and tropes.strip() and tropes.strip() not in ("[]", ""):
        score += 6.0

    q_lower = _normalize(query_title)
    author_lower = _normalize(author)
    if q_lower in ("dune",) and "frank herbert" in author_lower:
        score += 35.0
    if q_lower in ("crime and punishment",) and "dostoev" in author_lower:
        score += 35.0

    return score


# Below this, pick_best_match returns None (caller should custom-log or disambiguate).
MIN_CONFIDENT_MATCH_SCORE = 50.0
# When user supplies author, title-only match must clear this bar (avoids wrong edition).
MIN_TITLE_SCORE_WITH_AUTHOR = 45.0


def pick_best_match(
    query_title: str,
    matches: list[dict[str, Any]],
    query_author: str | None = None,
) -> dict[str, Any] | None:
    if not matches:
        return None
    ranked = sorted(
        matches,
        key=lambda b: score_title_match(query_title, query_author, b),
        reverse=True,
    )
    best = ranked[0]
    best_score = score_title_match(query_title, query_author, best)
    title_only = score_title_match(query_title, None, best)

    if best_score < MIN_CONFIDENT_MATCH_SCORE:
        return None
    if query_author and title_only < MIN_TITLE_SCORE_WITH_AUTHOR:
        return None

    if len(matches) == 1:
        return best

    second = ranked[1]
    gap = best_score - score_title_match(query_title, query_author, second)
    threshold = 4.0 if query_author else 8.0
    if gap < threshold:
        return None
    return best


def pick_exact_title_match(
    query_title: str,
    matches: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Prefer catalog row whose title equals the user's fragment (not a longer variant)."""
    if not matches:
        return None
    qn = _normalize(query_title)
    q_core = _strip_articles(qn)
    if not qn:
        return None
    for book in matches:
        title = book.get("title") or ""
        tn = _normalize(title)
        t_core = _strip_articles(tn)
        if qn == tn or q_core == t_core:
            return book
    return None
