"""Pending photo-import preview in profile_json (M1.9 Slice D + M1.91b Why-save)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from app.photo_import_preview import PhotoImportPreview
from app.store import Store

PENDING_PHOTO_IMPORT_KEY = "pending_photo_import"
PENDING_PHOTO_IMPORT_TTL_MINUTES = 30


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


async def get_pending_photo_import(store: Store, phone: str) -> dict[str, Any] | None:
    user = await store.get_or_create_user(phone)
    pending = user.get("profile_json", {}).get(PENDING_PHOTO_IMPORT_KEY)
    if not isinstance(pending, dict):
        return None
    expires = _parse_iso(pending.get("expires_at"))
    if expires is not None and expires < _utcnow():
        await clear_pending_photo_import(store, phone)
        return None
    return pending


async def set_pending_photo_import(
    store: Store,
    phone: str,
    *,
    preview: PhotoImportPreview,
    target: str = "want",
    caption: str | None = None,
) -> dict[str, Any]:
    now = _utcnow()
    payload: dict[str, Any] = {
        "preview": preview.to_dict(),
        "target": target if target in {"want", "read"} else "want",
        "created_at": now.isoformat(),
        "expires_at": (now + timedelta(minutes=PENDING_PHOTO_IMPORT_TTL_MINUTES)).isoformat(),
        "awaiting_reason": False,
        "pending_action": None,
        "row_indices": None,
    }
    cap = (caption or "").strip()
    if cap:
        payload["caption"] = cap[:500]
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    profile[PENDING_PHOTO_IMPORT_KEY] = payload
    await store.update_profile(phone, profile)
    return payload


async def update_pending_photo_import(
    store: Store,
    phone: str,
    **fields: Any,
) -> dict[str, Any] | None:
    """Merge fields into the current pending photo-import payload."""
    pending = await get_pending_photo_import(store, phone)
    if not pending:
        return None
    updated = dict(pending)
    updated.update(fields)
    # Refresh TTL on interaction.
    updated["expires_at"] = (
        _utcnow() + timedelta(minutes=PENDING_PHOTO_IMPORT_TTL_MINUTES)
    ).isoformat()
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    profile[PENDING_PHOTO_IMPORT_KEY] = updated
    await store.update_profile(phone, profile)
    return updated


async def clear_pending_photo_import(store: Store, phone: str) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    if PENDING_PHOTO_IMPORT_KEY in profile:
        del profile[PENDING_PHOTO_IMPORT_KEY]
        await store.update_profile(phone, profile)


def preview_from_pending(pending: dict[str, Any]) -> PhotoImportPreview | None:
    raw = pending.get("preview")
    if not isinstance(raw, dict):
        return None
    return PhotoImportPreview.from_dict(raw)


def is_awaiting_photo_reason(pending: dict[str, Any] | None) -> bool:
    return bool(pending and pending.get("awaiting_reason"))
