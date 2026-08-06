"""Process Telegram webhook updates and run the agent."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from app.book_whispers import set_whisper_recipient
from app.graph import get_last_reply_markup, get_last_reply_parse_mode, run_agent
from app.onboarding import normalize_telegram_start
from app.pending_whisper_send import (
    clear_pending_whisper_send,
    get_pending_whisper_send,
)
from app.pending_whisper_ui import (
    clear_pending_whisper_ui_cleanup,
    get_pending_whisper_ui_cleanup,
    set_pending_whisper_ui_cleanup,
)
from app.store import Store
from app.telegram_client import (
    answer_callback_query,
    edit_message_reply_markup,
    send_chat_action,
    send_message,
    user_id_from_chat,
)
from app.telegram_format import markdown_to_telegram_html, telegram_parse_mode_for_agent_reply
from app.telegram_keyboards import (
    WHISPER_CHOOSE_FRIEND_REQUEST_ID,
    remove_keyboard,
)
from app.telegram_profile import sync_telegram_user_profile
from app.whisper_delivery import (
    WhisperDeliveryPath,
    deliver_whisper,
    pick_shared_user,
    resolve_friend_display_name,
    whisper_cold_inline_keyboard,
)
from app.whisper_share import whisper_cold_handoff_reply

logger = logging.getLogger(__name__)

# Debounce split Notes pastes so Telegram chunking yields one import confirmation.
PASTE_DEBOUNCE_SECONDS = 2.5
_paste_buffers: dict[int, list[str]] = {}
_paste_flush_tasks: dict[int, asyncio.Task] = {}


async def _send_telegram_formatted(
    chat_id: int,
    text: str,
    *,
    reply_markup: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Send with HTML parse mode when markdown **bold** / *italic* is present."""
    parse_mode = telegram_parse_mode_for_agent_reply(text)
    payload = text
    if parse_mode == "HTML":
        payload = markdown_to_telegram_html(text)
    return await send_message(chat_id, payload, parse_mode=parse_mode, reply_markup=reply_markup)


def extract_text_message(update: dict[str, Any]) -> tuple[int, str] | None:
    """Return (chat_id, text) for a normal text message, or None to ignore."""
    message = update.get("message")
    if not message:
        return None
    if message.get("users_shared"):
        return None
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    if chat_id is None:
        return None
    text = (message.get("text") or "").strip()
    if not text:
        return None
    return int(chat_id), text


def extract_users_shared(update: dict[str, Any]) -> tuple[int, dict[str, Any]] | None:
    message = update.get("message")
    if not message:
        return None
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    if chat_id is None:
        return None

    user_shared = message.get("user_shared")
    if not isinstance(user_shared, dict):
        user_shared = None

    shared = message.get("users_shared")
    if isinstance(shared, dict):
        from app.whisper_delivery import merge_users_shared_payload

        return int(chat_id), merge_users_shared_payload(shared, user_shared)

    if user_shared is not None:
        return int(chat_id), {
            "request_id": user_shared.get("request_id"),
            "users": [user_shared],
        }

    return None


async def _should_debounce_paste(phone: str, text: str, *, chat_id: int | None = None) -> bool:
    from app.onboarding import looks_like_paste_import
    from app.paste_import import looks_like_import_intro_paste, looks_like_paste_chunk_start
    from app.paste_import_session import get_pending_import_section, looks_like_paste_continuation
    from app.store import Store

    if chat_id is not None and _paste_buffers.get(chat_id):
        return True
    store = Store()
    pending = await get_pending_import_section(store, phone)
    if pending and looks_like_paste_continuation(text, pending):
        return True
    if looks_like_paste_import(text):
        return True
    if looks_like_paste_chunk_start(text):
        return True
    return looks_like_import_intro_paste(text)


async def _clear_stale_whisper_inline_keyboard(phone: str, chat_id: int) -> None:
    """Remove cold-path Send/Share button after the sender's next message (3b UX)."""
    store = Store()
    await store.init_schema()
    pending = await get_pending_whisper_ui_cleanup(store, phone)
    if not pending:
        return
    msg_id = pending.get("message_id")
    if msg_id is None:
        await clear_pending_whisper_ui_cleanup(store, phone)
        return
    try:
        await edit_message_reply_markup(int(chat_id), int(msg_id))
    except Exception:
        logger.debug(
            "whisper inline keyboard cleanup failed chat_id=%s message_id=%s",
            chat_id,
            msg_id,
            exc_info=True,
        )
    await clear_pending_whisper_ui_cleanup(store, phone)


