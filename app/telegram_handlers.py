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
    edit_message_caption,
    edit_message_reply_markup,
    edit_message_text,
    send_chat_action,
    send_message,
    user_id_from_chat,
)
from app.telegram_format import markdown_to_telegram_html, telegram_parse_mode_for_agent_reply
from app.telegram_keyboards import (
    WHISPER_CHOOSE_FRIEND_REQUEST_ID,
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


def _agent_reply_markups(
    agent_markup: dict[str, Any] | None,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Primary reply_markup + optional inline follow-up for agent replies.

    Choose friend (reply keyboard) replaces the jobs bar. Open-card inline stays
    a follow-up so the jobs bar can ride on the prose message.
    """
    from app.moment_nav import main_jobs_keyboard

    if agent_markup and "keyboard" in agent_markup:
        return agent_markup, None
    jobs = main_jobs_keyboard()
    inline = (
        agent_markup
        if agent_markup and "inline_keyboard" in agent_markup
        else None
    )
    return jobs, inline


async def _send_telegram_formatted(
    chat_id: int,
    text: str,
    *,
    reply_markup: dict[str, Any] | None = None,
    attach_jobs_keyboard: bool = True,
) -> dict[str, Any]:
    """Send with HTML parse mode when markdown **bold** / *italic* is present."""
    from app.moment_nav import (
        attach_main_keyboard_if_needed,
        main_jobs_keyboard,
    )

    parse_mode = telegram_parse_mode_for_agent_reply(text)
    payload = text
    if parse_mode == "HTML":
        payload = markdown_to_telegram_html(text)
    markup = reply_markup
    if attach_jobs_keyboard:
        if markup is None:
            markup = main_jobs_keyboard()
        elif "keyboard" in markup:
            # Temporary reply keyboards (e.g. Choose friend) replace the jobs bar.
            pass
        elif "inline_keyboard" in markup:
            # One message with the hub + inline chips (pre-split UX). Jobs bar
            # stays from the last reply-keyboard message when is_persistent.
            pass
        elif "remove_keyboard" in markup:
            markup = main_jobs_keyboard()
        else:
            markup = attach_main_keyboard_if_needed(markup)
    return await send_message(chat_id, payload, parse_mode=parse_mode, reply_markup=markup)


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


async def _deliver_agent_reply(
    chat_id: int,
    text: str,
    *,
    suppress_open_card: bool = False,
    silent: bool = False,
) -> str:
    """Run the agent and optionally send the reply to Telegram.

    When ``silent=True``, side effects (list writes) still run but no message
    is sent — used to collapse title-add into a single confirm+note prompt.
    """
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
    if silent:
        return reply

    await _post_agent_reply_to_chat(chat_id, reply, suppress_open_card=suppress_open_card)
    return reply


async def _post_agent_reply_to_chat(
    chat_id: int,
    reply: str,
    *,
    suppress_open_card: bool = False,
) -> None:
    parse_mode = get_last_reply_parse_mode()
    if parse_mode == "HTML":
        reply = markdown_to_telegram_html(reply)
    elif telegram_parse_mode_for_agent_reply(reply) == "HTML":
        reply = markdown_to_telegram_html(reply)
        parse_mode = "HTML"
    agent_markup = get_last_reply_markup()
    primary_markup, inline_followup = _agent_reply_markups(agent_markup)

    await send_message(
        chat_id,
        reply,
        parse_mode=parse_mode,
        reply_markup=primary_markup,
    )
    if inline_followup is not None and not suppress_open_card:
        await send_message(
            chat_id,
            "Open card:",
            reply_markup=inline_followup,
        )


async def _log_telegram_callback(
    store: Store,
    phone: str,
    *,
    callback_data: str,
    intent: str,
    bot_msg: str,
    entities: dict[str, Any] | None = None,
    action_plan: list[str] | None = None,
) -> None:
    """Persist callback turns so Yes/No / card taps show up in interactions."""
    try:
        await store.log_interaction(
            phone,
            user_msg=f"[callback] {callback_data}",
            intent=intent,
            bot_msg=bot_msg,
            action_plan=action_plan or [intent],
            entities=entities or {"callback_data": callback_data},
        )
    except Exception:
        logger.warning(
            "callback interaction log failed phone=%s intent=%s",
            phone,
            intent,
            exc_info=True,
        )


async def _deliver_memory_card_reply(
    chat_id: int,
    store: Store,
    phone: str,
    row: dict,
    title: str,
) -> None:
    """M1.74.9 Memory: book-id adapter (skip NL resolve) + receipts footer."""
    from app.moment_nav import main_jobs_keyboard
    from app.telegram_card_adapter import run_telegram_card_discuss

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

    reply, _markup = await run_telegram_card_discuss(store, phone, row, "memory")
    if telegram_parse_mode_for_agent_reply(reply) == "HTML":
        reply = markdown_to_telegram_html(reply)
        parse_mode = "HTML"
    else:
        parse_mode = None
    await send_message(
        chat_id,
        reply,
        parse_mode=parse_mode,
        reply_markup=main_jobs_keyboard(),
    )
    await _log_telegram_callback(
        store,
        phone,
        callback_data=f"bc:memory:{title}",
        intent="memory_query",
        bot_msg=reply[:2000],
        entities={"title": title, "card_action": "memory"},
        action_plan=["discuss"],
    )


async def _deliver_card_discuss_reply(
    chat_id: int,
    store: Store,
    phone: str,
    row: dict,
    action: str,
) -> None:
    """Will I like / What I thought — book-id adapter (skip NL resolve)."""
    from app.moment_nav import main_jobs_keyboard
    from app.telegram_card_adapter import run_telegram_card_discuss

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

    from app.telegram_routes import pinned_card_discuss_actions

    if action not in pinned_card_discuss_actions():
        raise ValueError(f"unsupported card discuss action: {action}")
    reply, offer_markup = await run_telegram_card_discuss(
        store, phone, row, action  # type: ignore[arg-type]
    )
    if telegram_parse_mode_for_agent_reply(reply) == "HTML":
        reply = markdown_to_telegram_html(reply)
        parse_mode = "HTML"
    else:
        parse_mode = None
    # Prefer Yes/No log offer when present; otherwise keep jobs bar.
    markup = offer_markup if offer_markup is not None else main_jobs_keyboard()
    await send_message(
        chat_id,
        reply,
        parse_mode=parse_mode,
        reply_markup=markup,
    )
    from app.book_card_actions import row_title

    title = row_title(row)
    await _log_telegram_callback(
        store,
        phone,
        callback_data=f"bc:{action}:{title}",
        intent=(
            "justify_prior"
            if action == "will_like"
            else "memory_query"
        ),
        bot_msg=reply[:2000],
        entities={"title": title, "card_action": action},
        action_plan=["discuss"],
    )


async def _handle_whisper_users_shared(
    chat_id: int,
    shared: dict[str, Any],
    *,
    user_shared: dict[str, Any] | None = None,
) -> None:
    from app.moment_nav import main_jobs_keyboard, reattach_jobs_keyboard

    request_id = shared.get("request_id")
    if request_id != WHISPER_CHOOSE_FRIEND_REQUEST_ID:
        await send_message(
            chat_id,
            "I couldn't match that contact pick — try whispering the book again.",
            reply_markup=main_jobs_keyboard(),
        )
        return

    users = shared.get("users") or []
    if not users:
        await send_message(
            chat_id,
            "No friend was selected — tap **Choose friend** to try again.",
            reply_markup=main_jobs_keyboard(),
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
            reply_markup=main_jobs_keyboard(),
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
            reply_markup=main_jobs_keyboard(),
        )
        return

    recipient_key = f"tg:{int(tg_user_id)}"
    row = await set_whisper_recipient(store, token, recipient_key)
    await clear_pending_whisper_send(store, phone)

    if row is None:
        await send_message(
            chat_id,
            "That whisper couldn't be updated — try creating a new one.",
            reply_markup=main_jobs_keyboard(),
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
            reply_markup=main_jobs_keyboard(),
        )
    elif result.cold_share_url:
        await _send_telegram_formatted(
            chat_id,
            result.sender_message,
            reply_markup=main_jobs_keyboard(),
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
        await reattach_jobs_keyboard(chat_id)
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

    toast = "Added to your Want list!"
    if result.status == WhisperRedeemStatus.ALREADY_WANT:
        toast = "Saved note to Reading Memory."
    elif result.status == WhisperRedeemStatus.ON_READ_LIST:
        toast = "Saved note to Reading Memory."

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

    from app.whisper_inbox import refresh_whisper_inbox_pin

    await refresh_whisper_inbox_pin(store, phone)


async def _handle_whisper_mem_yes_callback(callback: dict[str, Any], token: str) -> None:
    """PP18: Yes — add friend's perspective (same redeem path as Add to TBR)."""
    await _handle_whisper_tbr_callback(callback, token)


async def _handle_note_mention_callback(
    callback: dict[str, Any],
    decision: str,
    book_id: int,
) -> None:
    """Yes/No: log a finished title that was only named inside a note."""
    from app.moment_nav import main_jobs_keyboard
    from app.note_mentioned_reads import (
        clear_pending_note_mention,
        confirm_log_note_mention,
        remember_declined_note_mention,
    )
    from app.pending_title_note import (
        pop_deferred_shelf_card,
        resolve_row_for_pending_note,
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
    callback_data = f"nmr:{decision}:{book_id}"

    if decision == "n":
        await clear_pending_note_mention(store, phone)
        await remember_declined_note_mention(store, phone, book_id)
        if callback_id:
            await answer_callback_query(callback_id, text="Okay — left as a note only.")
        text = "Okay — I won't log that as finished."
    else:
        text = await confirm_log_note_mention(store, phone, book_id)
        if callback_id:
            await answer_callback_query(callback_id, text="Logged.")

    if message_id is not None:
        try:
            await edit_message_reply_markup(int(chat_id), int(message_id))
        except Exception:
            logger.warning(
                "clear note-mention keyboard failed chat_id=%s message_id=%s",
                chat_id,
                message_id,
                exc_info=True,
            )

    await _send_telegram_formatted(
        int(chat_id),
        text,
        reply_markup=main_jobs_keyboard(),
    )
    await _log_telegram_callback(
        store,
        phone,
        callback_data=callback_data,
        intent="note_mention_confirm",
        bot_msg=text,
        entities={"decision": decision, "book_id": int(book_id)},
        action_plan=["note_mention_confirm"],
    )

    # Title-add ingest: card was deferred until after Yes/No.
    deferred = await pop_deferred_shelf_card(store, phone)
    if deferred:
        row = await resolve_row_for_pending_note(store, phone, deferred)
        await _send_shelf_book_card_for_row(int(chat_id), store, phone, row)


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

    from app.whisper_inbox import refresh_whisper_inbox_pin

    await refresh_whisper_inbox_pin(store, phone)


async def _heal_whisper_inbox_pin(store: Store, phone: str) -> None:
    """Best-effort sticky pin restore; never fail the main update path."""
    try:
        from app.whisper_inbox import ensure_whisper_inbox_visible

        await ensure_whisper_inbox_visible(store, phone)
    except Exception:
        logger.debug("whisper inbox pin heal failed phone=%s", phone, exc_info=True)


async def _handle_whisper_inbox_open_callback(callback: dict[str, Any]) -> None:
    from app.whisper_inbox import open_whisper_inbox

    callback_id = str(callback.get("id") or "")
    message = callback.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    if chat_id is None:
        return
    phone = user_id_from_chat(int(chat_id))
    store = Store()
    await store.init_schema()
    if callback_id:
        await answer_callback_query(callback_id, text="Opening whispers…")
    await open_whisper_inbox(store, phone, int(chat_id))


async def _handle_whisper_inbox_skip_callback(
    callback: dict[str, Any], token: str
) -> None:
    from app.whisper_inbox import refresh_whisper_inbox_pin, skip_inbox_whisper
    from app.whisper_redeem import WhisperRedeemStatus, whisper_redeem_error_message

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
    result = await skip_inbox_whisper(store, token, recipient_phone=phone)

    if result.status in (
        WhisperRedeemStatus.INVALID,
        WhisperRedeemStatus.EXPIRED,
        WhisperRedeemStatus.ALREADY_REDEEMED,
    ):
        if callback_id:
            await answer_callback_query(
                callback_id,
                text="Couldn't skip that whisper.",
                show_alert=True,
            )
        await _send_telegram_formatted(
            int(chat_id),
            whisper_redeem_error_message(result.status),
        )
        return

    if callback_id:
        await answer_callback_query(callback_id, text="Skipped.")

    if message_id is not None:
        try:
            await edit_message_reply_markup(int(chat_id), int(message_id))
        except Exception:
            logger.debug(
                "inbox skip keyboard cleanup failed chat_id=%s message_id=%s",
                chat_id,
                message_id,
                exc_info=True,
            )

    if result.confirmation:
        await _send_telegram_formatted(int(chat_id), result.confirmation)
    await refresh_whisper_inbox_pin(store, phone)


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
        "import": "Got it — why?",
        "import_all": "Got it — why?",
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


async def _book_card_callback_context(
    callback: dict[str, Any],
    ref: Any,
) -> tuple[int, str, Store, dict[str, Any], dict[str, Any]] | None:
    """Resolve chat/phone/store/row for a book-card callback. Acks empty chat."""
    from app.book_card_access import resolve_card_ref

    callback_id = str(callback.get("id") or "")
    message = callback.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    if not chat_id:
        if callback_id:
            await answer_callback_query(callback_id)
        return None

    phone = user_id_from_chat(int(chat_id))
    store = Store()
    await store.init_schema()
    row = await resolve_card_ref(store, phone, ref)
    return int(chat_id), phone, store, row or {}, message


async def _edit_card_keyboard(
    message: dict[str, Any],
    chat_id: int,
    reply_markup: dict[str, Any],
) -> None:
    message_id = message.get("message_id")
    if message_id is None:
        return
    try:
        await edit_message_reply_markup(
            chat_id,
            int(message_id),
            reply_markup=reply_markup,
        )
    except Exception:
        logger.debug("book-card keyboard edit failed", exc_info=True)


async def _edit_card_body(
    message: dict[str, Any],
    chat_id: int,
    text_html: str,
    reply_markup: dict[str, Any] | None = None,
) -> None:
    """Edit the card message in place (caption for photos, text otherwise)."""
    message_id = message.get("message_id")
    if message_id is None:
        return
    mid = int(message_id)
    is_photo = bool(message.get("photo")) or message.get("caption") is not None
    try:
        if is_photo:
            await edit_message_caption(
                chat_id,
                mid,
                text_html,
                parse_mode="HTML",
                reply_markup=reply_markup,
            )
        else:
            await edit_message_text(
                chat_id,
                mid,
                text_html,
                parse_mode="HTML",
                reply_markup=reply_markup,
            )
    except Exception:
        logger.debug("book-card body edit failed; falling back to keyboard", exc_info=True)
        if reply_markup is not None:
            await _edit_card_keyboard(message, chat_id, reply_markup)


async def _handle_book_card_open_callback(callback: dict[str, Any], ref: Any) -> None:
    """M1.74.2 — Open card CTA."""
    from app.book_card import send_book_card
    from app.book_card_access import build_user_book_card, resolve_card_ref

    callback_id = str(callback.get("id") or "")
    message = callback.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    if not chat_id:
        if callback_id:
            await answer_callback_query(callback_id)
        return

    phone = user_id_from_chat(int(chat_id))
    store = Store()
    await store.init_schema()
    if callback_id:
        await answer_callback_query(callback_id, text="Opening…")

    row = await resolve_card_ref(store, phone, ref)
    if not row:
        await send_message(
            int(chat_id),
            "I couldn't find that book on your lists — try *show [title]*.",
        )
        return
    from app.book_card_access import shelf_row_needs_cover_enrich

    enrich = shelf_row_needs_cover_enrich(row)
    card = await build_user_book_card(
        store,
        phone,
        row,
        enrich_cover=enrich,
        progress_chat_id=int(chat_id) if enrich else None,
    )
    await send_book_card(int(chat_id), card)


async def _handle_book_card_action_callback(
    callback: dict[str, Any],
    action: str,
    ref: Any,
) -> None:
    """M1.74.9 — Memory / Will I like|What I thought / Find / More."""
    from app.book_card import (
        book_card_actions_keyboard,
        book_card_more_keyboard,
        book_card_remove_confirm_keyboard,
        book_card_status_keyboard,
        infer_list_status,
    )
    from app.book_card_access import build_user_book_card, resolve_card_ref
    from app.book_card_actions import (
        apply_remove,
        apply_status_clear_reading,
        apply_status_dnf,
        apply_status_started_reading,
        apply_status_to_read,
        apply_status_to_want,
        find_reply_for_row,
        load_notes_timeline_html,
        resolve_card_list_status,
        row_title,
        start_card_discuss_thread,
        whisper_note_prompt,
        whisper_target_from_row,
    )
    from app.moment_nav import clear_pending_capture
    from app.pending_whisper import set_pending_whisper

    callback_id = str(callback.get("id") or "")
    ctx = await _book_card_callback_context(callback, ref)
    if ctx is None:
        return
    chat_id, phone, store, row, message = ctx
    if not row:
        if callback_id:
            await answer_callback_query(callback_id, text="Book not found")
        await send_message(
            chat_id,
            "I couldn't find that book on your lists — try *show [title]*.",
        )
        return

    title = row_title(row)
    status = await resolve_card_list_status(store, phone, row)
    if status == "read":
        list_label = "Finished"
    elif status == "reading":
        list_label = "Want (TBR) — currently reading"
    else:
        list_label = "Want (TBR)"

    # Markup / in-place card edits (stay on the card — no chat-bottom spam).
    if action in {"more", "back", "status", "remove", "rmno"}:
        if action == "remove":
            from app.telegram_format import escape_html

            if callback_id:
                await answer_callback_query(callback_id, text="Confirm removal?")
            base = (message.get("caption") or message.get("text") or "").strip()
            # Strip a prior confirm footer if the user re-opened Remove.
            marker = "⚠️ Confirm removal"
            if marker in base:
                base = base.split(marker, 1)[0].rstrip()
            if not base:
                base = f"<b>{escape_html(title)}</b>"
            body = (
                f"{base}\n\n"
                f"⚠️ <b>Confirm removal</b> from your {escape_html(list_label)} list?"
            )
            await _edit_card_body(
                message,
                chat_id,
                body,
                book_card_remove_confirm_keyboard(ref),
            )
            return

        if action == "rmno":
            from app.book_card_access import build_user_book_card

            if callback_id:
                await answer_callback_query(callback_id, text="Cancelled")
            card = await build_user_book_card(store, phone, row)
            await _edit_card_body(
                message,
                chat_id,
                card.caption_html,
                book_card_more_keyboard(ref, status=status),
            )
            return

        if action == "more":
            kb = book_card_more_keyboard(ref, status=status)
            toast = "More"
        elif action == "back":
            kb = book_card_actions_keyboard(ref, status=status)
            toast = None
        else:  # status
            kb = book_card_status_keyboard(ref, status=status)
            toast = "Change status"
        if callback_id:
            await answer_callback_query(callback_id, text=toast)
        await _edit_card_keyboard(message, chat_id, kb)
        return

    if action == "why":
        if callback_id:
            await answer_callback_query(callback_id, text="Memory…")
        await clear_pending_capture(store, phone)
        await _deliver_memory_card_reply(chat_id, store, phone, row, title)
        return

    if action == "find":
        if callback_id:
            await answer_callback_query(callback_id, text="Find…")
        await _send_telegram_formatted(chat_id, find_reply_for_row(row))
        return

    if action == "who":
        if callback_id:
            await answer_callback_query(callback_id, text="Who recommended…")
        await clear_pending_capture(store, phone)
        await _deliver_card_discuss_reply(
            chat_id, store, phone, row, "who_recommended"
        )
        return

    if action == "discuss":
        if callback_id:
            await answer_callback_query(callback_id, text="Discuss…")
        await clear_pending_capture(store, phone)
        # Open discuss thread — do NOT fire memory_synthesis ("tell me more").
        invite = await start_card_discuss_thread(store, phone, row)
        await _send_telegram_formatted(chat_id, invite)
        return

    if action == "like":
        await clear_pending_capture(store, phone)
        if status == "read":
            if callback_id:
                await answer_callback_query(callback_id, text="What I thought…")
            await _deliver_card_discuss_reply(
                chat_id, store, phone, row, "what_i_thought"
            )
        else:
            if callback_id:
                await answer_callback_query(callback_id, text="Will I like this…")
            await _deliver_card_discuss_reply(
                chat_id, store, phone, row, "will_like"
            )
        return

    if action == "whisper":
        target = whisper_target_from_row(row)
        # Stale Add-books capture must not steal the next note reply.
        await clear_pending_capture(store, phone)
        await set_pending_whisper(store, phone, target.to_pending_payload())
        if callback_id:
            await answer_callback_query(callback_id, text="Whisper…")
        await _send_telegram_formatted(chat_id, whisper_note_prompt(target))
        return

    if action == "notes":
        # Legacy callback (hidden from More in M1.74.9).
        if callback_id:
            await answer_callback_query(callback_id, text="Notes…")
        html = await load_notes_timeline_html(store, phone, row)
        await send_message(chat_id, html, parse_mode="HTML")
        return

    def _strip_prior_status_toast(caption_html: str) -> str:
        marker = "\n\n✅ "
        if marker in caption_html:
            return caption_html.split(marker, 1)[0].rstrip()
        return caption_html.rstrip()

    def _status_reply_plain(reply: str) -> str:
        import re

        return re.sub(r"\*([^*]+)\*", r"\1", (reply or "").strip())

    async def _refresh_card_after_status(
        *,
        toast: str | None = None,
        confirm_reply: str | None = None,
    ) -> None:
        from app.telegram_format import escape_html

        fresh = await resolve_card_ref(store, phone, ref)
        if not fresh:
            return
        card = await build_user_book_card(store, phone, fresh)
        body = _strip_prior_status_toast(card.caption_html)
        if confirm_reply:
            plain = _status_reply_plain(confirm_reply)
            body = f"{body}\n\n✅ {escape_html(plain)}"
        if callback_id:
            # Ack the tap only — confirmation copy lives on the card (no second chat message).
            await answer_callback_query(callback_id, text=toast if toast and not confirm_reply else None)
        await _edit_card_body(
            message,
            chat_id,
            body,
            book_card_actions_keyboard(ref, status=card.status),
        )

    if action == "stS":
        if status == "reading":
            if callback_id:
                await answer_callback_query(
                    callback_id, text="Already in progress"
                )
        elif status != "want":
            if callback_id:
                await answer_callback_query(callback_id, text="TBR only")
            await _send_telegram_formatted(
                chat_id,
                f"*{title}* must be on your Want (TBR) list to mark as started.",
            )
        else:
            reply = await apply_status_started_reading(store, phone, row)
            await _refresh_card_after_status(
                toast="Started reading",
                confirm_reply=reply,
            )
        return

    if action == "stP":
        reply = await apply_status_clear_reading(store, phone, row)
        await _refresh_card_after_status(toast="Back on TBR", confirm_reply=reply)
        return

    if action == "stD":
        if status not in {"want", "reading"}:
            if callback_id:
                await answer_callback_query(callback_id, text="TBR only")
            await _send_telegram_formatted(
                chat_id, f"*{title}* isn't on your Want list."
            )
            return
        reply = await apply_status_dnf(store, phone, row)
        await _refresh_card_after_status(toast="Logged DNF", confirm_reply=reply)
        return

    if action == "stR":
        if status == "read":
            await _refresh_card_after_status(
                toast="Already finished",
                confirm_reply=f"*{title}* is already on your Finished list.",
            )
        else:
            reply = await apply_status_to_read(store, phone, row)
            await _refresh_card_after_status(
                toast="Marked finished",
                confirm_reply=reply,
            )
        return

    if action == "stW":
        if status == "want":
            await _refresh_card_after_status(
                toast="Already on TBR",
                confirm_reply=f"*{title}* is already on your Want (TBR) list.",
            )
        else:
            reply = await apply_status_to_want(store, phone, row)
            await _refresh_card_after_status(
                toast="Moved to TBR",
                confirm_reply=reply,
            )
        return

    if action == "rmok":
        from app.telegram_format import escape_html

        if callback_id:
            await answer_callback_query(callback_id, text="Removing…")
        reply = await apply_remove(store, phone, row)
        # Confirm stays on the card — don't send a separate bottom message.
        await _edit_card_body(
            message,
            chat_id,
            f"✅ Removed <b>{escape_html(title)}</b> from your {escape_html(list_label)} list.",
            {"inline_keyboard": []},
        )
        _ = reply
        return

    if callback_id:
        await answer_callback_query(callback_id, text="Unknown action")


async def _try_open_book_card_message(chat_id: int, phone: str, text: str) -> bool:
    """If text is an open-card alias, send the card and return True."""
    from app.book_card import send_book_card
    from app.book_card_access import extract_open_book_title, open_card_for_title

    title = extract_open_book_title(text)
    if not title:
        return False
    store = Store()
    await store.init_schema()
    from app.book_card_access import resolve_user_book_row, shelf_row_needs_cover_enrich

    row = await resolve_user_book_row(store, phone, title)
    enrich = shelf_row_needs_cover_enrich(row) if row else False
    card = await open_card_for_title(
        store,
        phone,
        title,
        progress_chat_id=int(chat_id) if enrich else None,
        enrich_cover=enrich,
    )
    if card is None:
        await _send_telegram_formatted(
            chat_id,
            f"I don't see *{title}* on your want or read list yet — "
            "add it first, then try *show {title}* again.",
        )
        return True
    try:
        await send_chat_action(chat_id, "typing")
    except Exception:
        pass
    await send_book_card(chat_id, card)
    return True


async def _handle_moment_nav_text(chat_id: int, phone: str, text: str) -> bool:
    """Handle persistent keyboard taps + /commands. Returns True when consumed."""
    from app.moment_nav import (
        BTN_ADD_BOOKS,
        BTN_MY_BOOKS,
        BTN_WHAT_NEXT,
        add_books_destination_keyboard,
        add_books_hub_message,
        clear_pending_capture,
        normalize_jobs_nav_text,
    )
    from app.my_books import (
        clear_pending_my_books_search,
        my_books_chooser_keyboard,
        my_books_chooser_message,
    )

    nav = normalize_jobs_nav_text(text)
    if not nav:
        return False

    store = Store()
    await store.init_schema()
    await clear_pending_capture(store, phone)
    await clear_pending_my_books_search(store, phone)
    from app.pending_title_note import (
        clear_deferred_shelf_card,
        clear_pending_title_note,
    )

    # Jobs-bar navigation abandons in-flight title-note / deferred-card waits.
    await clear_pending_title_note(store, phone)
    await clear_deferred_shelf_card(store, phone)

    if nav == BTN_WHAT_NEXT:
        from app.telegram_routes import run_what_next_turn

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
        reply = await run_what_next_turn(phone)
        await _post_agent_reply_to_chat(chat_id, reply)
        return True

    if nav == BTN_MY_BOOKS:
        await _send_telegram_formatted(
            chat_id,
            my_books_chooser_message(),
            reply_markup=my_books_chooser_keyboard(),
        )
        return True

    if nav == BTN_ADD_BOOKS:
        await _send_telegram_formatted(
            chat_id,
            add_books_hub_message(),
            reply_markup=add_books_destination_keyboard(),
        )
        return True

    return False


async def _deliver_my_books_list(
    chat_id: int,
    store: Store,
    phone: str,
    section: str,
    *,
    sort: str = "newest",
    page: int = 0,
    rows: list[dict[str, Any]] | None = None,
    edit_message_id: int | None = None,
) -> None:
    """Single compact message: chips + title rows + Prev/More."""
    from app.my_books import load_my_books_list_view

    text, kb = await load_my_books_list_view(
        store,
        phone,
        section,  # type: ignore[arg-type]
        sort=sort,  # type: ignore[arg-type]
        page=page,
        rows=rows,
    )
    # List header is already Telegram HTML (<pre> banner + meta rows).
    if edit_message_id is not None:
        try:
            await edit_message_text(
                chat_id,
                edit_message_id,
                text,
                parse_mode="HTML",
                reply_markup=kb,
            )
            return
        except Exception as exc:
            # edit_message_text already no-ops "message is not modified"; other
            # failures still fall back to a new message.
            if "message is not modified" in str(exc).casefold():
                return
            logger.debug("my-books edit failed; sending new message", exc_info=True)
    await send_message(
        chat_id,
        text,
        parse_mode="HTML",
        reply_markup=kb,
    )
    from app.moment_nav import reattach_jobs_keyboard

    await reattach_jobs_keyboard(chat_id)


async def _handle_my_books_dest_callback(
    callback: dict[str, Any],
    section: str,
) -> None:
    callback_id = str(callback.get("id") or "")
    message = callback.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    if not chat_id:
        if callback_id:
            await answer_callback_query(callback_id)
        return

    phone = user_id_from_chat(int(chat_id))
    store = Store()
    await store.init_schema()
    if callback_id:
        label = "Want (TBR)" if section == "want" else "Already Read"
        await answer_callback_query(callback_id, text=label)
    await _deliver_my_books_list(
        int(chat_id), store, phone, section, sort="newest", page=0
    )


async def _handle_my_books_sort_callback(
    callback: dict[str, Any],
    section: str,
    sort: str,
) -> None:
    from app.my_books import (
        active_sort_from_list_message_text,
        clear_pending_my_books_search,
        my_books_search_prompt,
        set_pending_my_books_search,
    )

    callback_id = str(callback.get("id") or "")
    message = callback.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    message_id = message.get("message_id")
    if not chat_id:
        if callback_id:
            await answer_callback_query(callback_id)
        return

    # Already on this sort → ack only; do not edit or send a duplicate list.
    if sort != "search":
        current = active_sort_from_list_message_text(str(message.get("text") or ""))
        if current == sort:
            if callback_id:
                await answer_callback_query(callback_id)
            return

    phone = user_id_from_chat(int(chat_id))
    store = Store()
    await store.init_schema()
    await clear_pending_my_books_search(store, phone)

    if sort == "search":
        await set_pending_my_books_search(store, phone, section)  # type: ignore[arg-type]
        if callback_id:
            await answer_callback_query(callback_id, text="Search")
        await _send_telegram_formatted(int(chat_id), my_books_search_prompt())
        return

    if callback_id:
        await answer_callback_query(
            callback_id,
            text="Newest" if sort == "newest" else "Most Recs",
        )
    await _deliver_my_books_list(
        int(chat_id),
        store,
        phone,
        section,
        sort=sort,
        page=0,
        edit_message_id=int(message_id) if message_id is not None else None,
    )


async def _handle_my_books_page_callback(
    callback: dict[str, Any],
    section: str,
    sort: str,
    page: int,
) -> None:
    callback_id = str(callback.get("id") or "")
    message = callback.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    message_id = message.get("message_id")
    if not chat_id:
        if callback_id:
            await answer_callback_query(callback_id)
        return

    phone = user_id_from_chat(int(chat_id))
    store = Store()
    await store.init_schema()
    if callback_id:
        await answer_callback_query(callback_id)
    await _deliver_my_books_list(
        int(chat_id),
        store,
        phone,
        section,
        sort=sort,
        page=page,
        edit_message_id=int(message_id) if message_id is not None else None,
    )


async def _handle_pending_my_books_search_text(
    chat_id: int, phone: str, text: str
) -> bool:
    from app.my_books import (
        clear_pending_my_books_search,
        filter_rows_by_query,
        get_pending_my_books_search,
        load_sorted_rows,
    )

    store = Store()
    await store.init_schema()
    section = await get_pending_my_books_search(store, phone)
    if section is None:
        return False
    await clear_pending_my_books_search(store, phone)
    rows = await load_sorted_rows(store, phone, section, "newest")
    matched = filter_rows_by_query(rows, text)
    if not matched:
        await _send_telegram_formatted(
            chat_id,
            f"No matches for *{text.strip()}* in this list.\n"
            "Try another title, or tap **My books**.",
        )
        return True
    await _deliver_my_books_list(
        chat_id,
        store,
        phone,
        section,
        sort="newest",
        page=0,
        rows=matched,
    )
    return True


async def _send_shelf_book_card_for_row(
    chat_id: int,
    store: Store,
    phone: str,
    row: dict[str, Any] | None,
    *,
    enrich_cover: bool = True,
    announce_cover_lookup: bool = True,
) -> bool:
    """Send the full book card (cover + actions) for a shelf row.

    Ingest paths set ``enrich_cover`` / ``announce_cover_lookup`` so we may look
    up + persist a cover (with a progress ping). My books reopen should call
    ``build_user_book_card(..., enrich_cover=False)`` instead.
    """
    if not row:
        return False
    from app.book_card import send_book_card
    from app.book_card_access import build_user_book_card

    card = await build_user_book_card(
        store,
        phone,
        row,
        enrich_cover=enrich_cover,
        progress_chat_id=chat_id if announce_cover_lookup else None,
    )
    await send_book_card(int(chat_id), card)
    return True


async def _handle_pending_title_note_text(chat_id: int, phone: str, text: str) -> bool:
    """Optional note after Add-books → Title & author."""
    from app.moment_nav import main_jobs_keyboard
    from app.note_mentioned_reads import offer_for_note
    from app.pending_title_note import (
        clear_pending_title_note,
        format_orphan_title_note_message,
        get_pending_title_note,
        looks_like_title_note_skip,
        resolve_row_for_pending_note,
        set_deferred_shelf_card,
    )

    store = Store()
    await store.init_schema()
    pending = await get_pending_title_note(store, phone)
    if not pending:
        return False

    # Don't steal unrelated commands / discuss phrases.
    from app.moment_nav import looks_like_non_book_capture_text

    if looks_like_non_book_capture_text(text) and not looks_like_title_note_skip(text):
        await clear_pending_title_note(store, phone)
        return False

    title = str(pending.get("title") or "that book")
    destination = pending.get("destination") or "want"
    row = await resolve_row_for_pending_note(store, phone, pending)
    # Orphan wait (book removed / never landed) — don't fall through to the agent.
    if row is None:
        await clear_pending_title_note(store, phone)
        await _send_telegram_formatted(
            chat_id,
            format_orphan_title_note_message(),
            reply_markup=main_jobs_keyboard(),
        )
        return True

    if looks_like_title_note_skip(text):
        # Already confirmed on the Saved…+note prompt — skip the extra ack; card only.
        await clear_pending_title_note(store, phone)
        await _send_shelf_book_card_for_row(chat_id, store, phone, row)
        return True

    note = (text or "").strip()
    if len(note) < 2:
        await _send_telegram_formatted(
            chat_id,
            "Send a short note, or reply *skip*.",
            reply_markup=main_jobs_keyboard(),
        )
        return True

    book_id = pending.get("book_id")
    author = pending.get("author")
    if destination == "want":
        if book_id is not None:
            await store.merge_want_note(phone, note, book_id=int(book_id))
        elif row.get("id") is not None:
            await store.merge_want_note(phone, note, book_id=int(row["id"]))
        else:
            await store.merge_want_note(
                phone,
                note,
                custom_title=title,
                custom_author=author,
            )
    else:
        if book_id is not None:
            await store.merge_read_note(phone, note, book_id=int(book_id))
        elif row.get("id") is not None:
            await store.merge_read_note(phone, note, book_id=int(row["id"]))
        else:
            await store.merge_read_note(
                phone,
                note,
                custom_title=title,
            )

    await clear_pending_title_note(store, phone)
    # Refresh row after note merge so the card shows the new note.
    row = await resolve_row_for_pending_note(store, phone, pending) or row
    reply = f"Saved your note on *{title}*."
    markup = main_jobs_keyboard()
    defer_card = False
    if destination == "want":
        footer, kb, _book = await offer_for_note(
            store, phone, note, exclude_title=title
        )
        if footer:
            reply = f"{reply}\n\n{footer}"
            if kb is not None:
                markup = kb
            # Wait for Yes/No before sending the Want card.
            card_book_id = book_id
            if card_book_id is None and row and row.get("id") is not None:
                try:
                    card_book_id = int(row["id"])
                except (TypeError, ValueError):
                    card_book_id = None
            await set_deferred_shelf_card(
                store,
                phone,
                title=str(row.get("title") or title) if row else title,
                destination="want",
                author=(row.get("author") if row else author) or author,
                book_id=card_book_id,
            )
            defer_card = True
    await _send_telegram_formatted(chat_id, reply, reply_markup=markup)
    if not defer_card:
        await _send_shelf_book_card_for_row(chat_id, store, phone, row)
    return True


async def _handle_pending_capture_text(chat_id: int, phone: str, text: str) -> bool:
    """Consume title/paste capture follow-ups from the Add books hub."""
    from app.book_match import parse_title_author
    from app.moment_nav import (
        clear_pending_capture,
        get_pending_capture,
        looks_like_non_book_capture_text,
        main_jobs_keyboard,
        paste_capture_to_agent_message,
        title_capture_to_agent_message,
    )
    from app.pending_title_note import (
        find_row_after_title_capture,
        format_title_add_failed_message,
        format_title_note_prompt,
        set_pending_title_note,
    )

    store = Store()
    await store.init_schema()
    pending = await get_pending_capture(store, phone)
    if not pending or pending.get("mode") not in {"title", "paste"}:
        return False

    # Stale Add-books capture must not steal discuss / justify / decide phrases
    # (this is how "I'm in between Anathem" / justify sentences became read titles).
    if looks_like_non_book_capture_text(text):
        await clear_pending_capture(store, phone)
        # Consume the turn — returning False lets the agent free-text path
        # mis-file the same phrase as a custom want title.
        await _send_telegram_formatted(
            chat_id,
            "That doesn't look like a book title. "
            "Send a **title** (and author if you have it), or tap **Add books** to start over.",
            reply_markup=main_jobs_keyboard(),
        )
        return True

    mode = pending["mode"]
    destination = pending.get("destination") or "want"
    await clear_pending_capture(store, phone)
    if mode == "title":
        # Silent agent run writes the list; one Telegram message confirms + asks note.
        await _deliver_agent_reply(
            chat_id,
            title_capture_to_agent_message(text, destination=destination),
            suppress_open_card=True,
            silent=True,
        )
        # Follow-up: optional memory note — only if the silent add actually landed.
        parsed_title, parsed_author = parse_title_author(text)
        display_title = (parsed_title or text).strip()
        row = await find_row_after_title_capture(
            store,
            phone,
            display_title=display_title,
            author=parsed_author,
            destination=destination,  # type: ignore[arg-type]
        )
        if row is None:
            await _send_telegram_formatted(
                chat_id,
                format_title_add_failed_message(destination=destination),  # type: ignore[arg-type]
                reply_markup=main_jobs_keyboard(),
            )
            return True
        display_title = str(row.get("title") or display_title).strip()
        parsed_author = row.get("author") or parsed_author
        book_id: int | None = None
        if row.get("id") is not None:
            try:
                book_id = int(row["id"])
            except (TypeError, ValueError):
                book_id = None
        await set_pending_title_note(
            store,
            phone,
            title=display_title,
            destination=destination,  # type: ignore[arg-type]
            author=parsed_author,
            book_id=book_id,
        )
        await _send_telegram_formatted(
            chat_id,
            format_title_note_prompt(display_title, destination=destination),  # type: ignore[arg-type]
            reply_markup=main_jobs_keyboard(),
        )
        return True
    routed = paste_capture_to_agent_message(text, destination=destination)
    if await _should_debounce_paste(phone, routed, chat_id=chat_id):
        await _enqueue_paste_chunk(chat_id, routed)
    else:
        await _deliver_agent_reply(chat_id, routed)
    return True


async def _handle_add_books_callback(callback: dict[str, Any], action: str) -> None:
    from app.moment_nav import (
        add_books_destination_keyboard,
        add_books_hub_message,
        add_books_method_keyboard,
        add_books_method_message,
        capture_prompt,
        clear_pending_capture,
        get_pending_capture,
        main_jobs_keyboard,
        set_pending_capture,
    )

    callback_id = str(callback.get("id") or "")
    message = callback.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    if not chat_id:
        if callback_id:
            await answer_callback_query(callback_id)
        return

    phone = user_id_from_chat(int(chat_id))
    store = Store()
    await store.init_schema()

    if action == "cancel":
        await clear_pending_capture(store, phone)
        from app.pending_title_note import (
            clear_deferred_shelf_card,
            clear_pending_title_note,
        )

        await clear_pending_title_note(store, phone)
        await clear_deferred_shelf_card(store, phone)
        if callback_id:
            await answer_callback_query(callback_id, text="Cancelled")
        await send_message(
            int(chat_id),
            "Okay — use **Add books** anytime.",
            reply_markup=main_jobs_keyboard(),
        )
        return

    if action == "back":
        await clear_pending_capture(store, phone)
        if callback_id:
            await answer_callback_query(callback_id, text="Back")
        await _send_telegram_formatted(
            int(chat_id),
            add_books_hub_message(),
            reply_markup=add_books_destination_keyboard(),
        )
        return

    if action in {"dest:want", "dest:read"}:
        destination = "want" if action.endswith("want") else "read"
        from app.pending_title_note import (
            clear_deferred_shelf_card,
            clear_pending_title_note,
        )

        # Starting a new Add-books flow abandons any leftover note wait.
        await clear_pending_title_note(store, phone)
        await clear_deferred_shelf_card(store, phone)
        await set_pending_capture(store, phone, destination=destination, mode=None)
        if callback_id:
            await answer_callback_query(
                callback_id,
                text="Want (TBR)" if destination == "want" else "Already Read",
            )
        await _send_telegram_formatted(
            int(chat_id),
            add_books_method_message(destination),
            reply_markup=add_books_method_keyboard(destination),
        )
        return

    # Normalize legacy one-step actions → method:* with default want
    method = action
    if action in {"photo", "title", "paste"}:
        method = f"method:{action}"
        pending = await get_pending_capture(store, phone)
        if not pending:
            await set_pending_capture(store, phone, destination="want", mode=None)

    if method.startswith("method:"):
        kind = method.split(":", 1)[1]
        pending = await get_pending_capture(store, phone)
        destination = (pending or {}).get("destination") or "want"
        from app.pending_title_note import (
            clear_deferred_shelf_card,
            clear_pending_title_note,
        )

        await clear_pending_title_note(store, phone)
        await clear_deferred_shelf_card(store, phone)
        if kind == "photo":
            await set_pending_capture(
                store, phone, destination=destination, mode="photo"
            )
            if callback_id:
                await answer_callback_query(callback_id, text="Send a photo")
            await _send_telegram_formatted(
                int(chat_id),
                capture_prompt("photo", destination),
            )
            return
        if kind == "title":
            await set_pending_capture(
                store, phone, destination=destination, mode="title"
            )
            if callback_id:
                await answer_callback_query(callback_id, text="Type a title")
            await _send_telegram_formatted(
                int(chat_id),
                capture_prompt("title", destination),
            )
            return
        if kind == "paste":
            await set_pending_capture(
                store, phone, destination=destination, mode="paste"
            )
            if callback_id:
                await answer_callback_query(callback_id, text="Paste your list")
            await _send_telegram_formatted(
                int(chat_id),
                capture_prompt("paste", destination),
            )
            return

    if callback_id:
        await answer_callback_query(callback_id)


async def _handle_callback_query(callback: dict[str, Any]) -> None:
    callback_id = str(callback.get("id") or "")
    data = str(callback.get("data") or "")
    message = callback.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")

    from app.book_card import parse_book_card_callback
    from app.moment_nav import parse_add_books_callback
    from app.my_books import (
        parse_my_books_dest_callback,
        parse_my_books_page_callback,
        parse_my_books_sort_callback,
    )
    from app.photo_import_telegram import parse_photo_import_callback
    from app.whisper_redeem import (
        parse_whisper_mem_no_callback,
        parse_whisper_mem_yes_callback,
        parse_whisper_tbr_callback,
    )

    my_books_dest = parse_my_books_dest_callback(data)
    if my_books_dest:
        try:
            await _handle_my_books_dest_callback(callback, my_books_dest)
        except Exception:
            logger.exception("Telegram my-books dest callback failed chat_id=%s", chat_id)
            if callback_id:
                await answer_callback_query(
                    callback_id, text="Something went wrong.", show_alert=True
                )
        return

    my_books_sort = parse_my_books_sort_callback(data)
    if my_books_sort:
        section, sort = my_books_sort
        try:
            await _handle_my_books_sort_callback(callback, section, sort)
        except Exception:
            logger.exception("Telegram my-books sort callback failed chat_id=%s", chat_id)
            if callback_id:
                await answer_callback_query(
                    callback_id, text="Something went wrong.", show_alert=True
                )
        return

    my_books_page = parse_my_books_page_callback(data)
    if my_books_page:
        section, sort, page = my_books_page
        try:
            await _handle_my_books_page_callback(callback, section, sort, page)
        except Exception:
            logger.exception("Telegram my-books page callback failed chat_id=%s", chat_id)
            if callback_id:
                await answer_callback_query(
                    callback_id, text="Something went wrong.", show_alert=True
                )
        return

    add_books_action = parse_add_books_callback(data)
    if add_books_action:
        try:
            await _handle_add_books_callback(callback, add_books_action)
        except Exception:
            logger.exception("Telegram add-books callback failed chat_id=%s", chat_id)
            if callback_id:
                await answer_callback_query(
                    callback_id, text="Something went wrong.", show_alert=True
                )
        return

    card_parsed = parse_book_card_callback(data)
    if card_parsed:
        action, ref = card_parsed
        try:
            if action == "open":
                await _handle_book_card_open_callback(callback, ref)
            else:
                await _handle_book_card_action_callback(callback, action, ref)
        except Exception:
            logger.exception(
                "Telegram book card action failed action=%s chat_id=%s",
                action,
                chat_id,
            )
            if callback_id:
                await answer_callback_query(
                    callback_id, text="Something went wrong.", show_alert=True
                )
        return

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

    from app.whisper_inbox import (
        parse_whisper_inbox_open_callback,
        parse_whisper_inbox_skip_callback,
    )

    if parse_whisper_inbox_open_callback(data):
        try:
            await _handle_whisper_inbox_open_callback(callback)
        except Exception:
            logger.exception("Telegram whisper inbox open failed chat_id=%s", chat_id)
            if callback_id:
                await answer_callback_query(
                    callback_id, text="Something went wrong.", show_alert=True
                )
        return

    inbox_skip = parse_whisper_inbox_skip_callback(data)
    if inbox_skip:
        try:
            await _handle_whisper_inbox_skip_callback(callback, inbox_skip)
        except Exception:
            logger.exception("Telegram whisper inbox skip failed chat_id=%s", chat_id)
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

    from app.note_mentioned_reads import parse_note_mention_callback

    nmr = parse_note_mention_callback(data)
    if nmr:
        try:
            await _handle_note_mention_callback(callback, nmr[0], nmr[1])
        except Exception:
            logger.exception("Telegram note-mention callback failed chat_id=%s", chat_id)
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
    # Defense in depth: if two pollers briefly race, only the first claim replies.
    raw_update_id = update.get("update_id")
    if raw_update_id is not None:
        try:
            store = Store()
            await store.init_schema()
            claimed = await store.claim_telegram_update(int(raw_update_id))
            if not claimed:
                logger.info(
                    "Skipping already-claimed Telegram update_id=%s",
                    raw_update_id,
                )
                return
        except Exception:
            logger.exception(
                "Telegram update claim failed update_id=%s; continuing",
                raw_update_id,
            )

    callback = update.get("callback_query")
    if callback:
        try:
            message = callback.get("message") or {}
            chat = message.get("chat") or {}
            chat_id = chat.get("id")
            if chat_id is not None:
                store = Store()
                await store.init_schema()
                await _heal_whisper_inbox_pin(store, user_id_from_chat(int(chat_id)))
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
        await _heal_whisper_inbox_pin(store, phone)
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
            from app.moment_nav import main_jobs_keyboard

            await send_message(
                chat_id,
                "Something went wrong on my side — please try again in a moment.",
                reply_markup=main_jobs_keyboard(),
            )
        return

    from app.photo_import_telegram import (
        extract_photo_message,
        looks_like_photo_import_reply,
        resolve_photo_import_command,
        apply_pending_photo_import_action,
        handle_pending_photo_reason_reply,
    )
    from app.pending_photo_import import get_pending_photo_import
    from app.whisper_redeem import parse_whisper_start_token

    photo_msg = extract_photo_message(update)
    if photo_msg:
        chat_id, message = photo_msg
        try:
            phone = user_id_from_chat(chat_id)
            store = Store()
            await store.init_schema()
            await _heal_whisper_inbox_pin(store, phone)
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
        await _heal_whisper_inbox_pin(store, user_id)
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
    # Sticky whisper pin: restore on any text if unread remain.
    await _heal_whisper_inbox_pin(store, user_id)

    try:
        # M1.91b — Why-save reply must win before agent / paste / import cmds
        reason_reply = await handle_pending_photo_reason_reply(store, user_id, text)
        if reason_reply is not None:
            reply, _ = reason_reply
            await _send_telegram_formatted(chat_id, reply)
            return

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

        from app.whisper_inbox import is_whispers_command, open_whisper_inbox

        if is_whispers_command(text):
            await open_whisper_inbox(store, user_id, chat_id)
            return

        # M1.74 Phase 3 — persistent jobs keyboard
        if await _handle_moment_nav_text(chat_id, user_id, text):
            return

        # Whisper note reply must win over Add-books capture / paste debounce.
        from app.pending_whisper import get_pending_whisper

        if await get_pending_whisper(store, user_id):
            await _deliver_agent_reply(chat_id, text)
            return

        # Active Add-books capture must win over a leftover title-note wait
        # (otherwise "The Partner" becomes a note on a stale pending title).
        from app.moment_nav import get_pending_capture

        pending_cap = await get_pending_capture(store, user_id)
        if pending_cap and pending_cap.get("mode") in {"title", "paste", "photo"}:
            if await _handle_pending_capture_text(chat_id, user_id, text):
                return

        # Optional note after Add-books → Title & author
        if await _handle_pending_title_note_text(chat_id, user_id, text):
            return

        # Add books hub follow-up when capture was only destination-picked (no mode yet)
        if await _handle_pending_capture_text(chat_id, user_id, text):
            return

        # My books Search chip follow-up
        if await _handle_pending_my_books_search_text(chat_id, user_id, text):
            return

        if await _try_open_book_card_message(chat_id, user_id, text):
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
