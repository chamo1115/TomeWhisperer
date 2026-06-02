"""Parse multiple titles from remove/delete list messages."""

from __future__ import annotations

import re

from app.book_match import parse_title_author
from app.title_list_parse import clean_title_fragment, split_title_segments

MAX_BATCH_REMOVE = 8

_REMOVE_PREAMBLE_PATTERNS = (
    r"^(?:please\s+)?(?:remove|delete|take off|drop)\s+",
    r"^(?:please\s+)?(?:remove|delete)\s+(?:these|the following|all|the)?\s*",
)

_LIST_TAIL_PATTERNS = (
    r"\s+from\s+(?:my\s+)?(?:read|completed)(?:\s+list|\s+books?)?\s*$",
    r"\s+from\s+(?:my\s+)?(?:want|to-read|wants)(?:\s+list)?\s*$",
    r"\s+off\s+(?:my\s+)?(?:read|want)\s+list\s*$",
)


def _strip_list_tail(segment: str) -> str:
    out = segment.strip()
    for pat in _LIST_TAIL_PATTERNS:
        out = re.sub(pat, "", out, flags=re.IGNORECASE).strip()
    return out


def extract_remove_titles(user_msg: str) -> list[str]:
    """
    Split 'delete Dune, God Emperor of Dune, and The Martian from my read list'
    into individual title fragments.
    """
    if not user_msg.strip():
        return []

    segment = user_msg.strip()
    for pat in _REMOVE_PREAMBLE_PATTERNS:
        segment = re.sub(pat, "", segment, count=1, flags=re.IGNORECASE).strip()

    segment = _strip_list_tail(segment)
    if not segment:
        return []

    titles: list[str] = []
    seen: set[str] = set()
    for part in split_title_segments(segment):
        raw = part.strip(" \"'")
        if not raw:
            continue
        title, _author = parse_title_author(raw)
        cleaned = clean_title_fragment(title) or clean_title_fragment(raw)
        if not cleaned or len(cleaned) < 2:
            continue
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        titles.append(raw if " by " in raw.lower() else cleaned)
        if len(titles) >= MAX_BATCH_REMOVE:
            break
    return titles
