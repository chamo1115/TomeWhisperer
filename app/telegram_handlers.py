"""Process Telegram webhook updates and run the agent."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from app.graph import get_last_reply_parse_mode, run_agent
from app.onboarding import normalize_telegram_start
from app.telegram_client import send_chat_action, send_message, user_id_from_chat
from app.telegram_format import markdown_to_telegram_html, telegram_parse_mode_for_agent_reply

logger = logging.getLogger(__name__)

# Debounce split Notes pastes so Telegram chunking yields one import confirmation.
PASTE_DEBOUNCE_SECONDS = 2.5
_paste_buffers: dict[int, list[str]] = {}
_paste_flush_tasks: dict[int, asyncio.Task] = {}


def extract_text_message(update: dict[str, Any]) -> tuple[int, str] | None:
    """Return (chat_id, text) for a normal text message, or None to ignore."""
    message = update.get("message")
    if not message:
        return None
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    if chat_id is None:
        return None
    text = (message.get("text") or "").strip()
    if not text:
        return None
    return int(chat_id), text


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


async def _deliver_agent_reply(chat_id: int, text: str) -> None:
    user_id = user_id_from_chat(chat_id)
    await send_chat_action(chat_id, "typing")
    reply = await run_agent(user_id, text)
    parse_mode = get_last_reply_parse_mode()
    if parse_mode == "HTML":
        reply = markdown_to_telegram_html(reply)
    elif telegram_parse_mode_for_agent_reply(reply) == "HTML":
        reply = markdown_to_telegram_html(reply)
        parse_mode = "HTML"
    await send_message(chat_id, reply, parse_mode=parse_mode)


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


async def process_telegram_update(update: dict[str, Any]) -> None:
    parsed = extract_text_message(update)
    if not parsed:
        return

    chat_id, text = parsed
    user_id = user_id_from_chat(chat_id)
    text = normalize_telegram_start(text)

    try:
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
