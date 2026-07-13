"""Telegram Bot API client (httpx — no extra SDK)."""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Any, Awaitable, Callable, TypeVar

import httpx

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org"
MAX_MESSAGE_LEN = 4096
TELEGRAM_ALLOWED_UPDATES = ["message", "callback_query"]
T = TypeVar("T")


def get_bot_token() -> str:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set in the environment")
    return token


def get_webhook_secret() -> str:
    return os.getenv("TELEGRAM_WEBHOOK_SECRET", "").strip()


def _api_url(method: str) -> str:
    return f"{TELEGRAM_API}/bot{get_bot_token()}/{method}"


def _http_client(**kwargs: Any) -> httpx.AsyncClient:
    """
    Telegram API client.

    trust_env=False avoids broken HTTP_PROXY/HTTPS_PROXY on macOS that cause
    ConnectError via http_proxy during TLS handshake.
  Set TELEGRAM_HTTP_PROXY explicitly if you need a proxy.
    """
    proxy = os.getenv("TELEGRAM_HTTP_PROXY", "").strip()
    if proxy:
        return httpx.AsyncClient(proxy=proxy, trust_env=False, **kwargs)
    return httpx.AsyncClient(trust_env=False, **kwargs)


async def _with_telegram_retries(
    fn: Callable[[], Awaitable[T]],
    *,
    attempts: int = 4,
    base_delay_s: float = 2.0,
) -> T:
    """Retry transient proxy/network failures (common with VPN split tunneling)."""
    last_exc: Exception | None = None
    for attempt in range(attempts):
        try:
            return await fn()
        except (httpx.ConnectError, httpx.ReadTimeout, httpx.WriteTimeout, httpx.RemoteProtocolError) as exc:
            last_exc = exc
            if attempt + 1 >= attempts:
                break
            delay = base_delay_s * (2**attempt)
            proxy = os.getenv("TELEGRAM_HTTP_PROXY", "").strip()
            logger.warning(
                "Telegram API attempt %s/%s failed (%s); retry in %.1fs%s",
                attempt + 1,
                attempts,
                type(exc).__name__,
                delay,
                " — check ZionLadder/VPN" if proxy else "",
            )
            await asyncio.sleep(delay)
    assert last_exc is not None
    raise last_exc


def split_message(text: str, limit: int = MAX_MESSAGE_LEN) -> list[str]:
    """Split long replies for Telegram's size limit."""
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    rest = text
    while rest:
        if len(rest) <= limit:
            chunks.append(rest)
            break
        split_at = rest.rfind("\n\n", 0, limit)
        if split_at < limit // 2:
            split_at = rest.rfind("\n", 0, limit)
        if split_at < limit // 2:
            split_at = limit
        chunks.append(rest[:split_at].rstrip())
        rest = rest[split_at:].lstrip()
    return chunks