async def _deliver_agent_reply(chat_id: int, text: str) -> None:
    user_id = user_id_from_chat(chat_id)
    await _clear_stale_whisper_inline_keyboard(user_id, chat_id)
    try:
        await send_chat_action(chat_id, "typing")
    except Exception:
        logger.warning(
            "sendChatAction failed chat_id=%s — continuing without typing indicator",
            chat_id,
            exc_info=True,
        )
    reply = await run_agent(user_id, text)
    parse_mode = get_last_reply_parse_mode()
    if parse_mode == "HTML":
        reply = markdown_to_telegram_html(reply)
    elif telegram_parse_mode_for_agent_reply(reply) == "HTML":
        reply = markdown_to_telegram_html(reply)
        parse_mode = "HTML"
    reply_markup = get_last_reply_markup()
    await send_message(chat_id, reply, parse_mode=parse_mode, reply_markup=reply_markup)


async def _handle_whisper_users_shared(
    chat_id: int,
    shared: dict[str, Any],
    *,
    user_shared: dict[str, Any] | None = None,
) -> None:
    request_id = shared.get("request_id")
    if request_id != WHISPER_CHOOSE_FRIEND_REQUEST_ID:
        await send_message(
            chat_id,
            "I couldn't match that contact pick — try whispering the book again.",
            reply_markup=remove_keyboard(),
        )
        return

    users = shared.get("users") or []
    if not users:
        await send_message(
            chat_id,
            "No friend was selected — tap **Choose friend** to try again.",
            reply_markup=remove_keyboard(),
        )
        return

    picked = pick_shared_user(shared, user_shared)
    tg_user_id = picked.get("user_id")
    if tg_user_id is None:
        tg_user_id = picked.get("id")
    if tg_user_id is None:
        await send_message(
            chat_id,
            "Something went wrong reading that contact — please try again.",
            reply_markup=remove_keyboard(),
        )
        return

    phone = user_id_from_chat(chat_id)
    store = Store()
    await store.init_schema()
    token = await get_pending_whisper_send(store, phone)
    if not token:
        await send_message(
            chat_id,
            "I don't have a whisper waiting for a friend — start with *whisper Title to a friend*.",
            reply_markup=remove_keyboard(),
        )
        return

    recipient_key = f"tg:{int(tg_user_id)}"
    row = await set_whisper_recipient(store, token, recipient_key)
    await clear_pending_whisper_send(store, phone)

    if row is None:
        await send_message(
            chat_id,
            "That whisper couldn't be updated — try creating a new one.",
            reply_markup=remove_keyboard(),
        )
        return

    first_name = await resolve_friend_display_name(picked, tg_user_id=int(tg_user_id))
    result = await deliver_whisper(
        store,
        row,
        recipient_first_name=first_name,
        picked_user=picked,
    )
    if result.path == WhisperDeliveryPath.WARM:
        await _send_telegram_formatted(
            chat_id,
            result.sender_message,
            reply_markup=remove_keyboard(),
        )
    elif result.cold_share_url:
        await _send_telegram_formatted(
            chat_id,
            result.sender_message,
            reply_markup=remove_keyboard(),
        )
        cold_kb = whisper_cold_inline_keyboard(
            dm_url=result.cold_dm_url,
            share_url=result.cold_share_url,
            friend_label=first_name,
        )
        sent = await send_message(
            chat_id,
            whisper_cold_handoff_reply(friend_label=first_name),
            reply_markup=cold_kb,
        )
        message_id = sent.get("message_id") if isinstance(sent, dict) else None
        if message_id is not None:
            await set_pending_whisper_ui_cleanup(
                store,
                phone,
                chat_id=chat_id,
                message_id=int(message_id),
            )


