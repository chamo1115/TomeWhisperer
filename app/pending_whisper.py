"""Multi-turn pending state for whisper note collection (M1.696)."""

from __future__ import annotations

import re
from typing import Any

from app.store import Store

PENDING_WHISPER_KEY = "pending_whisper"

# Explicit new commands while a note is expected — not substring matches inside a note.
_WHISPER_INTERRUPT_RES = (
    re.compile(r"^\s*(?:help|recommend|list\s+my)\b", re.I),
    re.compile(r"^\s*(?:what\s+should\s+i\s+read|what\s+should\b.+\b(?:read|book)\b|books?\s+i'?ve\s+read|want\s+list)\b", re.I),
    re.compile(r"^\s*(?:whisper|send)\s+.+\s+to\s+(?:a\s+)?friend\b", re.I),
    re.compile(r"^\s*(?:whisper|send)\s+.+\s+from\s+", re.I),
    re.compile(r"^\s*(?:help\s+me\s+find|where\s+can\s+i\s+(?:get|find))\b", re.I),
    re.compile(r"^\s*(?:i\s+finished|i\s+(?:just\s+)?read|add\s+(?:first|second|#?\d))\b", re.I),
)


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


def looks_like_whisper_pending_interrupt(user_msg: str) -> bool:
    """True when the user is starting a new command instead of answering the note prompt."""
    text = (user_msg or "").strip()
    if not text:
        return True

    from app.whisper_share import looks_like_whisper_request

    if looks_like_whisper_request(text):
        return True

    from app.list_utils import looks_like_list_request
    from app.find_book_utils import looks_like_find_book_request
    from app.intent_utils import looks_like_add_read_request, looks_like_rec_request

    # Do not use backlog/vague rec heuristics here — notes often contain "recommend".
    if looks_like_rec_request(text) and text.lower().startswith(
        ("recommend", "suggest", "what should i read", "help me find")
    ):
        return True

    if (
        looks_like_list_request(text)
        or looks_like_find_book_request(text)
        or looks_like_add_read_request(text)
    ):
        return True

    return any(p.search(text) for p in _WHISPER_INTERRUPT_RES)


def looks_like_whisper_new_topic(user_msg: str) -> bool:
    return looks_like_whisper_pending_interrupt(user_msg)


def resolve_pending_whisper_note(
    user_msg: str,
    pending: dict[str, Any],
) -> str | None:
    """
    User is answering “What would you like to tell them?” after book was locked.
    Returns the note text, or None only for explicit command interrupts.
    """
    _ = pending
    text = user_msg.strip()
    if not text:
        return None
    if looks_like_whisper_pending_interrupt(text):
        return None
    return text
