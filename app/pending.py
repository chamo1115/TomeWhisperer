"""Multi-turn pending state (e.g. author disambiguation while logging a read)."""

from __future__ import annotations

from typing import Any

from app.store import Store

PENDING_LOG_READ_KEY = "pending_log_read"

# If the user says these, they are starting a new request — drop pending state.
NEW_TURN_SIGNALS = (
    "recommend",
    "list my",
    "want list",
    "help",
    "finished ",
    "i read",
    "i have read",
    "also read",
    "add first",
    "add second",
)


async def get_pending_log_read(store: Store, phone: str) -> dict[str, Any] | None:
    user = await store.get_or_create_user(phone)
    pending = user.get("profile_json", {}).get(PENDING_LOG_READ_KEY)
    return pending if isinstance(pending, dict) and pending.get("title") else None


async def set_pending_log_read(
    store: Store,
    phone: str,
    title: str,
    matches: list[dict[str, Any]],
) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    seen: set[tuple[str, str]] = set()
    candidates: list[dict[str, Any]] = []
    for book in matches:
        key = (book["title"], book["author"])
        if key in seen:
            continue
        seen.add(key)
        candidates.append(
            {"id": book["id"], "title": book["title"], "author": book["author"]}
        )
    profile[PENDING_LOG_READ_KEY] = {"title": title, "candidates": candidates}
    await store.update_profile(phone, profile)


async def clear_pending_log_read(store: Store, phone: str) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    if PENDING_LOG_READ_KEY in profile:
        del profile[PENDING_LOG_READ_KEY]
        await store.update_profile(phone, profile)


def _looks_like_new_topic(user_msg: str) -> bool:
    lower = user_msg.lower()
    return any(s in lower for s in NEW_TURN_SIGNALS)


def resolve_pending_author_reply(
    user_msg: str,
    pending: dict[str, Any],
) -> dict[str, Any] | None:
    """
    User is answering “Which author?” after we asked to disambiguate a title.
    Returns entities for log_read, or None if this message isn't the answer.
    """
    text = user_msg.strip()
    if not text or _looks_like_new_topic(text):
        return None

    title = pending.get("title")
    if not title:
        return None

    candidates: list[dict[str, Any]] = list(pending.get("candidates") or [])
    lower = text.lower()

    for candidate in candidates:
        author = candidate.get("author") or ""
        author_lower = author.lower()
        if author_lower and (author_lower in lower or lower in author_lower):
            out: dict[str, Any] = {"title": title, "author": author}
            if candidate.get("id") is not None:
                out["book_id"] = int(candidate["id"])
            return out

    # Short reply that is plausibly just an author name (e.g. "Yuval Noah Harari")
    if len(text) <= 80 and len(text.split()) <= 8:
        return {"title": title, "author": text}

    return None
