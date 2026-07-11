"""Book whisper tokens and persistence helpers (M1.696 Phase 1)."""

from __future__ import annotations

import os
import secrets
from datetime import datetime, timedelta
from typing import Any, Literal

from app.store import Store

WhisperSource = Literal[
    "read_list",
    "want_list",
    "last_rec",
    "catalog",
    "conversation_focus",
]

WHISPER_SOURCES: frozenset[str] = frozenset(
    {"read_list", "want_list", "last_rec", "catalog", "conversation_focus"}
)

DEFAULT_WHISPER_TTL_DAYS = 30


def whisper_ttl_days() -> int:
    raw = os.getenv("WHISPER_TTL_DAYS", "").strip()
    if not raw:
        return DEFAULT_WHISPER_TTL_DAYS
    try:
        days = int(raw)
    except ValueError:
        return DEFAULT_WHISPER_TTL_DAYS
    return max(1, days)


def generate_whisper_token() -> str:
    """URL-safe token for deep links (`/start whisper_{token}`)."""
    return secrets.token_urlsafe(16)


def compute_whisper_expires_at(
    *,
    created_at: datetime | None = None,
    ttl_days: int | None = None,
) -> str:
    start = created_at or datetime.utcnow()
    days = ttl_days if ttl_days is not None else whisper_ttl_days()
    return (start + timedelta(days=days)).isoformat()


def parse_whisper_timestamp(value: str) -> datetime:
    """Parse ISO timestamps stored on whisper rows."""
    cleaned = value.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1]
    return datetime.fromisoformat(cleaned)


def is_whisper_expired(whisper: dict[str, Any], *, now: datetime | None = None) -> bool:
    expires_at = whisper.get("expires_at")
    if not expires_at:
        return True
    current = now or datetime.utcnow()
    return current >= parse_whisper_timestamp(str(expires_at))


def is_whisper_redeemed(whisper: dict[str, Any]) -> bool:
    return bool(whisper.get("redeemed_at"))


def is_whisper_redeemable(whisper: dict[str, Any], *, now: datetime | None = None) -> bool:
    return not is_whisper_redeemed(whisper) and not is_whisper_expired(whisper, now=now)


def whisper_display_title(whisper: dict[str, Any]) -> str:
    if whisper.get("custom_title"):
        return str(whisper["custom_title"]).strip()
    book_id = whisper.get("book_id")
    if book_id is not None:
        return f"book #{book_id}"
    return "Unknown book"


async def create_book_whisper(
    store: Store,
    *,
    sender_user_id: str,
    sender_display_name: str,
    sender_note: str,
    source: WhisperSource,
    book_id: int | None = None,
    custom_title: str | None = None,
    custom_author: str | None = None,
    recipient_tg_user_id: str | None = None,
    whisper_token: str | None = None,
    created_at: str | None = None,
    expires_at: str | None = None,
) -> dict[str, Any]:
    if source not in WHISPER_SOURCES:
        raise ValueError(f"invalid whisper source: {source}")
    note = sender_note.strip()
    if len(note.split()) < 3:
        raise ValueError("sender note must be at least 3 words")
    if book_id is None and not (custom_title and custom_title.strip()):
        raise ValueError("whisper requires book_id or custom_title")

    token = whisper_token or generate_whisper_token()
    created_ts = created_at or datetime.utcnow().isoformat()
    expiry = expires_at or compute_whisper_expires_at(
        created_at=parse_whisper_timestamp(created_ts),
    )

    return await store.create_book_whisper(
        sender_user_id=sender_user_id,
        sender_display_name=sender_display_name.strip() or "A friend",
        sender_note=note,
        source=source,
        whisper_token=token,
        expires_at=expiry,
        book_id=book_id,
        custom_title=custom_title.strip() if custom_title else None,
        custom_author=custom_author.strip() if custom_author else None,
        created_at=created_ts,
        recipient_tg_user_id=recipient_tg_user_id,
    )


async def get_book_whisper_by_token(store: Store, token: str) -> dict[str, Any] | None:
    return await store.get_book_whisper_by_token(token)


async def mark_whisper_redeemed(
    store: Store,
    token: str,
    *,
    redeemed_by_user_id: str,
    redeemed_at: str | None = None,
) -> dict[str, Any] | None:
    return await store.mark_whisper_redeemed(
        token,
        redeemed_by_user_id=redeemed_by_user_id,
        redeemed_at=redeemed_at,
    )


async def set_whisper_recipient(
    store: Store,
    token: str,
    recipient_tg_user_id: str,
) -> dict[str, Any] | None:
    return await store.update_book_whisper_recipient(token, recipient_tg_user_id)
