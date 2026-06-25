"""Paginated read/want list rendering for chat (M1.68)."""

from __future__ import annotations

import re
from typing import Any

LIST_PAGE_SIZE = 100

LIST_PAGE_READ_KEY = "list_page_read"
LIST_PAGE_WANT_KEY = "list_page_want"
LIST_PAGE_BOTH_KEY = "list_page_both"

_PAGE_NUM_RE = re.compile(r"\bpage\s+(\d+)\b", re.I)
_NEXT_PAGE_RE = re.compile(
    r"\b(?:next|more|continue|show\s+more)\b",
    re.I,
)


def _profile_page_key(list_target: str) -> str:
    if list_target == "read":
        return LIST_PAGE_READ_KEY
    if list_target == "want":
        return LIST_PAGE_WANT_KEY
    return LIST_PAGE_BOTH_KEY


def resolve_list_page(user_msg: str, profile: dict[str, Any], list_target: str) -> int:
    """Return 1-based page index for a list request."""
    msg = (user_msg or "").lower()
    key = _profile_page_key(list_target)

    if _PAGE_NUM_RE.search(msg):
        match = _PAGE_NUM_RE.search(msg)
        if match:
            return max(1, int(match.group(1)))

    if _NEXT_PAGE_RE.search(msg):
        prev = profile.get(key)
        try:
            return max(1, int(prev) + 1)
        except (TypeError, ValueError):
            return 2

    return 1


def list_page_profile_update(list_target: str, page: int) -> dict[str, int]:
    return {_profile_page_key(list_target): page}


def _format_book_line(book: dict[str, Any]) -> str:
    title = book.get("title") or "Unknown"
    author = book.get("author") or "Unknown"
    return f"- {title} by {author}"


def format_paginated_list(
    books: list[dict[str, Any]],
    *,
    heading: str,
    page: int,
    list_kind: str,
    page_size: int = LIST_PAGE_SIZE,
    empty_line: str = "- (empty)",
) -> tuple[str, int]:
    """
    Render one paginated list section.

    Returns (text, effective_page) — effective_page may be clamped down if page is past end.
    """
    total = len(books)
    if total == 0:
        return f"{heading}\n{empty_line}", 1

    max_page = max(1, (total + page_size - 1) // page_size)
    effective_page = min(max(1, page), max_page)
    start = (effective_page - 1) * page_size
    end = min(start + page_size, total)
    slice_ = books[start:end]

    lines = [heading]
    for book in slice_:
        lines.append(_format_book_line(book))

    noun = "book" if total == 1 else "books"
    if total <= page_size:
        lines.append(f"\n_{total} {noun} total._")
    else:
        lines.append(f"\n_Showing {start + 1}–{end} of {total} {noun}._")
        remaining = total - end
        if remaining > 0:
            next_n = min(page_size, remaining)
            if list_kind == "read":
                lines.append(f"Say *next read books* to see the next {next_n}.")
            elif list_kind == "want":
                lines.append(f"Say *next want list* to see the next {next_n}.")
            else:
                lines.append(f"Say *next page* to see more.")
        if effective_page > 1:
            lines.append(f"Say *{list_kind} list page 1* to go back to the start.")

    return "\n".join(lines), effective_page
