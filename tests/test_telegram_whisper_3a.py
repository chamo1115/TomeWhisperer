"""M1.696 Phase 3a — Telegram client keyboards and whisper friend pick."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.book_whispers import create_book_whisper, get_book_whisper_by_token
from app.pending_whisper_send import (
    clear_pending_whisper_send,
    get_pending_whisper_send,
    set_pending_whisper_send,
)
from app.telegram_client import TELEGRAM_ALLOWED_UPDATES, is_telegram_user_id
from app.telegram_handlers import extract_users_shared, process_telegram_update
from app.telegram_keyboards import (
    WHISPER_CHOOSE_FRIEND_REQUEST_ID,
    whisper_choose_friend_keyboard,
)

pytestmark = pytest.mark.usefixtures("bind_stores")


def test_whisper_choose_friend_keyboard_request_users():
    kb = whisper_choose_friend_keyboard()
    button = kb["keyboard"][0][0]
    assert button["text"] == "Choose friend"
    assert kb.get("is_persistent") is False
    assert kb.get("one_time_keyboard") is True
    req = button["request_users"]
    assert req["request_id"] == WHISPER_CHOOSE_FRIEND_REQUEST_ID
    assert req["max_quantity"] == 1
    assert req.get("request_name") is True
    assert req.get("request_username") is True


def test_is_telegram_user_id():
    assert is_telegram_user_id("tg:12345")
    assert not is_telegram_user_id("+15551234567")


def test_telegram_allowed_updates_includes_callbacks():
    assert "callback_query" in TELEGRAM_ALLOWED_UPDATES
    assert "message" in TELEGRAM_ALLOWED_UPDATES


def test_extract_users_shared():
    update = {
        "update_id": 1,
        "message": {
            "chat": {"id": 42},
            "users_shared": {
                "request_id": WHISPER_CHOOSE_FRIEND_REQUEST_ID,
                "users": [{"user_id": 999, "first_name": "Alex"}],
            },
        },
    }
    assert extract_users_shared(update) == (
        42,
        {
            "request_id": WHISPER_CHOOSE_FRIEND_REQUEST_ID,
            "users": [{"user_id": 999, "first_name": "Alex"}],
        },
    )


def test_extract_users_shared_merges_user_shared_names():
    """iOS may send id-only users_shared.users + full user_shared sibling."""
    update = {
        "update_id": 1,
        "message": {
            "chat": {"id": 42},
            "users_shared": {
                "request_id": WHISPER_CHOOSE_FRIEND_REQUEST_ID,
                "users": [{"user_id": 7777163531}],
                "user_ids": [7777163531],
            },
            "user_shared": {
                "request_id": WHISPER_CHOOSE_FRIEND_REQUEST_ID,
                "user_id": 7777163531,
                "first_name": "Fabio",
            },
        },
    }
    chat_id, shared = extract_users_shared(update)
    assert chat_id == 42
    assert shared["users"][0]["first_name"] == "Fabio"
    assert shared["users"][0]["user_id"] == 7777163531


def test_extract_users_shared_user_shared_only():
    update = {
        "update_id": 1,
        "message": {
            "chat": {"id": 42},
            "user_shared": {
                "request_id": WHISPER_CHOOSE_FRIEND_REQUEST_ID,
                "user_id": 888,
                "first_name": "Jordan",
            },
        },
    }
    chat_id, shared = extract_users_shared(update)
    assert chat_id == 42
    assert shared["users"][0]["first_name"] == "Jordan"


@pytest.mark.asyncio
async def test_pending_whisper_send_roundtrip(test_store):
    phone = "tg:111"
    await set_pending_whisper_send(test_store, phone, "tok_abc")
    assert await get_pending_whisper_send(test_store, phone) == "tok_abc"
    await clear_pending_whisper_send(test_store, phone)
    assert await get_pending_whisper_send(test_store, phone) is None


@pytest.mark.asyncio
async def test_update_book_whisper_recipient(test_store):
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:111",
        sender_display_name="Sender",
        sender_note="you will love this book",
        source="want_list",
        custom_title="Dune",
    )
    assert row.get("recipient_tg_user_id") is None

    updated = await test_store.update_book_whisper_recipient(
        row["whisper_token"],
        "tg:222",
    )
    assert updated is not None
    assert updated["recipient_tg_user_id"] == "tg:222"

    loaded = await get_book_whisper_by_token(test_store, row["whisper_token"])
    assert loaded is not None
    assert loaded["recipient_tg_user_id"] == "tg:222"


@pytest.mark.asyncio
async def test_users_shared_attaches_recipient(test_store):
    phone = "tg:42"
    row = await create_book_whisper(
        test_store,
        sender_user_id=phone,
        sender_display_name="Sender",
        sender_note="nested stories blew my mind",
        source="read_list",
        custom_title="Hyperion",
    )
    await set_pending_whisper_send(test_store, phone, row["whisper_token"])

    update = {
        "update_id": 2,
        "message": {
            "chat": {"id": 42},
            "users_shared": {
                "request_id": WHISPER_CHOOSE_FRIEND_REQUEST_ID,
                "users": [{"user_id": 777, "first_name": "Jordan"}],
            },
        },
    }

    with patch("app.telegram_handlers.Store", return_value=test_store):
        with patch("app.telegram_handlers.send_message", new_callable=AsyncMock) as mock_send:
            mock_send.return_value = {"message_id": 9001}
            with patch(
                "app.telegram_handlers.deliver_whisper",
                new_callable=AsyncMock,
            ) as mock_deliver:
                from app.whisper_delivery import WhisperDeliveryResult, WhisperDeliveryPath

                mock_deliver.return_value = WhisperDeliveryResult(
                    path=WhisperDeliveryPath.COLD,
                    sender_message="Ready to send to *Jordan*? Tap **Share whisper** below.",
                    cold_share_url="https://t.me/share/url?url=test",
                )
                await process_telegram_update(update)

    mock_deliver.assert_called_once()
    # sender confirm (jobs bar) + cold inline (no placeholder reattach message)
    assert mock_send.call_count >= 2
    first_kwargs = mock_send.call_args_list[0].kwargs
    from app.moment_nav import main_jobs_keyboard

    assert first_kwargs["reply_markup"] == main_jobs_keyboard()
    # Find the cold inline message among sends.
    inline_call = next(
        c
        for c in mock_send.call_args_list
        if (c.kwargs.get("reply_markup") or {}).get("inline_keyboard")
    )
    btn = inline_call.kwargs["reply_markup"]["inline_keyboard"][0][0]
    assert btn["text"] in ("Share whisper", "DM Jordan", "Send to Jordan")
    assert btn.get("url")
    loaded = await get_book_whisper_by_token(test_store, row["whisper_token"])
    assert loaded is not None
    assert loaded["recipient_tg_user_id"] == "tg:777"
    assert await get_pending_whisper_send(test_store, phone) is None


@pytest.mark.asyncio
async def test_whisper_telegram_reply_markup_on_note(test_store):
    from app.action_runner import run_action_plan
    from app.pending_whisper import set_pending_whisper

    phone = "tg:555"
    await set_pending_whisper(
        test_store,
        phone,
        {
            "display_title": "Dune",
            "custom_title": "Dune",
            "source": "read_list",
        },
    )
    state = {
        "phone": phone,
        "user_msg": "the spice must flow everywhere",
        "entities": {"whisper_note": "the spice must flow everywhere"},
        "action_plan": ["whisper"],
        "stream": None,
    }
    reply, _obs = await run_action_plan(state, test_store)
    assert "Choose friend" in reply
    assert "Share whisper" not in reply
    assert state.get("reply_markup") is not None
    assert state["reply_markup"]["keyboard"][0][0]["text"] == "Choose friend"
    assert state.get("whisper_cold_share") is None
