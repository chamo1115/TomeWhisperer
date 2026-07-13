"""Paginated read/want list rendering for chat (M1.68)."""

from __future__ import annotations

import re
from typing import Any

LIST_PAGE_SIZE = 100

LIST_PAGE_READ_KEY = "list_page_read"
LIST_PAGE_WANT_KEY = "list_page_want"
LIST_PAGE_BOTH_KEY = "list_page_both"
LAST_LIST_KIND_KEY = "last_list_kind"

LIST_TRY_NEXT_FOOTER = (
    "\n**Actions**"
    "\n• *whisper [title] to a friend* / *whisper #N to a friend*"
    "\n• *recommend from my backlog*"
    "\n• *tell me more about [title]* / *tell me more about #N*"
    "\n• *help me find [title]* / *help me find #N*"
    "\n"
    "\n**Browse Memory**"
    "\n• *What did [name] recommend?*"
    "\n• *why did I save #N?* / *why did I save [title]?*"
    "\n• *Compare [title A] to [title B]*"
)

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


def list_page_profile_update(list_target: str, page: int) -> dict[str, int | str]:
    out: dict[str, int | str] = {_profile_page_key(list_target): page}
    if list_target in ("read", "want", "both"):
        out[LAST_LIST_KIND_KEY] = list_target if list_target != "both" else "read"
    return out


def _format_book_line(book: dict[str, Any], *, number: int | None = None) -> str:
    title = book.get("title") or "Unknown"
    author = book.get("author") or "Unknown"
    body = f"*{title}* by {author}"
    if number is not None:
        return f"{number}. {body}"
    return f"- {body}"


def format_paginated_list(
    books: list[dict[str, Any]],
    *,
    heading: str,
    page: int,
    list_kind: str,
    page_size: int = LIST_PAGE_SIZE,
    empty_line: str = "- (empty)",
    show_try_next_footer: bool = False,
) -> tuple[str, int]:
    """
    Render one paginated list section.

    Returns (text, effective_page) — effective_page may be clamped down if page is past end.
    """
    total = len(books)
    if total == 0:
        text = f"{heading}\n{empty_line}"
        if show_try_next_footer and list_kind in ("want", "read"):
            text += LIST_TRY_NEXT_FOOTER
        return text, 1

    max_page = max(1, (total + page_size - 1) // page_size)
    effective_page = min(max(1, page), max_page)
    start = (effective_page - 1) * page_size
    end = min(start + page_size, total)
    slice_ = books[start:end]

    lines = [heading]
    for i, book in enumerate(slice_):
        lines.append(_format_book_line(book, number=start + i + 1))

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

    if show_try_next_footer and effective_page == 1 and list_kind in ("want", "read"):
        lines.append(LIST_TRY_NEXT_FOOTER)

    return "\n".join(lines), effective_page
