"""Log books the user mentions having read (including combined read + rec messages)."""

from __future__ import annotations

import re
from typing import Any

from app.book_match import pick_best_match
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

# Preference prose after the finished title — not additional books to log.
_PREFERENCE_TAIL_PATTERNS = (
    re.compile(
        r"\s+but\s+(?:i\s+)?(?:want|need|would like|am looking|prefer|don't want|do not want)\b",
        re.I,
    ),
    re.compile(r"\s+although\s+", re.I),
    re.compile(r"\s+though\s+", re.I),
    re.compile(r"\s+while\s+(?:i\s+)?(?:want|prefer|need)\b", re.I),
    re.compile(
        r"\s+and\s+(?:i\s+)?(?:want|need|would like)\s+(?:a\s+)?book\b",
        re.I,
    ),
)

_FINISHED_TITLE_STOP = (
    r"(?:\s+and\s+(?:want|would|need|am|right)"
    r"|\s+but\s+(?:i\s+)?(?:want|need|would like|prefer|am looking)\b"
    r"|[.,]|$)"
)

FINISHED_TITLE_PATTERNS = (
    rf"(?:recently|just)\s+read(?:ing)?\s+(.+?){_FINISHED_TITLE_STOP}",
    rf"(?:i\s+)?(?:just\s+)?finished\s+reading\s+(.+?){_FINISHED_TITLE_STOP}",
    rf"(?:i\s+)?finished\s+reading\s+(.+?){_FINISHED_TITLE_STOP}",
    rf"(?:i\s+)?finished\s+(.+?){_FINISHED_TITLE_STOP}",
    rf"i(?:'ve|\s+have)?\s+(?:also\s+)?read\s+(.+?){_FINISHED_TITLE_STOP}",
    r"(?:i\s+)?(?:have\s+)?also\s+read\s+(.+?)(?:[.,]|$)",
)


def truncate_read_clause_preference_tail(clause: str) -> str:
    """
    Drop constraint prose after the finished book (e.g. 'Circe but I want less myth…').
    """
    if not clause.strip():
        return ""
    cut = len(clause)
    for pat in _PREFERENCE_TAIL_PATTERNS:
        m = pat.search(clause)
        if m and m.start() > 0:
            cut = min(cut, m.start())
    return clause[:cut].strip().rstrip(".,;—–-?! ")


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

    matches = await store.search_books_by_title_author(title, author, limit=8)
    if not matches:
        await store.add_custom_read(phone, title, author)
        return (
            f"I've noted that you finished *{title}* — it's not in my catalog yet, "
            "but I'll remember it for your read list and future recommendations."
        )

    book = pick_best_match(title, matches, author)
    if book is None:
        await store.add_custom_read(phone, title, author)
        return (
            f"I've noted that you finished *{title}*"
            + (f" by {author}" if author else "")
            + " — I couldn't find a confident catalog match, so I've saved it on your read list."
        )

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
