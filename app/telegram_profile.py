"""Sync Telegram user metadata into profile_json for display names (whispers, etc.)."""

from __future__ import annotations

from typing import Any

from app.store import Store


async def sync_telegram_user_profile(
    store: Store,
    phone: str,
    from_user: dict[str, Any] | None,
) -> None:
    """Persist first/last name and @username from a Telegram User object."""
    if not from_user or not phone.startswith("tg:"):
        return

    first = str(from_user.get("first_name") or "").strip()
    last = str(from_user.get("last_name") or "").strip()
    username = str(from_user.get("username") or "").strip().lstrip("@")
    if not first and not username:
        return

    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    changed = False

    if first and profile.get("telegram_first_name") != first:
        profile["telegram_first_name"] = first
        changed = True
    if last and profile.get("telegram_last_name") != last:
        profile["telegram_last_name"] = last
        changed = True
    display = f"{first} {last}".strip() if first else ""
    if display and profile.get("display_name") != display:
        profile["display_name"] = display
        changed = True
    if username and profile.get("telegram_username") != username:
        profile["telegram_username"] = username
        changed = True

    if changed:
        await store.update_profile(phone, profile)