async def _handle_whisper_start(chat_id: int, token: str, message: dict[str, Any]) -> None:
    from app.book_whispers import get_book_whisper_by_token, is_whisper_expired, is_whisper_redeemed
    from app.whisper_redeem import (
        WhisperRedeemStatus,
        build_whisper_redeem_view,
        whisper_redeem_error_message,
    )

    phone = user_id_from_chat(chat_id)
    store = Store()
    await store.init_schema()
    await sync_telegram_user_profile(store, phone, message.get("from") or {})

    view = await build_whisper_redeem_view(store, token, recipient_phone=phone)
    if view is None:
        whisper = await get_book_whisper_by_token(store, token)
        if whisper is None:
            status = WhisperRedeemStatus.INVALID
        elif is_whisper_redeemed(whisper):
            status = WhisperRedeemStatus.ALREADY_REDEEMED
        elif is_whisper_expired(whisper):
            status = WhisperRedeemStatus.EXPIRED
        else:
            status = WhisperRedeemStatus.INVALID
        await _send_telegram_formatted(chat_id, whisper_redeem_error_message(status))
        return

    await _send_telegram_formatted(
        chat_id,
        view.card_text,
        reply_markup=view.reply_markup,
    )


async def _handle_whisper_tbr_callback(callback: dict[str, Any], token: str) -> None:
    from app.whisper_redeem import (
        WhisperRedeemStatus,
        redeem_whisper,
        whisper_redeem_error_message,
    )

    callback_id = str(callback.get("id") or "")
    message = callback.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    message_id = message.get("message_id")
    if chat_id is None:
        return

    phone = user_id_from_chat(int(chat_id))
    store = Store()
    await store.init_schema()

    result = await redeem_whisper(store, token, recipient_phone=phone)

    if result.status in (
        WhisperRedeemStatus.INVALID,
        WhisperRedeemStatus.EXPIRED,
        WhisperRedeemStatus.ALREADY_REDEEMED,
    ):
        if callback_id:
            await answer_callback_query(
                callback_id,
                text="Couldn't add that whisper.",
                show_alert=True,
            )
        await _send_telegram_formatted(
            int(chat_id),
            whisper_redeem_error_message(result.status),
        )
        return

    toast = "Added to your want list!"
    if result.status == WhisperRedeemStatus.ALREADY_WANT:
        toast = "Added to Reading Memory."
    elif result.status == WhisperRedeemStatus.ON_READ_LIST:
        toast = "Kept in Reading Memory."

    if callback_id:
        await answer_callback_query(callback_id, text=toast)

    if message_id is not None:
        try:
            await edit_message_reply_markup(int(chat_id), int(message_id))
        except Exception:
            logger.debug(
                "whisper redeem keyboard cleanup failed chat_id=%s message_id=%s",
                chat_id,
                message_id,
                exc_info=True,
            )

    if result.confirmation:
        await _send_telegram_formatted(int(chat_id), result.confirmation)


async def _handle_whisper_mem_yes_callback(callback: dict[str, Any], token: str) -> None:
    """PP18: Yes — add friend's perspective (same redeem path as Add to TBR)."""
    await _handle_whisper_tbr_callback(callback, token)


async def _handle_whisper_mem_no_callback(callback: dict[str, Any], token: str) -> None:
    """PP18: No — mark whisper handled without Reading Memory writes."""
    from app.whisper_redeem import (
        WhisperRedeemStatus,
        decline_whisper,
        whisper_redeem_error_message,
    )

    callback_id = str(callback.get("id") or "")
    message = callback.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    message_id = message.get("message_id")
    if chat_id is None:
        return

    phone = user_id_from_chat(int(chat_id))
    store = Store()
    await store.init_schema()

    result = await decline_whisper(store, token, recipient_phone=phone)

    if result.status in (
        WhisperRedeemStatus.INVALID,
        WhisperRedeemStatus.EXPIRED,
        WhisperRedeemStatus.ALREADY_REDEEMED,
    ):
        if callback_id:
            await answer_callback_query(
                callback_id,
                text="Couldn't update that whisper.",
                show_alert=True,
            )
        await _send_telegram_formatted(
            int(chat_id),
            whisper_redeem_error_message(result.status),
        )
        return

    if callback_id:
        await answer_callback_query(callback_id, text="Okay, skipped.")

    if message_id is not None:
        try:
            await edit_message_reply_markup(int(chat_id), int(message_id))
        except Exception:
            logger.debug(
                "whisper decline keyboard cleanup failed chat_id=%s message_id=%s",
                chat_id,
                message_id,
                exc_info=True,
            )

    if result.confirmation:
        await _send_telegram_formatted(int(chat_id), result.confirmation)


