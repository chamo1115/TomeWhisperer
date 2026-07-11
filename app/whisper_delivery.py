"""Whisper hybrid delivery — warm in-bot + cold share sheet (M1.696 Phase 3b)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any, Awaitable, Callable
from urllib.parse import quote

from app.book_whispers import whisper_display_title
from app.store import Store
from app.telegram_client import send_message
from app.telegram_keyboards import inline_keyboard

logger = logging.getLogger(__name__)

DEFAULT_BOT_USERNAME = "TomeWhispererBot"


class WhisperDeliveryPath(str, Enum):
    WARM = "warm"
    COLD = "cold"


class ColdDeliveryKind(str, Enum):
    """How the sender delivers to a friend not yet on the bot."""

    DM_LINK = "dm_link"  # t.me/username?text=… (Improvement A)
    SHARE_SHEET = "share_sheet"  # t.me/share/url fallback when no username


@dataclass(frozen=True)
class WhisperDeliveryResult:
    path: WhisperDeliveryPath
    sender_message: str
    cold_share_url: str | None = None
    cold_dm_url: str | None = None
    cold_delivery_kind: ColdDeliveryKind | None = None


def whisper_bot_username() -> str:
    import os

    raw = os.getenv("TELEGRAM_BOT_USERNAME", DEFAULT_BOT_USERNAME).strip().lstrip("@")
    return raw or DEFAULT_BOT_USERNAME


def whisper_deep_link(token: str) -> str:
    return f"https://t.me/{whisper_bot_username()}?start=whisper_{token.strip()}"


def whisper_share_preview_text(
    whisper: dict[str, Any],
    *,
    title: str,
    author: str | None,
    sender_name: str | None = None,
) -> str:
    sender = (sender_name or str(whisper.get("sender_display_name") or "")).strip() or "A friend"
    note = str(whisper.get("sender_note") or "").strip()
    author_bit = f" by {author}" if author else ""
    preview = f"{sender} thinks you'll love {title}{author_bit}."
    if note:
        preview = f"{preview} Note: {note}"
    return preview


async def resolve_whisper_sender_display_name(store: Store, whisper: dict[str, Any]) -> str:
    """Sender name for share preview — profile lookup when row still says 'A friend'."""
    from app.whisper_share import whisper_sender_display_name

    raw = str(whisper.get("sender_display_name") or "").strip()
    if raw and raw != "A friend":
        return raw
    sender_id = str(whisper.get("sender_user_id") or "").strip()
    if sender_id:
        user = await store.get_or_create_user(sender_id)
        resolved = whisper_sender_display_name(user, sender_id)
        if resolved and resolved != "A friend":
            return resolved
    return raw or "A friend"


def build_whisper_share_url(
    whisper: dict[str, Any],
    *,
    title: str,
    author: str | None,
    sender_name: str | None = None,
) -> str:
    token = str(whisper.get("whisper_token") or "").strip()
    deep_link = whisper_deep_link(token)
    preview = whisper_share_preview_text(
        whisper, title=title, author=author, sender_name=sender_name
    )
    return (
        "https://t.me/share/url?"
        f"url={quote(deep_link, safe='')}&text={quote(preview, safe='')}"
    )


def build_whisper_cold_dm_url(
    username: str,
    whisper: dict[str, Any],
    *,
    title: str,
    author: str | None,
    sender_name: str | None = None,
) -> str:
    """
    Open the chosen friend's DM with whisper preview + deep link pre-filled (Improvement A).

    Requires a public @username — falls back to share sheet when unavailable.
    """
    handle = username.strip().lstrip("@")
    if not handle:
        raise ValueError("username required for cold DM link")
    token = str(whisper.get("whisper_token") or "").strip()
    deep_link = whisper_deep_link(token)
    preview = whisper_share_preview_text(
        whisper, title=title, author=author, sender_name=sender_name
    )
    body = f"{preview} {deep_link}"
    return f"https://t.me/{handle}?text={quote(body, safe='')}"


def username_from_user_payload(user: dict[str, Any]) -> str | None:
    raw = str(user.get("username") or "").strip().lstrip("@")
    return raw or None


async def resolve_friend_username(
    picked: dict[str, Any],
    *,
    tg_user_id: int | None = None,
) -> str | None:
    """Public @username for cold DM deep link — RequestUsers payload or getChat."""
    name = username_from_user_payload(picked)
    if name:
        return name
    if tg_user_id is None:
        return None
    try:
        from app.telegram_client import get_chat

        chat = await get_chat(tg_user_id)
        return username_from_user_payload(chat)
    except Exception as exc:
        logger.debug("getChat username lookup failed for tg:%s: %s", tg_user_id, exc)
        return None


async def resolve_whisper_title_author(
    store: Store,
    whisper: dict[str, Any],
) -> tuple[str, str | None]:
    title = str(whisper.get("custom_title") or "").strip()
    author = str(whisper.get("custom_author") or "").strip() or None
    if author == "Unknown":
        author = None

    book_id = whisper.get("book_id")
    if not title and book_id is not None:
        book = await store.get_book_by_id(int(book_id))
        if book:
            title = str(book.get("title") or "").strip()
            author = str(book.get("author") or "").strip() or None
            if author == "Unknown":
                author = None

    if not title:
        title = whisper_display_title(whisper)
    return title, author


def render_whisper_card_text(
    whisper: dict[str, Any],
    *,
    title: str,
    author: str | None,
) -> str:
    sender = str(whisper.get("sender_display_name") or "A friend").strip()
    note = str(whisper.get("sender_note") or "").strip()
    author_line = f" by {author}" if author else ""
    lines = [
        f"*{sender}* whispered a book to you:",
        "",
        f"*{title}*{author_line}",
    ]
    if note:
        lines.extend(["", f"Note: _{note}_"])
    lines.extend(
        [
            "",
            "Tap below to open TomeWhisperer and add it to your want list.",
        ]
    )
    return "\n".join(lines)


def whisper_card_inline_keyboard(token: str) -> dict[str, Any]:
    return inline_keyboard(
        [[{"text": "Open whisper", "url": whisper_deep_link(token)}]]
    )


def _user_payload_fields(picked: dict[str, Any]) -> dict[str, Any]:
    """Normalize SharedUser / User objects from users_shared."""
    if not picked:
        return {}
    nested = picked.get("user")
    if isinstance(nested, dict):
        merged = {**nested, **picked}
    else:
        merged = dict(picked)
    if merged.get("user_id") is None and merged.get("id") is not None:
        merged["user_id"] = merged["id"]
    return merged


def merge_users_shared_payload(
    shared: dict[str, Any],
    user_shared: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Merge Telegram users_shared + user_shared into one payload.

    iOS often sends id-only entries in users_shared.users while first_name lives
    on the sibling user_shared object (when max_quantity=1).
    """
    result = dict(shared)
    users: list[Any] = list(result.get("users") or [])
    if not users and result.get("user_ids"):
        users = [{"user_id": uid} for uid in result.get("user_ids") or []]

    if isinstance(user_shared, dict):
        shared_uid = user_shared.get("user_id") or user_shared.get("id")
        merged_users: list[Any] = []
        matched = False
        for entry in users:
            if not isinstance(entry, dict):
                merged_users.append(entry)
                continue
            entry_uid = entry.get("user_id") or entry.get("id")
            if shared_uid is not None and entry_uid == shared_uid:
                merged_users.append({**user_shared, **entry})
                matched = True
            else:
                merged_users.append(entry)
        if not matched:
            merged_users.insert(0, user_shared)
        users = merged_users

    result["users"] = users
    return result