async def send_message(
    chat_id: int | str,
    text: str,
    *,
    parse_mode: str | None = None,
    reply_markup: dict[str, Any] | None = None,
) -> dict[str, Any]:
    async def _send() -> dict[str, Any]:
        last_result: dict[str, Any] = {}
        chunks = split_message(text)
        async with _http_client(timeout=60.0) as client:
            for index, chunk in enumerate(chunks):
                payload: dict[str, Any] = {
                    "chat_id": chat_id,
                    "text": chunk,
                    "disable_web_page_preview": True,
                }
                if parse_mode:
                    payload["parse_mode"] = parse_mode
                # Reply keyboards must attach to the final chunk only (Telegram UX + API).
                if reply_markup is not None and index == len(chunks) - 1:
                    payload["reply_markup"] = reply_markup
                resp = await client.post(
                    _api_url("sendMessage"),
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
                if not data.get("ok"):
                    raise RuntimeError(f"Telegram sendMessage failed: {data}")
                last_result = data.get("result") or {}
        return last_result

    return await _with_telegram_retries(_send)


async def edit_message_text(
    chat_id: int | str,
    message_id: int,
    text: str,
    *,
    parse_mode: str | None = None,
    reply_markup: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "disable_web_page_preview": True,
    }
    if parse_mode:
        payload["parse_mode"] = parse_mode
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup

    async def _edit() -> dict[str, Any]:
        async with _http_client(timeout=60.0) as client:
            resp = await client.post(_api_url("editMessageText"), json=payload)
            resp.raise_for_status()
            data = resp.json()
            if not data.get("ok"):
                raise RuntimeError(f"Telegram editMessageText failed: {data}")
            return data.get("result") or {}

    return await _with_telegram_retries(_edit)


async def edit_message_reply_markup(
    chat_id: int | str,
    message_id: int,
    *,
    reply_markup: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Remove or replace inline/reply keyboards on an existing message."""
    payload: dict[str, Any] = {
        "chat_id": chat_id,
        "message_id": message_id,
        "reply_markup": reply_markup if reply_markup is not None else {"inline_keyboard": []},
    }

    async def _edit() -> dict[str, Any]:
        async with _http_client(timeout=60.0) as client:
            resp = await client.post(_api_url("editMessageReplyMarkup"), json=payload)
            resp.raise_for_status()
            data = resp.json()
            if not data.get("ok"):
                raise RuntimeError(f"Telegram editMessageReplyMarkup failed: {data}")
            return data.get("result") or {}

    return await _with_telegram_retries(_edit)


async def answer_callback_query(
    callback_query_id: str,
    *,
    text: str | None = None,
    show_alert: bool = False,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"callback_query_id": callback_query_id}
    if text:
        payload["text"] = text
    if show_alert:
        payload["show_alert"] = True

    async with _http_client(timeout=15.0) as client:
        resp = await client.post(_api_url("answerCallbackQuery"), json=payload)
        resp.raise_for_status()
        data = resp.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram answerCallbackQuery failed: {data}")
        return data


async def send_chat_action(chat_id: int | str, action: str = "typing") -> None:
    async with _http_client(timeout=15.0) as client:
        await client.post(
            _api_url("sendChatAction"),
            json={"chat_id": chat_id, "action": action},
        )


async def set_my_description(description: str) -> dict[str, Any]:
    """Set bot profile text shown under 'What can this bot do?' before /start."""

    async def _set() -> dict[str, Any]:
        async with _http_client(timeout=60.0) as client:
            resp = await client.post(
                _api_url("setMyDescription"),
                json={"description": description},
            )
            resp.raise_for_status()
            data = resp.json()
            if not data.get("ok"):
                raise RuntimeError(f"setMyDescription failed: {data}")
            return data

    return await _with_telegram_retries(_set)


async def set_webhook(url: str, secret_token: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "url": url,
        "allowed_updates": TELEGRAM_ALLOWED_UPDATES,
        "drop_pending_updates": True,
    }
    if secret_token:
        payload["secret_token"] = secret_token
    async with _http_client(timeout=60.0) as client:
        resp = await client.post(_api_url("setWebhook"), json=payload)
        resp.raise_for_status()
        data = resp.json()
        if not data.get("ok"):
            raise RuntimeError(f"setWebhook failed: {data}")
        return data


async def get_webhook_info() -> dict[str, Any]:
    async with _http_client(timeout=60.0) as client:
        resp = await client.get(_api_url("getWebhookInfo"))
        resp.raise_for_status()
        return resp.json()


async def delete_webhook() -> dict[str, Any]:
    async with _http_client(timeout=60.0) as client:
        resp = await client.post(_api_url("deleteWebhook"), json={"drop_pending_updates": True})
        resp.raise_for_status()
        return resp.json()


async def get_updates(*, offset: int = 0, timeout: int = 30) -> list[dict[str, Any]]:
    """Long-polling: fetch pending updates (no public URL required)."""

    async def _poll() -> list[dict[str, Any]]:
        async with _http_client(timeout=float(timeout + 15)) as client:
            resp = await client.get(
                _api_url("getUpdates"),
                params={
                    "offset": offset,
                    "timeout": timeout,
                    "allowed_updates": TELEGRAM_ALLOWED_UPDATES,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            if not data.get("ok"):
                raise RuntimeError(f"getUpdates failed: {data}")
            return data.get("result") or []

    return await _with_telegram_retries(_poll)


async def get_me() -> dict[str, Any]:
    async with _http_client(timeout=60.0) as client:
        resp = await client.get(_api_url("getMe"))
        resp.raise_for_status()
        return resp.json()


async def get_chat(chat_id: int | str) -> dict[str, Any]:
    """Fetch chat metadata (first_name, username) for a user or group."""

    async def _get() -> dict[str, Any]:
        async with _http_client(timeout=15.0) as client:
            resp = await client.get(_api_url("getChat"), params={"chat_id": chat_id})
            resp.raise_for_status()
            data = resp.json()
            if not data.get("ok"):
                raise RuntimeError(f"getChat failed: {data}")
            return data.get("result") or {}

    return await _with_telegram_retries(_get)


def user_id_from_chat(chat_id: int | str) -> str:
    """Stable SQLite user key for Telegram chats."""
    return f"tg:{chat_id}"


def is_telegram_user_id(user_id: str) -> bool:
    return str(user_id).startswith("tg:")
