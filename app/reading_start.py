"""Chat capture: user marks a want-list book as currently reading (M1.71.2 v0)."""

from __future__ import annotations

import re
from typing import Any

_START_PATTERNS = (
    r"\bi(?:'m| am)\s+(?:currently\s+)?reading\s+(.+?)\s*$",
    r"\bi\s+started\s+(?:reading\s+)?(.+?)\s*$",
    r"\bstarted\s+reading\s+(.+?)\s*$",
    r"\bi(?:'m| am)\s+in\s+(?:the\s+)?middle\s+of\s+(.+?)\s*$",
)


def looks_like_started_reading(user_msg: str) -> bool:
    return extract_started_reading_title(user_msg) is not None


def extract_started_reading_title(user_msg: str) -> str | None:
    text = (user_msg or "").strip()
    if not text or len(text) > 280:
        return None
    lower = text.casefold()
    if re.search(r"\b(?:finished|completed|dnf|abandoned)\b", lower):
        return None
    for pat in _START_PATTERNS:
        m = re.search(pat, text, re.I)
        if m:
            title = m.group(1).strip(" .,;\"'")
            title = re.sub(r"\s+by\s+.+$", "", title, flags=re.I).strip()
            if len(title) >= 3:
                return title
    return None


async def apply_started_reading(
    store: Any,
    phone: str,
    user_msg: str,
) -> str | None:
    """Record ``started_reading`` when the message names a want-list title."""
    from app.list_match_utils import title_matches_query
    from app.reading_sessions import fetch_currently_reading, record_started_reading

    title = extract_started_reading_title(user_msg)
    if not title:
        return None
    want_rows = await store.get_want_list(phone)
    match: dict[str, Any] | None = None
    for row in want_rows:
        if title_matches_query(title, row.get("title") or ""):
            match = row
            break
    if not match:
        return (
            f"I couldn't match *{title}* on your want list — "
            "try the exact title or add it first."
        )
    for open_row in await fetch_currently_reading(store, phone, want_rows=want_rows):
        if title_matches_query(title, open_row.get("title") or ""):
            return f"You're already marked as reading *{match['title']}*."
    book_id = match.get("id")
    await record_started_reading(
        store,
        phone,
        book_id=int(book_id) if book_id is not None else None,
        title=match.get("title"),
        author=match.get("author"),
    )
    return (
        f"Got it — I'll treat *{match['title']}* as in progress and "
        f"leave it out of What next? picks until you finish or abandon it."
    )
