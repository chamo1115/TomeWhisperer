"""Tests for Telegram webhook and message helpers."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.telegram_client import split_message, user_id_from_chat
from app.telegram_handlers import extract_text_message


def test_user_id_from_chat():
    assert user_id_from_chat(12345) == "tg:12345"


def test_split_message_long():
    text = "a" * 5000
    chunks = split_message(text, limit=4096)
    assert len(chunks) >= 2
    assert "".join(chunks) == text


def test_extract_text_message():
    update = {
        "update_id": 1,
        "message": {
            "chat": {"id": 99, "type": "private"},
            "text": "hello",
        },
    }
    assert extract_text_message(update) == (99, "hello")
    assert extract_text_message({"update_id": 2}) is None


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "test-secret")
    return TestClient(app)


def test_webhook_rejects_bad_secret(client):
    resp = client.post(
        "/webhook",
        json={"message": {"chat": {"id": 1}, "text": "hi"}},
        headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
    )
    assert resp.status_code == 403


def test_webhook_accepts_and_queues(client):
    with patch(
        "app.main.process_telegram_update",
        new_callable=AsyncMock,
    ) as mock_process:
        resp = client.post(
            "/webhook",
            json={
                "update_id": 1,
                "message": {"chat": {"id": 42}, "text": "hi"},
            },
            headers={"X-Telegram-Bot-Api-Secret-Token": "test-secret"},
        )
    assert resp.status_code == 200
    assert resp.json() == {"ok": True}
    mock_process.assert_called_once()
