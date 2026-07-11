"""Track whisper sender inline buttons to remove on the user's next message (M1.696 3b)."""

from __future__ import annotations

from typing import Any

from app.store import Store

PENDING_WHISPER_UI_CLEANUP_KEY = "pending_whisper_ui_cleanup"


async def get_pending_whisper_ui_cleanup(store: Store, phone: str) -> dict[str, Any] | None:
    user = await store.get_or_create_user(phone)
    pending = user.get("profile_json", {}).get(PENDING_WHISPER_UI_CLEANUP_KEY)
    if not isinstance(pending, dict):
        return None
    if pending.get("message_id") is None:
        return None
    return pending


async def set_pending_whisper_ui_cleanup(
    store: Store,
    phone: str,
    *,
    chat_id: int,
    message_id: int,
) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    profile[PENDING_WHISPER_UI_CLEANUP_KEY] = {
        "chat_id": int(chat_id),
        "message_id": int(message_id),
    }
    await store.update_profile(phone, profile)


async def clear_pending_whisper_ui_cleanup(store: Store, phone: str) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    if PENDING_WHISPER_UI_CLEANUP_KEY in profile:
        del profile[PENDING_WHISPER_UI_CLEANUP_KEY]
        await store.update_profile(phone, profile)
