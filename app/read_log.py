"""Log books the user mentions having read (including combined read + rec messages)."""

from __future__ import annotations

import re
from typing import Any

from app.store import Store

READ_SIGNALS = (
    "recently read",
    "just read",
    "also read",
    "have also read",
    "finished reading",
    "finished",
    "i read",
    "i've read",
    "i have read",
    "already read",
)

FINISHED_TITLE_PATTERNS = (
    r"(?:recently|just)\s+read(?:ing)?\s+(.+?)(?:\s+and\s+(?:want|would|need|am|right)|[.,]|$)",
    r"(?:i\s+)?finished\s+reading\s+(.+?)(?:\s+and\s+(?:want|would|need|right)|[.,]|$)",
    r"(?:i\s+)?finished\s+(.+?)(?:\s+and\s+(?:want|would|need|right)|[.,]|$)",
    r"i(?:'ve|\s+have)?\s+(?:also\s+)?read\s+(.+?)(?:\s+and\s+(?:want|would|need)|[.,]|$)",
    r"(?:i\s+)?(?:have\s+)?also\s+read\s+(.+?)(?:[.,]|$)",
)


def _message_mentions_finished_book(user_msg: str) -> bool:
    lower = user_msg.lower()
    if re.search(
        r"\b(what book should i read|what should i read|read next|recommend|suggest)\b",
        lower,
    ):
        return False
    return any(signal in lower for signal in READ_SIGNALS)


def _finished_book_from_entities(entities: dict[str, Any]) -> tuple[str | None, str | None]:
    finished = entities.get("finished_book")
    if isinstance(finished, dict):
        title = (finished.get("title") or "").strip() or None
        author = (finished.get("author") or "").strip() or None
        if title:
            return title, author

    return None, None


def infer_finished_title(user_msg: str) -> str | None:
    for pattern in FINISHED_TITLE_PATTERNS:
        match = re.search(pattern, user_msg, re.IGNORECASE)
        if match:
            title = match.group(1).strip().rstrip(".,;")
            if len(title) > 2:
                return title
    return None


def resolve_finished_book(user_msg: str, entities: dict[str, Any]) -> tuple[str | None, str | None]:
    """Title/author for a book the user says they have read."""
    if not _message_mentions_finished_book(user_msg):
        return None, None

    title, author = _finished_book_from_entities(entities)
    if not title:
        title = infer_finished_title(user_msg)
    return title, author


def rating_from_sentiment(sentiment: str | None) -> int | None:
    if sentiment == "loved":
        return 5
    if sentiment == "liked":
        return 4
    if sentiment == "disliked":
        return 2
    return None


async def try_log_finished_book(
    store: Store,
    phone: str,
    user_msg: str,
    entities: dict[str, Any],
) -> str | None:
    """
    If the user mentioned a finished book, add it to read_list.
    Returns a short note to prepend to the bot reply, or None.
    """
    title, author = resolve_finished_book(user_msg, entities)
    if not title:
        return None

    matches = await store.search_books_by_title_author(title, author, limit=3)
    if not matches:
        await store.add_custom_read(phone, title, author)
        return (
            f"I've noted that you finished *{title}* — it's not in my catalog yet, "
            "but I'll remember it for your read list and future recommendations."
        )

    if len(matches) > 1 and not author:
        return None  # ambiguous; don't guess when combined with a rec request

    book = matches[0]
    if await store.is_on_read_list(phone, book["id"]):
        return f"*{book['title']}* is already on your read list."

    rating = rating_from_sentiment(entities.get("sentiment"))
    _added, removed_from_want = await store.add_to_read_list(phone, book["id"], rating=rating)
    if removed_from_want:
        return (
            f"Since you finished *{book['title']}*, I've added it to your read list "
            "and removed it from your want list."
        )
    return f"I've added *{book['title']}* by {book['author']} to your read list."
