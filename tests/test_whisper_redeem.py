"""M1.696 Phase 4.1 — whisper recipient redeem."""

from __future__ import annotations

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest

from app.book_whispers import create_book_whisper, get_book_whisper_by_token
from app.whisper_redeem import (
    WhisperCardKind,
    WhisperRedeemStatus,
    build_whisper_redeem_view,
    decline_whisper,
    parse_whisper_mem_no_callback,
    parse_whisper_mem_yes_callback,
    parse_whisper_start_token,
    parse_whisper_tbr_callback,
    redeem_whisper,
    whisper_mem_no_callback_data,
    whisper_mem_yes_callback_data,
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


def test_whisper_mem_callback_roundtrip():
    token = "xyz789token"
    yes = whisper_mem_yes_callback_data(token)
    no = whisper_mem_no_callback_data(token)
    assert yes == "whisper_mem_yes:xyz789token"
    assert no == "whisper_mem_no:xyz789token"
    assert parse_whisper_mem_yes_callback(yes) == token
    assert parse_whisper_mem_no_callback(no) == token
    assert parse_whisper_mem_yes_callback(no) is None
    assert parse_whisper_tbr_callback(yes) is None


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
    assert view.card_kind == WhisperCardKind.ADD_TBR
    assert "Aurelio" in view.card_text
    assert "Hyperion" in view.card_text
    assert "Add" in view.card_text
    row_btns = view.reply_markup["inline_keyboard"][0]
    assert [b["text"] for b in row_btns] == ["Add", "Skip"]
    assert row_btns[0]["callback_data"] == whisper_tbr_callback_data(row["whisper_token"])


@pytest.mark.asyncio
async def test_build_whisper_redeem_view_already_on_want_uses_add_skip(test_store):
    """Already on Want → same Add/Skip CTAs; Add saves memory only."""
    recipient = "tg:e1_want"
    await test_store.add_custom_want(recipient, "E1 Perspective Book")
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:friend-b",
        sender_display_name="Person B",
        sender_note="the ending wrecked me in the best way",
        source="want_list",
        custom_title="E1 Perspective Book",
    )
    view = await build_whisper_redeem_view(
        test_store, row["whisper_token"], recipient_phone=recipient
    )
    assert view is not None
    assert view.card_kind == WhisperCardKind.ADD_PERSPECTIVE
    assert "already on your Want list" in view.card_text
    assert "Person B" in view.card_text
    assert "Reading Memory" in view.card_text
    row_btns = view.reply_markup["inline_keyboard"][0]
    assert [b["text"] for b in row_btns] == ["Add", "Skip"]
    assert row_btns[0]["callback_data"] == whisper_tbr_callback_data(
        row["whisper_token"]
    )


@pytest.mark.asyncio
async def test_decline_whisper_no_memory_writes(test_store):
    """E1 No: mark redeemed without friend row / want changes."""
    recipient = "tg:e1_no"
    await test_store.add_custom_want(recipient, "E1 Decline Book")
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:friend-c",
        sender_display_name="Person C",
        sender_note="skip this one if you already have it",
        source="want_list",
        custom_title="E1 Decline Book",
    )
    before_friends = await test_store.list_friend_recommendations(recipient)
    result = await decline_whisper(
        test_store, row["whisper_token"], recipient_phone=recipient
    )
    assert result.status == WhisperRedeemStatus.DECLINED
    assert "won't add" in result.confirmation.lower()

    loaded = await get_book_whisper_by_token(test_store, row["whisper_token"])
    assert loaded is not None
    assert loaded["redeemed_at"] is not None

    after_friends = await test_store.list_friend_recommendations(recipient)
    assert len(after_friends) == len(before_friends)

    note = await test_store.get_want_note(
        recipient, custom_title="E1 Decline Book"
    )
    assert not note


