"""Recipient whisper inbox — pin + short ping + durable unread list (M1.696)."""

from __future__ import annotations

import logging
import re
from typing import Any

from app.store import Store
from app.telegram_keyboards import inline_button, inline_keyboard
from app.whisper_delivery import chat_id_from_tg_user_id, resolve_whisper_title_author
from app.whisper_redeem import decline_whisper, whisper_tbr_callback_data

logger = logging.getLogger(__name__)

WHISPER_INBOX_PIN_KEY = "whisper_inbox_pin"
WHISPER_INBOX_OPEN_CALLBACK = "wi:open"
WHISPER_INBOX_SKIP_PREFIX = "wi:skip:"
_WHISPERS_CMD_RE = re.compile(r"^/whispers(?:@\w+)?(?:\s.*)?$", re.I)


def whisper_inbox_open_callback_data() -> str:
    return WHISPER_INBOX_OPEN_CALLBACK


def whisper_inbox_skip_callback_data(token: str) -> str:
    return f"{WHISPER_INBOX_SKIP_PREFIX}{token.strip()}"


def parse_whisper_inbox_open_callback(data: str) -> bool:
    return (data or "").strip() == WHISPER_INBOX_OPEN_CALLBACK


def parse_whisper_inbox_skip_callback(data: str) -> str | None:
    raw = (data or "").strip()
    if not raw.startswith(WHISPER_INBOX_SKIP_PREFIX):
        return None
    token = raw[len(WHISPER_INBOX_SKIP_PREFIX) :].strip()
    return token or None


def whisper_inbox_open_keyboard() -> dict[str, Any]:
    return inline_keyboard(
        [[inline_button("Open", callback_data=whisper_inbox_open_callback_data())]]
    )


def whisper_inbox_item_keyboard(token: str) -> dict[str, Any]:
    """Two CTAs: Add (smart shelf/memory) + Skip."""
    return inline_keyboard(
        [
            [
                inline_button(
                    "Add",
                    callback_data=whisper_tbr_callback_data(token),
                ),
                inline_button(
                    "Skip",
                    callback_data=whisper_inbox_skip_callback_data(token),
                ),
            ]
        ]
    )


def is_whispers_command(text: str) -> bool:
    return bool(_WHISPERS_CMD_RE.match((text or "").strip()))


async def ensure_whisper_inbox_visible(
    store: Store,
    phone: str,
    *,
    send_fn: Any | None = None,
) -> None:
    """Self-heal: if unread whispers exist, recreate/re-pin the launcher.

    Safe to call on every inbound Telegram update — restores the sticky
    \"N whispers waiting\" pin after the user unpins or deletes it.
    """
    pending = await store.list_pending_whispers_for_recipient(phone)
    if not pending:
        return
    await refresh_whisper_inbox_pin(store, phone, send_fn=send_fn)


def pin_waiting_message(count: int) -> str:
    if count <= 0:
        return "**Inbox clear** — no whispers waiting."
    if count == 1:
        return "**1 whisper waiting**"
    return f"**{count} whispers waiting**"


def delivery_ping_message(sender_name: str) -> str:
    name = (sender_name or "A friend").strip() or "A friend"
    return f"*{name}* whispered a new title! Tap to open."


def inbox_empty_message() -> str:
    return "No whispers waiting — you're all caught up."


def inbox_header_message(count: int) -> str:
    if count == 1:
        return "You have **1 whisper** waiting:"
    return f"You have **{count} whispers** waiting:"


async def render_inbox_item_text(
    store: Store,
    whisper: dict[str, Any],
) -> str:
    title, author = await resolve_whisper_title_author(store, whisper)
    sender = str(whisper.get("sender_display_name") or "A friend").strip() or "A friend"
    note = str(whisper.get("sender_note") or "").strip()
    author_line = f" by {author}" if author else ""
    lines = [
        f"*{sender}* whispered:",
        "",
        f"*{title}*{author_line}",
    ]
    if note:
        lines.extend(["", f"Note: _{note}_"])
    return "\n".join(lines)


async def get_inbox_pin(store: Store, phone: str) -> dict[str, int] | None:
    user = await store.get_or_create_user(phone)
    raw = (user.get("profile_json") or {}).get(WHISPER_INBOX_PIN_KEY)
    if not isinstance(raw, dict):
        return None
    chat_id = raw.get("chat_id")
    message_id = raw.get("message_id")
    if chat_id is None or message_id is None:
        return None
    try:
        return {"chat_id": int(chat_id), "message_id": int(message_id)}
    except (TypeError, ValueError):
        return None


async def set_inbox_pin(
    store: Store,
    phone: str,
    *,
    chat_id: int,
    message_id: int,
) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    profile[WHISPER_INBOX_PIN_KEY] = {
        "chat_id": int(chat_id),
        "message_id": int(message_id),
    }
    await store.update_profile(phone, profile)


async def clear_inbox_pin(store: Store, phone: str) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    if WHISPER_INBOX_PIN_KEY not in profile:
        return
    profile.pop(WHISPER_INBOX_PIN_KEY, None)
    await store.update_profile(phone, profile)


async def _inbox_pin_is_active(chat_id: int, message_id: int) -> bool | None:
    """Return True if chat's pinned message is ours; None if chat lookup failed."""
    from app.telegram_client import get_chat

    try:
        chat = await get_chat(chat_id)
    except Exception:
        logger.debug("getChat for inbox pin failed chat_id=%s", chat_id, exc_info=True)
        return None
    pinned = chat.get("pinned_message")
    if not isinstance(pinned, dict):
        return False
    try:
        return int(pinned.get("message_id") or 0) == int(message_id)
    except (TypeError, ValueError):
        return False


