"""Want-list management helpers (remove by ordinal or title)."""

from __future__ import annotations

import re
from typing import Any


REMOVE_WANT_PHRASES = (
    "remove from want",
    "remove from my want",
    "delete from want",
    "delete from my want",
    "take off want",
    "take off my want",
    "remove from to-read",
    "delete from to-read",
    "remove first",
    "remove second",
    "remove third",
    "delete first",
    "delete second",
    "delete third",
    "remove from list",
    "delete from list",
    "off my want",
    "off the want",
)


def looks_like_remove_want_request(user_msg: str) -> bool:
    msg = user_msg.lower().strip()
    if "want" not in msg and "to-read" not in msg and "to read list" not in msg:
        if not re.search(r"\b(remove|delete|take off)\b", msg):
            return False
    if any(p in msg for p in REMOVE_WANT_PHRASES):
        return True
    if re.search(r"\b(remove|delete)\b.+\b(wants?|saved|to-read)\b", msg):
        return True
    if re.search(r"\b(remove|delete)\s+(the\s+)?(first|second|third|\d+)\b", msg) and (
        "want" in msg or "list" in msg
    ):
        return True
    return False


def infer_remove_want_entities(user_msg: str, entities: dict[str, Any]) -> dict[str, Any]:
    entities = dict(entities or {})
    msg = user_msg.lower()

    if entities.get("ordinal") is None:
        for word, num in (
            ("first", 1),
            ("second", 2),
            ("third", 3),
            ("1st", 1),
            ("2nd", 2),
            ("3rd", 3),
        ):
            if re.search(rf"\b(remove|delete|take off)\s+(the\s+)?{word}\b", msg):
                entities["ordinal"] = num
                break
        m = re.search(r"\b(remove|delete)\s+#?(\d+)\b", msg)
        if m:
            entities["ordinal"] = int(m.group(2))

    from app.list_remove_utils import extract_remove_titles

    titles = entities.get("book_titles")
    if not isinstance(titles, list) or len(titles) < 2:
        extracted = extract_remove_titles(user_msg)
        if len(extracted) >= 2:
            entities["book_titles"] = extracted
            entities["multiple_books"] = True
        elif len(extracted) == 1:
            entities.setdefault("title", extracted[0])

    if not entities.get("title") and not entities.get("book_titles"):
        m = re.search(
            r"\b(?:remove|delete|take off)\s+(.+?)\s+from\s+(?:my\s+)?(?:want|wants|to-read)",
            user_msg,
            re.IGNORECASE,
        )
        if m:
            entities["title"] = m.group(1).strip(" \"'")

    return entities
