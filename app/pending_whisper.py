"""Multi-turn pending state for whisper note collection (M1.696)."""

from __future__ import annotations

from typing import Any

from app.pending import NEW_TURN_SIGNALS
from app.store import Store

PENDING_WHISPER_KEY = "pending_whisper"


async def get_pending_whisper(store: Store, phone: str) -> dict[str, Any] | None:
    user = await store.get_or_create_user(phone)
    pending = user.get("profile_json", {}).get(PENDING_WHISPER_KEY)
    if not isinstance(pending, dict):
        return None
    if not (pending.get("display_title") or pending.get("custom_title") or pending.get("book_id")):
        return None
    return pending


async def set_pending_whisper(store: Store, phone: str, payload: dict[str, Any]) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    profile[PENDING_WHISPER_KEY] = payload
    await store.update_profile(phone, profile)


async def clear_pending_whisper(store: Store, phone: str) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    if PENDING_WHISPER_KEY in profile:
        del profile[PENDING_WHISPER_KEY]
        await store.update_profile(phone, profile)


def _looks_like_new_topic(user_msg: str) -> bool:
    lower = user_msg.lower()
    return any(s in lower for s in NEW_TURN_SIGNALS)


def looks_like_whisper_new_topic(user_msg: str) -> bool:
    return _looks_like_new_topic(user_msg)


def resolve_pending_whisper_note(
    user_msg: str,
    pending: dict[str, Any],
) -> str | None:
    """
    User is answering “What would you like to tell them?” after book was locked.
    Returns the note text, or None if this message isn't the answer.
    """
    _ = pending
    text = user_msg.strip()
    if not text or _looks_like_new_topic(text):
        return None

    from app.whisper_share import looks_like_whisper_request

    if looks_like_whisper_request(text):
        return None

    from app.intent_utils import looks_like_rec_request
    from app.list_utils import looks_like_list_request
    from app.memory_retrieve import looks_like_backlog_rec_request

    if (
        looks_like_rec_request(text)
        or looks_like_backlog_rec_request(text)
        or looks_like_list_request(text)
    ):
        return None

    return text
