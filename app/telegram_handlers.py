"""Process Telegram webhook updates and run the agent."""

from __future__ import annotations

import logging
from typing import Any

from app.graph import get_last_reply_parse_mode, run_agent
from app.onboarding import normalize_telegram_start
from app.telegram_format import plain_find_book_to_html

logger = logging.getLogger(__name__)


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


async def process_telegram_update(update: dict[str, Any]) -> None:
    parsed = extract_text_message(update)
    if not parsed:
        return

    chat_id, text = parsed
    user_id = user_id_from_chat(chat_id)
    text = normalize_telegram_start(text)

    try:
        await send_chat_action(chat_id, "typing")
        reply = await run_agent(user_id, text)
        parse_mode = get_last_reply_parse_mode()
        if parse_mode == "HTML":
            reply = plain_find_book_to_html(reply)
        await send_message(chat_id, reply, parse_mode=parse_mode)
    except Exception:
        logger.exception("Telegram update failed chat_id=%s", chat_id)
        await send_message(
            chat_id,
            "Something went wrong on my side — please try again in a moment.",
        )
