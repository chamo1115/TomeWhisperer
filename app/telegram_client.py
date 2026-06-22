"""Telegram Bot API client (httpx — no extra SDK)."""

from __future__ import annotations

import os
from typing import Any

import httpx

TELEGRAM_API = "https://api.telegram.org"
MAX_MESSAGE_LEN = 4096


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
) -> None:
    async with _http_client(timeout=60.0) as client:
        for chunk in split_message(text):
            payload: dict[str, Any] = {
                "chat_id": chat_id,
                "text": chunk,
                "disable_web_page_preview": True,
            }
            if parse_mode:
                payload["parse_mode"] = parse_mode
            resp = await client.post(
                _api_url("sendMessage"),
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            if not data.get("ok"):
                raise RuntimeError(f"Telegram sendMessage failed: {data}")


async def send_chat_action(chat_id: int | str, action: str = "typing") -> None:
    async with _http_client(timeout=15.0) as client:
        await client.post(
            _api_url("sendChatAction"),
            json={"chat_id": chat_id, "action": action},
        )


async def set_webhook(url: str, secret_token: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "url": url,
        "allowed_updates": ["message"],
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
    async with _http_client(timeout=float(timeout + 15)) as client:
        resp = await client.get(
            _api_url("getUpdates"),
            params={"offset": offset, "timeout": timeout, "allowed_updates": ["message"]},
        )
        resp.raise_for_status()
        data = resp.json()
        if not data.get("ok"):
            raise RuntimeError(f"getUpdates failed: {data}")
        return data.get("result") or []


async def get_me() -> dict[str, Any]:
    async with _http_client(timeout=60.0) as client:
        resp = await client.get(_api_url("getMe"))
        resp.raise_for_status()
        return resp.json()


def user_id_from_chat(chat_id: int | str) -> str:
    """Stable SQLite user key for Telegram chats."""
    return f"tg:{chat_id}"
