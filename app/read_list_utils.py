"""Read-list display and removal helpers."""

from __future__ import annotations

import re
from typing import Any


def looks_like_remove_read_request(user_msg: str) -> bool:
    msg = user_msg.lower().strip()
    if not re.search(r"\b(remove|delete|take off|drop)\b", msg):
        return False
    if any(
        p in msg
        for p in (
            "read list",
            "read books",
            "books i've read",
            "books i read",
            "books i have read",
            "completed list",
            "from my read",
        )
    ):
        return True
    if "read" in msg and re.search(r"\b(remove|delete)\b", msg):
        return True
    return False


def infer_remove_read_entities(user_msg: str, entities: dict[str, Any]) -> dict[str, Any]:
    from app.list_remove_utils import extract_remove_titles

    entities = dict(entities or {})
    msg = user_msg.lower()

    if entities.get("ordinal") is None:
        for word, num in (("first", 1), ("second", 2), ("third", 3)):
            if re.search(rf"\b(remove|delete)\s+(the\s+)?{word}\b", msg):
                entities["ordinal"] = num
                break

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
            r"\b(?:remove|delete|take off)\s+(.+?)\s+from\s+(?:my\s+)?(?:read|completed)",
            user_msg,
            re.IGNORECASE,
        )
        if m:
            entities["title"] = m.group(1).strip(" \"'")
        if not entities.get("title"):
            m = re.search(
                r"\b(?:remove|delete)\s+(?:the\s+)?(.+?)(?:\s+from|\s*$)",
                user_msg,
                re.IGNORECASE,
            )
            if m and "want" not in msg:
                entities["title"] = m.group(1).strip(" \"'")

    return entities