async def _handle_photo_import_callback(
    callback: dict[str, Any],
    action: str,
) -> None:
    from app.photo_import_telegram import apply_pending_photo_import_action

    callback_id = str(callback.get("id") or "")
    message = callback.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    message_id = message.get("message_id")
    if chat_id is None:
        return

    # Answer immediately — Telegram expires callbacks in a few seconds; VPN lag
    # + DB init before this used to cause 400 "query is too old" and abort import.
    toast = {
        "import": "Importing…",
        "import_all": "Importing all…",
        "skip": "Skipped",
    }.get(action, "OK")
    if callback_id:
        await answer_callback_query(callback_id, text=toast)

    phone = user_id_from_chat(int(chat_id))
    store = Store()
    await store.init_schema()

    if message_id is not None:
        try:
            await edit_message_reply_markup(int(chat_id), int(message_id))
        except Exception:
            logger.debug(
                "photo import keyboard cleanup failed chat_id=%s message_id=%s",
                chat_id,
                message_id,
                exc_info=True,
            )

    reply, _cleared = await apply_pending_photo_import_action(store, phone, action)  # type: ignore[arg-type]
    await _send_telegram_formatted(int(chat_id), reply)


async def _handle_callback_query(callback: dict[str, Any]) -> None:
    callback_id = str(callback.get("id") or "")
    data = str(callback.get("data") or "")
    message = callback.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")

    from app.photo_import_telegram import parse_photo_import_callback
    from app.whisper_redeem import (
        parse_whisper_mem_no_callback,
        parse_whisper_mem_yes_callback,
        parse_whisper_tbr_callback,
    )

    photo_action = parse_photo_import_callback(data)
    if photo_action:
        try:
            await _handle_photo_import_callback(callback, photo_action)
        except Exception:
            logger.exception("Telegram photo import callback failed chat_id=%s", chat_id)
            if callback_id:
                await answer_callback_query(
                    callback_id, text="Something went wrong.", show_alert=True
                )
        return

    token = parse_whisper_tbr_callback(data)
    if token:
        try:
            await _handle_whisper_tbr_callback(callback, token)
        except Exception:
            logger.exception("Telegram whisper TBR callback failed chat_id=%s", chat_id)
            if callback_id:
                await answer_callback_query(callback_id, text="Something went wrong.", show_alert=True)
        return

    token = parse_whisper_mem_yes_callback(data)
    if token:
        try:
            await _handle_whisper_mem_yes_callback(callback, token)
        except Exception:
            logger.exception("Telegram whisper mem-yes callback failed chat_id=%s", chat_id)
            if callback_id:
                await answer_callback_query(callback_id, text="Something went wrong.", show_alert=True)
        return

    token = parse_whisper_mem_no_callback(data)
    if token:
        try:
            await _handle_whisper_mem_no_callback(callback, token)
        except Exception:
            logger.exception("Telegram whisper mem-no callback failed chat_id=%s", chat_id)
            if callback_id:
                await answer_callback_query(callback_id, text="Something went wrong.", show_alert=True)
        return

    if callback_id:
        await answer_callback_query(callback_id)

    if not chat_id:
        return

    logger.debug("Unhandled callback_query chat_id=%s data=%r", chat_id, data)


async def _flush_paste_buffer(chat_id: int) -> None:
    await asyncio.sleep(PASTE_DEBOUNCE_SECONDS)
    chunks = _paste_buffers.pop(chat_id, [])
    _paste_flush_tasks.pop(chat_id, None)
    if not chunks:
        return
    combined = "\n".join(chunks)
    try:
        await _deliver_agent_reply(chat_id, combined)
    except Exception:
        logger.exception("Telegram paste flush failed chat_id=%s", chat_id)
        await send_message(
            chat_id,
            "Something went wrong on my side — please try again in a moment.",
        )


async def _enqueue_paste_chunk(chat_id: int, text: str) -> None:
    buf = _paste_buffers.setdefault(chat_id, [])
    buf.append(text)
    existing = _paste_flush_tasks.pop(chat_id, None)
    if existing is not None:
        existing.cancel()
    _paste_flush_tasks[chat_id] = asyncio.create_task(_flush_paste_buffer(chat_id))