@pytest.mark.asyncio
async def test_redeem_yes_on_already_want_appends_friend(test_store):
    """E1 Yes: second friend appends friend_recommendations."""
    recipient = "tg:e1_yes"
    await test_store.add_custom_want(recipient, "E1 Yes Book", want_note="my own note")
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:friend-d",
        sender_display_name="Person D",
        sender_note="start with the audiobook version",
        source="want_list",
        custom_title="E1 Yes Book",
    )
    result = await redeem_whisper(
        test_store, row["whisper_token"], recipient_phone=recipient
    )
    assert result.status == WhisperRedeemStatus.ALREADY_WANT
    friends = await test_store.list_friend_recommendations(recipient)
    assert any(
        "start with the audiobook" in str(f.get("message") or "") for f in friends
    )
    note = await test_store.get_want_note(recipient, custom_title="E1 Yes Book")
    assert note and "my own note" in note
    assert "start with the audiobook" in note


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
    assert "What would you like to do next?" in result.confirmation
    assert "recommend from my backlog" in result.confirmation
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
    assert "reading memory" in result.confirmation.lower()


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
    row_btns = kwargs["reply_markup"]["inline_keyboard"][0]
    assert [b["text"] for b in row_btns] == ["Add", "Skip"]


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
    assert any("What would you like to do next?" in body for body in bodies)
    assert not any("Aurelio thinks" in body for body in bodies)

    loaded = await get_book_whisper_by_token(test_store, row["whisper_token"])
    assert loaded is not None
    assert loaded["redeemed_by_user_id"] == recipient


@pytest.mark.asyncio
async def test_telegram_whisper_already_want_shows_add_skip(test_store):
    from app.telegram_handlers import process_telegram_update

    recipient_chat = 4242
    recipient = f"tg:{recipient_chat}"
    await test_store.add_custom_want(recipient, "Already Wanted Title")
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:222",
        sender_display_name="Sam",
        sender_note="slow burn then pays off hard",
        source="want_list",
        custom_title="Already Wanted Title",
    )

    update = {
        "update_id": 3,
        "message": {
            "chat": {"id": recipient_chat},
            "from": {"id": recipient_chat, "first_name": "You"},
            "text": f"/start whisper_{row['whisper_token']}",
        },
    }

    with patch("app.telegram_handlers.Store", return_value=test_store):
        with patch("app.telegram_handlers.send_message", new_callable=AsyncMock) as mock_send:
            await process_telegram_update(update)

    body = mock_send.call_args.args[1]
    assert "already on your Want list" in body
    assert "Sam" in body
    markup = mock_send.call_args.kwargs["reply_markup"]["inline_keyboard"][0]
    assert [b["text"] for b in markup] == ["Add", "Skip"]


@pytest.mark.asyncio
async def test_redeem_on_read_list_merges_note_only(test_store):
    recipient = "tg:read_mem"
    await test_store.add_custom_read(
        recipient, "Finished Whisper Book", read_note="loved it"
    )
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:friend-r",
        sender_display_name="Ryan",
        sender_note="still think about the ending",
        source="catalog",
        custom_title="Finished Whisper Book",
    )
    result = await redeem_whisper(
        test_store, row["whisper_token"], recipient_phone=recipient
    )
    assert result.status == WhisperRedeemStatus.ON_READ_LIST
    note = await test_store.get_read_note(
        recipient, custom_title="Finished Whisper Book"
    )
    assert note and "loved it" in note
    assert "still think about the ending" in note
    friends = await test_store.list_friend_recommendations(recipient)
    assert any("still think about the ending" in str(f.get("message") or "") for f in friends)
    # Must not also land on want list.
    assert not await test_store.has_want_title(recipient, "Finished Whisper Book", None)


@pytest.mark.asyncio
async def test_telegram_whisper_mem_no_callback(test_store):
    from app.telegram_handlers import process_telegram_update

    recipient_chat = 4343
    recipient = f"tg:{recipient_chat}"
    await test_store.add_custom_want(recipient, "Skip Perspective Title")
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:333",
        sender_display_name="Alex",
        sender_note="optional take you can ignore",
        source="want_list",
        custom_title="Skip Perspective Title",
    )

    update = {
        "update_id": 4,
        "callback_query": {
            "id": "cb_no",
            "data": whisper_mem_no_callback_data(row["whisper_token"]),
            "message": {"chat": {"id": recipient_chat}, "message_id": 101},
        },
    }

    with patch("app.telegram_handlers.Store", return_value=test_store):
        with patch("app.telegram_handlers.answer_callback_query", new_callable=AsyncMock):
            with patch("app.telegram_handlers.edit_message_reply_markup", new_callable=AsyncMock):
                with patch(
                    "app.telegram_handlers.send_message", new_callable=AsyncMock
                ) as mock_send:
                    await process_telegram_update(update)

    assert any("won't add" in call.args[1].lower() for call in mock_send.call_args_list)
    friends = await test_store.list_friend_recommendations(recipient)
    assert not friends
    loaded = await get_book_whisper_by_token(test_store, row["whisper_token"])
    assert loaded is not None and loaded["redeemed_at"] is not None
