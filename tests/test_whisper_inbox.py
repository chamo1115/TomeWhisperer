"""Whisper recipient inbox — pin copy, callbacks, pending list."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.book_whispers import create_book_whisper
from app.whisper_inbox import (
    delivery_ping_message,
    parse_whisper_inbox_open_callback,
    parse_whisper_inbox_skip_callback,
    pin_waiting_message,
    whisper_inbox_item_keyboard,
    whisper_inbox_open_callback_data,
)

pytestmark = pytest.mark.usefixtures("bind_stores")


def test_pin_and_ping_copy():
    assert pin_waiting_message(1) == "**1 whisper waiting**"
    assert pin_waiting_message(4) == "**4 whispers waiting**"
    assert "Ryan" in delivery_ping_message("Ryan")
    assert "Tap to open" in delivery_ping_message("Ryan")


def test_inbox_callback_parsers():
    assert parse_whisper_inbox_open_callback(whisper_inbox_open_callback_data())
    assert not parse_whisper_inbox_open_callback("wi:skip:abc")
    assert parse_whisper_inbox_skip_callback("wi:skip:tok123") == "tok123"
    assert parse_whisper_inbox_skip_callback("wi:open") is None


def test_inbox_item_keyboard_has_add_and_skip():
    kb = whisper_inbox_item_keyboard("abc")
    labels = [b["text"] for row in kb["inline_keyboard"] for b in row]
    assert labels == ["Add", "Skip"]
    data = [b["callback_data"] for row in kb["inline_keyboard"] for b in row]
    assert data == ["whisper_tbr:abc", "wi:skip:abc"]


def test_is_whispers_command():
    from app.whisper_inbox import is_whispers_command

    assert is_whispers_command("/whispers")
    assert is_whispers_command("/whispers@TomeWhispererBot")
    assert not is_whispers_command("/mybooks")
    assert not is_whispers_command("whispers")


@pytest.mark.asyncio
async def test_list_pending_whispers_for_recipient(test_store):
    await test_store.get_or_create_user("tg:222")
    a = await create_book_whisper(
        test_store,
        sender_user_id="tg:ryan",
        sender_display_name="Ryan",
        sender_note="quiet weekend read please try",
        source="catalog",
        custom_title="Station Eleven",
        recipient_tg_user_id="tg:222",
    )
    await create_book_whisper(
        test_store,
        sender_user_id="tg:elena",
        sender_display_name="Elena",
        sender_note="this one is for later maybe",
        source="catalog",
        custom_title="The Overstory",
        recipient_tg_user_id="tg:999",
    )
    pending = await test_store.list_pending_whispers_for_recipient("tg:222")
    assert len(pending) == 1
    assert pending[0]["whisper_token"] == a["whisper_token"]

    await test_store.mark_whisper_redeemed(
        a["whisper_token"], redeemed_by_user_id="tg:222"
    )
    assert await test_store.list_pending_whispers_for_recipient("tg:222") == []


@pytest.mark.asyncio
async def test_refresh_pin_recreates_when_edit_fails(test_store):
    """Deleted pin message → recreate + pin again while unread remain."""
    from app.whisper_inbox import refresh_whisper_inbox_pin, set_inbox_pin

    phone = "tg:222"
    await test_store.get_or_create_user(phone)
    await create_book_whisper(
        test_store,
        sender_user_id="tg:ryan",
        sender_display_name="Ryan",
        sender_note="try this quiet one",
        source="catalog",
        custom_title="Station Eleven",
        recipient_tg_user_id=phone,
    )
    await set_inbox_pin(test_store, phone, chat_id=222, message_id=10)

    mock_send = AsyncMock(return_value={"message_id": 99})
    with (
        patch(
            "app.telegram_client.edit_message_text",
            new_callable=AsyncMock,
            side_effect=RuntimeError("message to edit not found"),
        ),
        patch("app.telegram_client.pin_chat_message", new_callable=AsyncMock) as mock_pin,
        patch("app.telegram_client.delete_message", new_callable=AsyncMock),
        patch("app.telegram_client.unpin_chat_message", new_callable=AsyncMock),
        patch(
            "app.whisper_inbox._inbox_pin_is_active",
            new_callable=AsyncMock,
            return_value=True,
        ),
    ):
        await refresh_whisper_inbox_pin(test_store, phone, send_fn=mock_send)

    mock_send.assert_awaited_once()
    mock_pin.assert_awaited()
    from app.whisper_inbox import get_inbox_pin

    pin = await get_inbox_pin(test_store, phone)
    assert pin is not None
    assert pin["message_id"] == 99


@pytest.mark.asyncio
async def test_refresh_pin_repins_when_unpinned(test_store):
    """Unpinned but message still exists → re-pin without sending a new one."""
    from app.whisper_inbox import get_inbox_pin, refresh_whisper_inbox_pin, set_inbox_pin

    phone = "tg:222"
    await test_store.get_or_create_user(phone)
    await create_book_whisper(
        test_store,
        sender_user_id="tg:elena",
        sender_display_name="Elena",
        sender_note="for later maybe",
        source="catalog",
        custom_title="The Overstory",
        recipient_tg_user_id=phone,
    )
    await set_inbox_pin(test_store, phone, chat_id=222, message_id=44)

    mock_send = AsyncMock(return_value={"message_id": 100})
    with (
        patch("app.telegram_client.edit_message_text", new_callable=AsyncMock),
        patch(
            "app.telegram_client.pin_chat_message",
            new_callable=AsyncMock,
            return_value=True,
        ) as mock_pin,
        patch(
            "app.whisper_inbox._inbox_pin_is_active",
            new_callable=AsyncMock,
            return_value=True,
        ),
    ):
        await refresh_whisper_inbox_pin(test_store, phone, send_fn=mock_send)

    mock_send.assert_not_awaited()
    mock_pin.assert_awaited_once()
    pin = await get_inbox_pin(test_store, phone)
    assert pin is not None
    assert pin["message_id"] == 44


@pytest.mark.asyncio
async def test_ensure_visible_noop_when_inbox_empty(test_store):
    from app.whisper_inbox import ensure_whisper_inbox_visible

    phone = "tg:222"
    await test_store.get_or_create_user(phone)
    with patch(
        "app.whisper_inbox.refresh_whisper_inbox_pin", new_callable=AsyncMock
    ) as mock_refresh:
        await ensure_whisper_inbox_visible(test_store, phone)
    mock_refresh.assert_not_awaited()


@pytest.mark.asyncio
async def test_deliver_whisper_warm_sends_short_ping(test_store):
    from app.whisper_delivery import WhisperDeliveryPath, deliver_whisper

    async with test_store.connection() as conn:
        await conn.execute("INSERT INTO users (phone) VALUES (?)", ("tg:222",))
        await conn.commit()

    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:111",
        sender_display_name="Ryan",
        sender_note="you will love this book today",
        source="want_list",
        custom_title="Dune",
        custom_author="Frank Herbert",
        recipient_tg_user_id="tg:222",
    )

    mock_send = AsyncMock(return_value={"message_id": 55})
    with patch(
        "app.whisper_inbox.refresh_whisper_inbox_pin", new_callable=AsyncMock
    ) as mock_pin:
        result = await deliver_whisper(
            test_store, row, recipient_first_name="Jordan", send_fn=mock_send
        )

    assert result.path == WhisperDeliveryPath.WARM
    mock_send.assert_called_once()
    args, kwargs = mock_send.call_args
    assert args[0] == 222
    assert "Ryan" in args[1]
    assert "whispered a new title" in args[1].casefold() or "whispered a new title" in str(
        args[1]
    ).casefold()
    # HTML conversion may strip markdown markers
    assert "Dune" not in args[1]  # short ping — no full card
    assert kwargs["reply_markup"]["inline_keyboard"][0][0]["callback_data"] == "wi:open"
    mock_pin.assert_awaited_once()
