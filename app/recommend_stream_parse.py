"""Parse streamed plain-text recommendation replies into catalog book ids."""

from __future__ import annotations

import re
from typing import Any

from app.book_match import pick_best_match
from app.list_match_utils import title_matches_query
from app.rec_constraints import is_already_read


_PICK_LINE = re.compile(
    r"^\s*\d+\.\s+\*([^*]+)\*\s+by\s+(.+?)\s*$",
    re.IGNORECASE | re.MULTILINE,
)


def parse_streamed_pick_ids(
    text: str,
    candidates: list[dict[str, Any]],
    *,
    read_list: list[dict[str, Any]] | None = None,
) -> list[int]:
    """Match numbered *Title* by Author lines from a streamed rec reply."""
    if not text.strip() or not candidates:
        return []

    read_list = read_list or []
    ids: list[int] = []
    seen: set[int] = set()
    for title_raw, author_raw in _PICK_LINE.findall(text):
        title = title_raw.strip()
        author = author_raw.strip()
        if not title:
            continue
        pool = [
            c
            for c in candidates
            if title_matches_query(c.get("title") or "", title)
            or title_matches_query(title, c.get("title") or "")
        ]
        if not pool:
            continue
        book = pick_best_match(title, pool, author or None)
        if not book or book["id"] in seen:
            continue
        if read_list and is_already_read(book, read_list):
            continue
        seen.add(book["id"])
        ids.append(int(book["id"]))
        if len(ids) >= 3:
            break
    return ids