def pick_shared_user(
    shared: dict[str, Any],
    user_shared: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """First chosen user from a merged users_shared / user_shared payload."""
    merged = merge_users_shared_payload(shared, user_shared)
    users = merged.get("users") or []
    if users and isinstance(users[0], dict):
        return dict(users[0])
    return {}


def shared_user_id(picked: dict[str, Any]) -> int | None:
    fields = _user_payload_fields(picked)
    uid = fields.get("user_id")
    if uid is None:
        return None
    try:
        return int(uid)
    except (TypeError, ValueError):
        return None


def friend_display_name_from_shared_user(picked: dict[str, Any]) -> str:
    fields = _user_payload_fields(picked)
    first = str(fields.get("first_name") or "").strip()
    last = str(fields.get("last_name") or "").strip()
    if first and last:
        return f"{first} {last}"
    if first:
        return first
    if last:
        return last
    username = str(fields.get("username") or "").strip().lstrip("@")
    if username:
        return username
    return "your friend"


async def resolve_friend_display_name(
    picked: dict[str, Any],
    *,
    tg_user_id: int | None = None,
) -> str:
    """Best-effort display name from users_shared payload (+ getChat when allowed)."""
    if picked:
        name = friend_display_name_from_shared_user(picked)
        if name != "your friend":
            return name

    uid = tg_user_id if tg_user_id is not None else shared_user_id(picked)
    if uid is not None:
        try:
            from app.telegram_client import get_chat

            chat = await get_chat(uid)
            name = friend_display_name_from_shared_user(chat)
            if name != "your friend":
                return name
        except Exception as exc:
            logger.debug(
                "getChat name lookup failed for whisper recipient tg:%s: %s",
                uid,
                exc,
            )

    if picked:
        logger.warning(
            "whisper friend name unresolved tg:%s payload_keys=%s",
            uid,
            sorted(_user_payload_fields(picked).keys()),
        )

    return "your friend"


def whisper_share_inline_keyboard(share_url: str) -> dict[str, Any]:
    return inline_keyboard([[{"text": "Share whisper", "url": share_url}]])


def whisper_cold_inline_keyboard(
    *,
    dm_url: str | None,
    share_url: str,
    friend_label: str,
) -> dict[str, Any]:
    """Cold path: DM deep link when username known, else native share sheet."""
    label = (friend_label or "your friend").strip()
    if len(label) > 28:
        label = label[:25].rstrip() + "…"
    if dm_url:
        return inline_keyboard([[{"text": f"Send to {label}", "url": dm_url}]])
    return inline_keyboard([[{"text": "Share whisper", "url": share_url}]])


async def recipient_uses_bot(store: Store, recipient_tg_user_id: str) -> bool:
    phone = recipient_tg_user_id.strip()
    if not phone.startswith("tg:"):
        return False
    return await store.user_exists(phone)


def chat_id_from_tg_user_id(recipient_tg_user_id: str) -> int:
    phone = recipient_tg_user_id.strip()
    if not phone.startswith("tg:"):
        raise ValueError(f"not a telegram user id: {recipient_tg_user_id}")
    return int(phone.split(":", 1)[1])


async def deliver_whisper(
    store: Store,
    whisper: dict[str, Any],
    *,
    recipient_first_name: str | None = None,
    picked_user: dict[str, Any] | None = None,
    send_fn: Callable[..., Awaitable[Any]] | None = None,
) -> WhisperDeliveryResult:
    """
    Deliver whisper after recipient is known (or cold fallback).

    Warm: send card to recipient bot chat.
    Cold: DM deep link when @username known (Improvement A), else share sheet.
    """
    send = send_fn or send_message
    title, author = await resolve_whisper_title_author(store, whisper)
    token = str(whisper.get("whisper_token") or "").strip()
    recipient_id = str(whisper.get("recipient_tg_user_id") or "").strip()
    friend_label = (recipient_first_name or "").strip() or "your friend"
    sender_name = await resolve_whisper_sender_display_name(store, whisper)
    share_url = build_whisper_share_url(
        whisper, title=title, author=author, sender_name=sender_name
    )

    warm = recipient_id and await recipient_uses_bot(store, recipient_id)
    if warm:
        recipient_chat_id = chat_id_from_tg_user_id(recipient_id)
        card = render_whisper_card_text(whisper, title=title, author=author)
        await send(
            recipient_chat_id,
            card,
            reply_markup=whisper_card_inline_keyboard(token),
        )
        logger.info(
            "whisper warm delivery token=%s recipient=%s",
            token,
            recipient_id,
        )
        return WhisperDeliveryResult(
            path=WhisperDeliveryPath.WARM,
            sender_message=(
                f"Sent your whisper to *{friend_label}* in TomeWhisperer — "
                "they'll see it in their bot chat."
            ),
        )

    if recipient_id:
        tg_uid: int | None = None
        try:
            tg_uid = chat_id_from_tg_user_id(recipient_id)
        except ValueError:
            tg_uid = None
        username = None
        if picked_user is not None:
            username = await resolve_friend_username(picked_user, tg_user_id=tg_uid)

        dm_url = None
        cold_kind = ColdDeliveryKind.SHARE_SHEET
        if username:
            dm_url = build_whisper_cold_dm_url(
                username, whisper, title=title, author=author, sender_name=sender_name
            )
            cold_kind = ColdDeliveryKind.DM_LINK

        logger.info(
            "whisper cold delivery token=%s recipient=%s kind=%s",
            token,
            recipient_id,
            cold_kind.value,
        )
        if cold_kind == ColdDeliveryKind.DM_LINK:
            sender_message = (
                f"*{friend_label}* isn't on TomeWhisperer yet. "
                f"Tap **Send to {friend_label}** below — their chat opens with your whisper ready. "
                "Tap Send in that chat."
            )
        else:
            sender_message = (
                f"*{friend_label}* isn't on TomeWhisperer yet. "
                "Tap **Share whisper** below to send via Telegram."
            )
        return WhisperDeliveryResult(
            path=WhisperDeliveryPath.COLD,
            sender_message=sender_message,
            cold_share_url=share_url,
            cold_dm_url=dm_url,
            cold_delivery_kind=cold_kind,
        )

    raise ValueError("whisper delivery requires recipient_tg_user_id")