async def refresh_whisper_inbox_pin(
    store: Store,
    recipient_tg_user_id: str,
    *,
    send_fn: Any | None = None,
) -> None:
    """Create/update/remove the pinned \"N whispers waiting\" launcher.

    Sticky behavior: while unread whispers exist, keep one pinned launcher.
    If the user unpins or deletes it, recreate / re-pin on the next refresh.
    """
    from app.telegram_client import (
        delete_message,
        edit_message_text,
        pin_chat_message,
        send_message,
        unpin_chat_message,
    )
    from app.telegram_format import markdown_to_telegram_html, telegram_parse_mode_for_agent_reply

    phone = recipient_tg_user_id.strip()
    if not phone.startswith("tg:"):
        return
    try:
        chat_id = chat_id_from_tg_user_id(phone)
    except ValueError:
        return

    pending = await store.list_pending_whispers_for_recipient(phone)
    count = len(pending)
    pin = await get_inbox_pin(store, phone)
    send = send_fn or send_message

    if count <= 0:
        if pin:
            try:
                await unpin_chat_message(pin["chat_id"], pin["message_id"])
            except Exception:
                logger.debug("unpin inbox failed phone=%s", phone, exc_info=True)
            try:
                await delete_message(pin["chat_id"], pin["message_id"])
            except Exception:
                logger.debug("delete inbox pin failed phone=%s", phone, exc_info=True)
            await clear_inbox_pin(store, phone)
        return

    text = pin_waiting_message(count)
    parse_mode = telegram_parse_mode_for_agent_reply(text)
    payload = markdown_to_telegram_html(text) if parse_mode == "HTML" else text
    markup = whisper_inbox_open_keyboard()

    if pin:
        message_alive = False
        try:
            await edit_message_text(
                pin["chat_id"],
                pin["message_id"],
                payload,
                parse_mode=parse_mode,
                reply_markup=markup,
            )
            message_alive = True
        except Exception:
            logger.debug(
                "edit inbox pin failed; recreating phone=%s", phone, exc_info=True
            )
            await clear_inbox_pin(store, phone)
            pin = None

        if message_alive and pin is not None:
            pinned_ok = False
            try:
                pinned_ok = bool(
                    await pin_chat_message(
                        pin["chat_id"],
                        pin["message_id"],
                        disable_notification=True,
                    )
                )
            except Exception:
                logger.debug("re-pin inbox failed phone=%s", phone, exc_info=True)

            if pinned_ok:
                return

            active = await _inbox_pin_is_active(pin["chat_id"], pin["message_id"])
            if active is True or active is None:
                # Already pinned, or could not verify — avoid duplicate launchers.
                return
            # Still unpinned after re-pin attempt — fall through and recreate.
            logger.info(
                "inbox pin not sticky after re-pin; recreating phone=%s", phone
            )
            try:
                await delete_message(pin["chat_id"], pin["message_id"])
            except Exception:
                logger.debug(
                    "delete stale inbox pin failed phone=%s", phone, exc_info=True
                )
            await clear_inbox_pin(store, phone)

    sent = await send(
        chat_id,
        payload,
        parse_mode=parse_mode,
        reply_markup=markup,
    )
    message_id = sent.get("message_id") if isinstance(sent, dict) else None
    if message_id is None:
        return
    await set_inbox_pin(store, phone, chat_id=chat_id, message_id=int(message_id))
    try:
        await pin_chat_message(chat_id, int(message_id), disable_notification=True)
    except Exception:
        logger.warning("pin inbox message failed chat_id=%s", chat_id, exc_info=True)


async def notify_recipient_whisper_inbox(
    store: Store,
    whisper: dict[str, Any],
    *,
    send_fn: Any | None = None,
) -> None:
    """Short chat ping + refresh pinned inbox launcher (warm delivery)."""
    from app.telegram_format import send_markdown_reply
    from app.whisper_delivery import resolve_whisper_sender_display_name

    recipient_id = str(whisper.get("recipient_tg_user_id") or "").strip()
    if not recipient_id.startswith("tg:"):
        return
    chat_id = chat_id_from_tg_user_id(recipient_id)
    sender_name = await resolve_whisper_sender_display_name(store, whisper)
    await send_markdown_reply(
        chat_id,
        delivery_ping_message(sender_name),
        reply_markup=whisper_inbox_open_keyboard(),
        send_fn=send_fn,
    )
    await refresh_whisper_inbox_pin(store, recipient_id, send_fn=send_fn)


async def open_whisper_inbox(
    store: Store,
    phone: str,
    chat_id: int,
    *,
    send_fn: Any | None = None,
) -> None:
    """Send durable unread whisper cards (note + Add / Skip)."""
    from app.telegram_format import send_markdown_reply

    await ensure_whisper_inbox_visible(store, phone, send_fn=send_fn)
    pending = await store.list_pending_whispers_for_recipient(phone)
    if not pending:
        await send_markdown_reply(
            chat_id,
            inbox_empty_message(),
            send_fn=send_fn,
        )
        await refresh_whisper_inbox_pin(store, phone, send_fn=send_fn)
        return

    await send_markdown_reply(
        chat_id,
        inbox_header_message(len(pending)),
        send_fn=send_fn,
    )
    for whisper in pending:
        token = str(whisper.get("whisper_token") or "").strip()
        if not token:
            continue
        body = await render_inbox_item_text(store, whisper)
        await send_markdown_reply(
            chat_id,
            body,
            reply_markup=whisper_inbox_item_keyboard(token),
            send_fn=send_fn,
        )


async def skip_inbox_whisper(
    store: Store,
    token: str,
    *,
    recipient_phone: str,
) -> Any:
    """Dismiss without adding — same as perspective No."""
    return await decline_whisper(store, token, recipient_phone=recipient_phone)
