"""M1.696 Phase 4.1 — whisper recipient redeem."""

from __future__ import annotations

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest

from app.book_whispers import create_book_whisper, get_book_whisper_by_token
from app.whisper_redeem import (
    WhisperRedeemStatus,
    build_whisper_redeem_view,
    parse_whisper_start_token,
    parse_whisper_tbr_callback,
    redeem_whisper,
    whisper_redeem_error_message,
    whisper_tbr_callback_data,
)

pytestmark = pytest.mark.usefixtures("bind_stores")


def test_parse_whisper_start_token():
    assert parse_whisper_start_token("/start whisper_abc123") == "abc123"
    assert parse_whisper_start_token("/start@TomeWhispererBot whisper_tok_xyz") == "tok_xyz"
    assert parse_whisper_start_token("/start") is None
    assert parse_whisper_start_token("hello") is None


def test_whisper_tbr_callback_roundtrip():
    token = "abc123token"
    data = whisper_tbr_callback_data(token)
    assert data == "whisper_tbr:abc123token"
    assert parse_whisper_tbr_callback(data) == token


@pytest.mark.asyncio
async def test_build_whisper_redeem_view(test_store):
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:111",
        sender_display_name="Aurelio",
        sender_note="you will love this book today",
        source="want_list",
        custom_title="Hyperion",
        custom_author="Dan Simmons",
    )
    view = await build_whisper_redeem_view(test_store, row["whisper_token"])
    assert view is not None
    assert "Aurelio" in view.card_text
    assert "Hyperion" in view.card_text
    assert "Add to TBR" in view.card_text
    btn = view.reply_markup["inline_keyboard"][0][0]
    assert btn["text"] == "Add to TBR"
    assert btn["callback_data"] == whisper_tbr_callback_data(row["whisper_token"])


@pytest.mark.asyncio
async def test_redeem_whisper_adds_custom_want(test_store):
    recipient = "tg:999"
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:111",
        sender_display_name="Aurelio",
        sender_note="mind blowing sci fi epic here",
        source="read_list",
        custom_title="Hyperion",
        custom_author="Dan Simmons",
    )

    result = await redeem_whisper(
        test_store,
        row["whisper_token"],
        recipient_phone=recipient,
    )

    assert result.status == WhisperRedeemStatus.ADDED
    assert "Hyperion" in result.confirmation
    assert "strategize your next reads" in result.confirmation
    assert not result.welcome
    assert "Aurelio thinks" not in result.confirmation

    want = await test_store.get_want_list(recipient)
    assert any("Hyperion" in str(item.get("title") or "") for item in want)

    loaded = await get_book_whisper_by_token(test_store, row["whisper_token"])
    assert loaded is not None
    assert loaded["redeemed_at"] is not None
    assert loaded["redeemed_by_user_id"] == recipient


@pytest.mark.asyncio
async def test_redeem_whisper_catalog_book_id(test_store):
    recipient = "tg:888"
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:111",
        sender_display_name="Aurelio",
        sender_note="great space opera for sure",
        source="last_rec",
        book_id=1,
    )

    result = await redeem_whisper(test_store, row["whisper_token"], recipient_phone=recipient)
    assert result.status == WhisperRedeemStatus.ADDED
    assert await test_store.is_on_want_list(recipient, 1)


@pytest.mark.asyncio
async def test_redeem_whisper_already_want(test_store):
    recipient = "tg:777"
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:111",
        sender_display_name="Aurelio",
        sender_note="great space opera for sure",
        source="want_list",
        custom_title="Unique Whisper Title",
    )
    await test_store.add_custom_want(recipient, "Unique Whisper Title")

    result = await redeem_whisper(test_store, row["whisper_token"], recipient_phone=recipient)
    assert result.status == WhisperRedeemStatus.ALREADY_WANT
    assert "already on your want list" in result.confirmation.lower()


@pytest.mark.asyncio
async def test_redeem_whisper_expired(test_store):
    expired_at = (datetime.utcnow() - timedelta(days=1)).isoformat()
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:111",
        sender_display_name="Aurelio",
        sender_note="great space opera for sure",
        source="want_list",
        custom_title="Old Whisper",
        expires_at=expired_at,
    )

    result = await redeem_whisper(test_store, row["whisper_token"], recipient_phone="tg:555")
    assert result.status == WhisperRedeemStatus.EXPIRED
    assert "expired" in whisper_redeem_error_message(result.status).lower()


@pytest.mark.asyncio
async def test_redeem_whisper_invalid_token(test_store):
    result = await redeem_whisper(test_store, "missing-token", recipient_phone="tg:555")
    assert result.status == WhisperRedeemStatus.INVALID


@pytest.mark.asyncio
async def test_telegram_whisper_start_handler(test_store):
    from app.telegram_handlers import process_telegram_update

    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:111",
        sender_display_name="Aurelio",
        sender_note="great space opera for sure",
        source="want_list",
        custom_title="Dune",
    )

    update = {
        "update_id": 1,
        "message": {
            "chat": {"id": 42},
            "from": {"id": 42, "first_name": "Simon"},
            "text": f"/start whisper_{row['whisper_token']}",
        },
    }

    with patch("app.telegram_handlers.Store", return_value=test_store):
        with patch("app.telegram_handlers.send_message", new_callable=AsyncMock) as mock_send:
            await process_telegram_update(update)

    mock_send.assert_called_once()
    kwargs = mock_send.call_args.kwargs
    assert kwargs.get("parse_mode") == "HTML"
    assert "Aurelio" in mock_send.call_args.args[1]
    assert "Dune" in mock_send.call_args.args[1]
    markup = kwargs["reply_markup"]["inline_keyboard"][0][0]
    assert markup["text"] == "Add to TBR"


@pytest.mark.asyncio
async def test_telegram_whisper_tbr_callback(test_store):
    from app.telegram_handlers import process_telegram_update

    recipient = "tg:42"
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:111",
        sender_display_name="Aurelio",
        sender_note="great space opera for sure",
        source="want_list",
        custom_title="Foundation",
    )

    update = {
        "update_id": 2,
        "callback_query": {
            "id": "cb1",
            "data": whisper_tbr_callback_data(row["whisper_token"]),
            "message": {"chat": {"id": 42}, "message_id": 100},
        },
    }

    with patch("app.telegram_handlers.Store", return_value=test_store):
        with patch("app.telegram_handlers.answer_callback_query", new_callable=AsyncMock):
            with patch("app.telegram_handlers.edit_message_reply_markup", new_callable=AsyncMock):
                with patch("app.telegram_handlers.send_message", new_callable=AsyncMock) as mock_send:
                    await process_telegram_update(update)

    assert mock_send.call_count == 1
    bodies = [call.args[1] for call in mock_send.call_args_list]
    assert any("Foundation" in body for body in bodies)
    assert any("strategize your next reads" in body for body in bodies)
    assert not any("Aurelio thinks" in body for body in bodies)

    loaded = await get_book_whisper_by_token(test_store, row["whisper_token"])
    assert loaded is not None
    assert loaded["redeemed_by_user_id"] == recipient
