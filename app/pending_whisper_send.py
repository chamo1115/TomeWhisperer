"""Track whisper token awaiting Telegram friend pick (M1.696 Phase 3a)."""

from __future__ import annotations

from app.store import Store

PENDING_WHISPER_SEND_KEY = "pending_whisper_send"


async def get_pending_whisper_send(store: Store, phone: str) -> str | None:
    user = await store.get_or_create_user(phone)
    pending = user.get("profile_json", {}).get(PENDING_WHISPER_SEND_KEY)
    if isinstance(pending, str) and pending.strip():
        return pending.strip()
    if isinstance(pending, dict):
        token = pending.get("whisper_token")
        if isinstance(token, str) and token.strip():
            return token.strip()
    return None


async def set_pending_whisper_send(store: Store, phone: str, whisper_token: str) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    profile[PENDING_WHISPER_SEND_KEY] = whisper_token.strip()
    await store.update_profile(phone, profile)


async def clear_pending_whisper_send(store: Store, phone: str) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    if PENDING_WHISPER_SEND_KEY in profile:
        del profile[PENDING_WHISPER_SEND_KEY]
        await store.update_profile(phone, profile)
