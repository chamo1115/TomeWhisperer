"""M1.696 Phase 3b — hybrid whisper delivery (warm + cold)."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from app.book_whispers import create_book_whisper
from app.whisper_delivery import (
    ColdDeliveryKind,
    WhisperDeliveryPath,
    build_whisper_cold_dm_url,
    build_whisper_share_url,
    deliver_whisper,
    recipient_uses_bot,
    render_whisper_card_text,
    resolve_friend_username,
    whisper_deep_link,
    whisper_share_preview_text,
)

pytestmark = pytest.mark.usefixtures("bind_stores")


def test_whisper_deep_link():
    link = whisper_deep_link("abc123")
    assert link == "https://t.me/TomeWhispererBot?start=whisper_abc123"


def test_whisper_share_url_encodes_preview_and_deep_link():
    whisper = {
        "whisper_token": "tok_xyz",
        "sender_display_name": "Alex",
        "sender_note": "you will love the nested stories here",
    }
    url = build_whisper_share_url(whisper, title="Hyperion", author="Dan Simmons")
    assert "t.me/share/url" in url
    assert "whisper_tok_xyz" in url
    assert "Alex" in url
    assert "Hyperion" in url


def test_friend_display_name_from_shared_user():
    from app.whisper_delivery import friend_display_name_from_shared_user, pick_shared_user

    assert friend_display_name_from_shared_user({"first_name": "Simon"}) == "Simon"
    assert (
        friend_display_name_from_shared_user({"first_name": "Simon", "last_name": "Lee"})
        == "Simon Lee"
    )
    assert friend_display_name_from_shared_user({"username": "simonreads"}) == "simonreads"
    assert friend_display_name_from_shared_user({}) == "your friend"

    merged = pick_shared_user(
        {
            "users": [{"user_id": 123}],
            "user_ids": [123],
        },
        {"user_id": 123, "first_name": "Fabio"},
    )
    assert friend_display_name_from_shared_user(merged) == "Fabio"


def test_whisper_share_preview_text():
    whisper = {
        "sender_display_name": "Alex",
        "sender_note": "mind blowing sci fi epic",
    }
    text = whisper_share_preview_text(whisper, title="Dune", author="Frank Herbert")
    assert "Alex thinks you'll love Dune by Frank Herbert." in text
    assert "Note: mind blowing sci fi epic" in text
    assert " — " not in text


def test_whisper_share_preview_text_custom_sender():
    whisper = {"sender_display_name": "A friend", "sender_note": "great"}
    text = whisper_share_preview_text(
        whisper, title="Dune", author=None, sender_name="Aurelio"
    )
    assert text.startswith("Aurelio thinks you'll love Dune.")


def test_render_whisper_card_text():
    whisper = {
        "sender_display_name": "Alex",
        "sender_note": "the spice must flow",
    }
    card = render_whisper_card_text(whisper, title="Dune", author="Frank Herbert")
    assert "Alex" in card
    assert "Dune" in card
    assert "Frank Herbert" in card
    assert "Note: _the spice must flow_" in card
    assert "Add to TBR" in card


@pytest.mark.asyncio
async def test_recipient_uses_bot(test_store):
    assert not await recipient_uses_bot(test_store, "tg:999")
    async with test_store.connection() as conn:
        await conn.execute("INSERT INTO users (phone) VALUES (?)", ("tg:999",))
        await conn.commit()
    assert await recipient_uses_bot(test_store, "tg:999")


@pytest.mark.asyncio
async def test_deliver_whisper_warm_path(test_store):
    from unittest.mock import patch

    async with test_store.connection() as conn:
        await conn.execute("INSERT INTO users (phone) VALUES (?)", ("tg:222",))
        await conn.commit()

    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:111",
        sender_display_name="Sender",
        sender_note="you will love this book today",
        source="want_list",
        custom_title="Dune",
        custom_author="Frank Herbert",
    )
    row = await test_store.update_book_whisper_recipient(row["whisper_token"], "tg:222")
    assert row is not None

    mock_send = AsyncMock(return_value={"message_id": 1})
    with patch(
        "app.whisper_inbox.refresh_whisper_inbox_pin", new_callable=AsyncMock
    ):
        result = await deliver_whisper(
            test_store, row, recipient_first_name="Jordan", send_fn=mock_send
        )

    assert result.path == WhisperDeliveryPath.WARM
    assert result.cold_share_url is None
    assert "Jordan" in result.sender_message
    mock_send.assert_called_once()
    args, kwargs = mock_send.call_args
    assert args[0] == 222
    # Short ping — not the full redeem card.
    assert "Sender" in args[1]
    assert "Dune" not in args[1]
    assert kwargs.get("parse_mode") == "HTML"
    assert kwargs["reply_markup"]["inline_keyboard"][0][0]["callback_data"] == "wi:open"


def test_build_whisper_cold_dm_url():
    whisper = {
        "whisper_token": "tok_xyz",
        "sender_display_name": "Alex",
        "sender_note": "great read",
    }
    url = build_whisper_cold_dm_url("johnscott", whisper, title="Dune", author="Frank Herbert")
    assert url.startswith("https://t.me/johnscott?text=")
    assert "whisper_tok_xyz" in url
    assert "Alex" in url


@pytest.mark.asyncio
async def test_resolve_friend_username_from_payload():
    assert await resolve_friend_username({"username": "simonreads"}, tg_user_id=1) == "simonreads"
    assert await resolve_friend_username({"first_name": "Simon"}, tg_user_id=None) is None


@pytest.mark.asyncio
async def test_resolve_whisper_sender_from_profile(test_store):
    phone = "tg:111"
    await test_store.get_or_create_user(phone)
    await test_store.update_profile(
        phone,
        {"telegram_first_name": "Aurelio", "display_name": "Aurelio"},
    )
    row = await create_book_whisper(
        test_store,
        sender_user_id=phone,
        sender_display_name="A friend",
        sender_note="you will love this book today",
        source="want_list",
        custom_title="Hyperion",
    )
    from app.whisper_delivery import resolve_whisper_sender_display_name

    assert await resolve_whisper_sender_display_name(test_store, row) == "Aurelio"


@pytest.mark.asyncio
async def test_deliver_whisper_cold_path_dm_link_when_username(test_store):
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:111",
        sender_display_name="Sender",
        sender_note="you will love this book today",
        source="want_list",
        custom_title="Hyperion",
    )
    row = await test_store.update_book_whisper_recipient(row["whisper_token"], "tg:333")
    assert row is not None

    result = await deliver_whisper(
        test_store,
        row,
        recipient_first_name="John",
        picked_user={"username": "johnscott", "first_name": "John"},
    )

    assert result.path == WhisperDeliveryPath.COLD
    assert result.cold_delivery_kind == ColdDeliveryKind.DM_LINK
    assert result.cold_dm_url is not None
    assert "johnscott" in result.cold_dm_url
    assert "Send to John" in result.sender_message or "John" in result.sender_message


@pytest.mark.asyncio
async def test_deliver_whisper_cold_path_unknown_recipient(test_store):
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:111",
        sender_display_name="Sender",
        sender_note="you will love this book today",
        source="want_list",
        custom_title="Hyperion",
    )
    row = await test_store.update_book_whisper_recipient(row["whisper_token"], "tg:333")
    assert row is not None

    mock_send = AsyncMock()
    result = await deliver_whisper(test_store, row, recipient_first_name="Sam", send_fn=mock_send)

    assert result.path == WhisperDeliveryPath.COLD
    assert result.cold_delivery_kind == ColdDeliveryKind.SHARE_SHEET
    assert result.cold_share_url is not None
    assert "t.me/share/url" in result.cold_share_url
    assert result.cold_dm_url is None
    assert "Sam" in result.sender_message
    assert "Share whisper" in result.sender_message
    mock_send.assert_not_called()


@pytest.mark.asyncio
async def test_deliver_whisper_requires_recipient(test_store):
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:111",
        sender_display_name="Sender",
        sender_note="you will love this book today",
        source="want_list",
        custom_title="Hyperion",
    )
    with pytest.raises(ValueError, match="recipient_tg_user_id"):
        await deliver_whisper(test_store, row)