async def _handle_photo_message(chat_id: int, message: dict[str, Any]) -> None:
    from app.photo_import_telegram import handle_telegram_photo_message

    phone = user_id_from_chat(chat_id)
    store = Store()
    await store.init_schema()
    await sync_telegram_user_profile(store, phone, message.get("from") or {})

    async def send_progress(text: str) -> None:
        try:
            await send_chat_action(chat_id, "typing")
        except Exception:
            logger.debug("photo sendChatAction failed chat_id=%s", chat_id, exc_info=True)
        await _send_telegram_formatted(chat_id, text)

    async def send_preview(
        text: str,
        *,
        reply_markup: dict[str, Any] | None = None,
    ) -> None:
        await _send_telegram_formatted(chat_id, text, reply_markup=reply_markup)

    await handle_telegram_photo_message(
        store,
        phone=phone,
        chat_id=chat_id,
        message=message,
        send_progress=send_progress,
        send_preview=send_preview,
    )


async def process_telegram_update(update: dict[str, Any]) -> None:
    callback = update.get("callback_query")
    if callback:
        try:
            await _handle_callback_query(callback)
        except Exception:
            logger.exception("Telegram callback_query failed")
        return

    users_shared = extract_users_shared(update)
    if users_shared:
        chat_id, shared = users_shared
        message = update.get("message") or {}
        phone = user_id_from_chat(chat_id)
        store = Store()
        await store.init_schema()
        await sync_telegram_user_profile(store, phone, message.get("from") or {})
        try:
            await _handle_whisper_users_shared(
                chat_id,
                shared,
                user_shared=message.get("user_shared")
                if isinstance(message.get("user_shared"), dict)
                else None,
            )
        except Exception:
            logger.exception("Telegram users_shared failed chat_id=%s", chat_id)
            await send_message(
                chat_id,
                "Something went wrong on my side — please try again in a moment.",
                reply_markup=remove_keyboard(),
            )
        return

    from app.photo_import_telegram import (
        extract_photo_message,
        looks_like_photo_import_reply,
        resolve_photo_import_command,
        apply_pending_photo_import_action,
    )
    from app.pending_photo_import import get_pending_photo_import
    from app.whisper_redeem import parse_whisper_start_token

    photo_msg = extract_photo_message(update)
    if photo_msg:
        chat_id, message = photo_msg
        try:
            await _handle_photo_message(chat_id, message)
        except Exception:
            logger.exception("Telegram photo import failed chat_id=%s", chat_id)
            await send_message(
                chat_id,
                "Something went wrong reading that photo — please try again in a moment.",
            )
        return

    parsed = extract_text_message(update)
    if not parsed:
        return

    chat_id, text = parsed
    user_id = user_id_from_chat(chat_id)
    message = update.get("message") or {}

    whisper_token = parse_whisper_start_token(text)
    if whisper_token:
        store = Store()
        await store.init_schema()
        await sync_telegram_user_profile(store, user_id, message.get("from") or {})
        try:
            await _handle_whisper_start(chat_id, whisper_token, message)
        except Exception:
            logger.exception("Telegram whisper start failed chat_id=%s", chat_id)
            await send_message(
                chat_id,
                "Something went wrong on my side — please try again in a moment.",
            )
        return

    text = normalize_telegram_start(text)

    store = Store()
    await store.init_schema()
    await sync_telegram_user_profile(store, user_id, message.get("from") or {})

    try:
        # Pending photo confirm via text (import / 1,4,6 / skip)
        if looks_like_photo_import_reply(text):
            pending = await get_pending_photo_import(store, user_id)
            cmd = resolve_photo_import_command(text)
            if pending and cmd:
                reply, _ = await apply_pending_photo_import_action(
                    store,
                    user_id,
                    cmd.action,
                    row_indices=cmd.row_indices,
                )
                await _send_telegram_formatted(chat_id, reply)
                return

        if await _should_debounce_paste(user_id, text, chat_id=chat_id):
            await _enqueue_paste_chunk(chat_id, text)
            return
        await _deliver_agent_reply(chat_id, text)
    except Exception:
        logger.exception("Telegram update failed chat_id=%s", chat_id)
        await send_message(
            chat_id,
            "Something went wrong on my side — please try again in a moment.",
        )
