"""Tests for optional note after Add-books title ingest."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.pending_title_note import (
    format_title_note_prompt,
    looks_like_title_note_skip,
    set_pending_title_note,
    get_pending_title_note,
    clear_pending_title_note,
)


def test_title_note_prompt_copy():
    text = format_title_note_prompt("Angels and Demons", destination="want")
    assert "Angels and Demons" in text
    assert "skip" in text.lower()
    assert "note" in text.lower()
    assert "Saved" in text  # single collapsed confirm + note ask


def test_skip_phrases():
    assert looks_like_title_note_skip("skip")
    assert looks_like_title_note_skip("No")
    assert looks_like_title_note_skip("without a note")
    assert not looks_like_title_note_skip("I loved The Da Vinci Code")


@pytest.mark.asyncio
async def test_pending_title_note_roundtrip(test_store):
    phone = "+15559999701"
    await test_store.get_or_create_user(phone)
    await set_pending_title_note(
        test_store,
        phone,
        title="Angels and Demons",
        destination="want",
        author="Dan Brown",
        book_id=42,
    )
    pending = await get_pending_title_note(test_store, phone)
    assert pending is not None
    assert pending["title"] == "Angels and Demons"
    assert pending["book_id"] == 42
    await clear_pending_title_note(test_store, phone)
    assert await get_pending_title_note(test_store, phone) is None


@pytest.mark.asyncio
async def test_title_note_handler_saves_note_and_offers(test_store):
    phone = "+15559999702"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(
        phone,
        "Angels and Demons",
        "Dan Brown",
    )
    await set_pending_title_note(
        test_store,
        phone,
        title="Angels and Demons",
        destination="want",
        author="Dan Brown",
    )

    with (
        patch(
            "app.telegram_handlers.Store",
            return_value=test_store,
        ),
        patch(
            "app.telegram_handlers._send_telegram_formatted",
            new_callable=AsyncMock,
        ) as mock_send,
        patch(
            "app.telegram_handlers.send_message",
            new_callable=AsyncMock,
        ),
        patch(
            "app.telegram_handlers._send_shelf_book_card_for_row",
            new_callable=AsyncMock,
            return_value=True,
        ) as mock_card,
        patch(
            "app.note_mentioned_reads.offer_for_note",
            new_callable=AsyncMock,
            return_value=(
                "Would you like me to add *The Da Vinci Code* by Dan Brown?",
                {"inline_keyboard": [[{"text": "Yes"}]]},
                {"id": 1, "title": "The Da Vinci Code"},
            ),
        ),
    ):
        from app.telegram_handlers import _handle_pending_title_note_text
        from app.pending_title_note import pop_deferred_shelf_card

        handled = await _handle_pending_title_note_text(
            99,
            phone,
            "I want to read it because I loved The Da Vinci Code",
        )

    assert handled is True
    assert await get_pending_title_note(test_store, phone) is None
    want = await test_store.get_want_list(phone)
    row = next(r for r in want if "Angels" in (r.get("title") or ""))
    assert "Da Vinci" in (row.get("want_note") or "")
    mock_send.assert_awaited()
    sent = mock_send.await_args.args[1]
    assert "note" in sent.lower() or "Da Vinci" in sent
    # Card deferred until Yes/No on the finished-mention offer.
    mock_card.assert_not_awaited()
    deferred = await pop_deferred_shelf_card(test_store, phone)
    assert deferred is not None
    assert "Angels" in deferred["title"]


@pytest.mark.asyncio
async def test_title_note_without_offer_sends_card(test_store):
    phone = "+15559999703"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(phone, "The Lost Symbol", "Dan Brown")
    await set_pending_title_note(
        test_store,
        phone,
        title="The Lost Symbol",
        destination="want",
        author="Dan Brown",
    )

    with (
        patch("app.telegram_handlers.Store", return_value=test_store),
        patch(
            "app.telegram_handlers._send_telegram_formatted",
            new_callable=AsyncMock,
        ),
        patch("app.telegram_handlers.send_message", new_callable=AsyncMock),
        patch(
            "app.telegram_handlers._send_shelf_book_card_for_row",
            new_callable=AsyncMock,
            return_value=True,
        ) as mock_card,
        patch(
            "app.note_mentioned_reads.offer_for_note",
            new_callable=AsyncMock,
            return_value=(None, None, None),
        ),
    ):
        from app.telegram_handlers import _handle_pending_title_note_text

        handled = await _handle_pending_title_note_text(
            99, phone, "airport thriller for a flight"
        )

    assert handled is True
    mock_card.assert_awaited()


@pytest.mark.asyncio
async def test_note_mention_no_sends_deferred_card(test_store):
    phone = "+15559999704"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(phone, "Digital Fortress", "Dan Brown")
    from app.pending_title_note import set_deferred_shelf_card

    await set_deferred_shelf_card(
        test_store,
        phone,
        title="Digital Fortress",
        destination="want",
        author="Dan Brown",
    )

    callback = {
        "id": "cb1",
        "message": {
            "message_id": 10,
            "chat": {"id": 5988752925},
        },
    }
    with (
        patch("app.telegram_handlers.Store", return_value=test_store),
        patch(
            "app.telegram_handlers.user_id_from_chat",
            return_value=phone,
        ),
        patch(
            "app.telegram_handlers.answer_callback_query",
            new_callable=AsyncMock,
        ),
        patch(
            "app.telegram_handlers.edit_message_reply_markup",
            new_callable=AsyncMock,
        ),
        patch(
            "app.telegram_handlers._send_telegram_formatted",
            new_callable=AsyncMock,
        ) as mock_send,
        patch(
            "app.telegram_handlers._send_shelf_book_card_for_row",
            new_callable=AsyncMock,
            return_value=True,
        ) as mock_card,
    ):
        from app.telegram_handlers import _handle_note_mention_callback
        from app.pending_title_note import pop_deferred_shelf_card

        await _handle_note_mention_callback(callback, "n", 999)

    mock_send.assert_awaited()
    assert "won't log" in mock_send.await_args.args[1].lower()
    mock_card.assert_awaited()
    assert await pop_deferred_shelf_card(test_store, phone) is None
    from app.note_mentioned_reads import get_declined_note_mention_ids

    assert 999 in await get_declined_note_mention_ids(test_store, phone)


@pytest.mark.asyncio
async def test_active_title_capture_wins_over_stale_pending_note(test_store):
    """Regression: stale pending_title_note must not eat the next title capture."""
    phone = "+15559999705"
    await test_store.get_or_create_user(phone)
    from app.moment_nav import set_pending_capture
    from app.pending_title_note import get_pending_title_note, set_pending_title_note

    await set_pending_title_note(
        test_store,
        phone,
        title="Im in between Anathem",
        destination="want",
    )
    await set_pending_capture(test_store, phone, destination="want", mode="title")

    with (
        patch("app.telegram_handlers.Store", return_value=test_store),
        patch(
            "app.telegram_handlers._deliver_agent_reply",
            new_callable=AsyncMock,
            return_value="ok",
        ) as mock_agent,
        patch(
            "app.telegram_handlers._send_telegram_formatted",
            new_callable=AsyncMock,
        ) as mock_send,
        patch(
            "app.telegram_handlers.send_message",
            new_callable=AsyncMock,
        ),
    ):
        from app.telegram_handlers import _handle_pending_capture_text

        # Simulate routing: capture runs while note wait is also set.
        handled = await _handle_pending_capture_text(99, phone, "The Partner")

    assert handled is True
    mock_agent.assert_awaited()
    assert "The Partner" in mock_agent.await_args.args[1]
    # Capture path sets a fresh pending note for The Partner (after silent add).
    # Stale "Im in between Anathem" must not remain as the active wait if capture
    # replaced it — after title capture, pending is The Partner.
    pending = await get_pending_title_note(test_store, phone)
    assert pending is not None
    assert "Partner" in pending["title"]
    assert "between" not in pending["title"].lower()
    mock_send.assert_awaited()
    assert "Partner" in mock_send.await_args.args[1]


@pytest.mark.asyncio
async def test_non_book_title_capture_is_consumed_not_ingested(test_store):
    """'Im in between…' during title capture must not fall through to add_want."""
    phone = "+15559999707"
    await test_store.get_or_create_user(phone)
    from app.moment_nav import get_pending_capture, set_pending_capture

    await set_pending_capture(test_store, phone, destination="want", mode="title")

    with (
        patch("app.telegram_handlers.Store", return_value=test_store),
        patch(
            "app.telegram_handlers._deliver_agent_reply",
            new_callable=AsyncMock,
        ) as mock_agent,
        patch(
            "app.telegram_handlers._send_telegram_formatted",
            new_callable=AsyncMock,
        ) as mock_send,
    ):
        from app.telegram_handlers import _handle_pending_capture_text

        handled = await _handle_pending_capture_text(
            99, phone, "Im in between Anathem"
        )

    assert handled is True
    mock_agent.assert_not_awaited()
    mock_send.assert_awaited()
    assert "doesn't look like a book title" in mock_send.await_args.args[1].lower()
    assert await get_pending_capture(test_store, phone) is None


@pytest.mark.asyncio
async def test_orphan_pending_title_note_does_not_steal_message(test_store):
    phone = "+15559999706"
    await test_store.get_or_create_user(phone)
    from app.pending_title_note import get_pending_title_note, set_pending_title_note

    await set_pending_title_note(
        test_store,
        phone,
        title="Im in between Anathem",
        destination="want",
    )
    # Book was deleted from shelf — resolve returns None.
    with patch("app.telegram_handlers.Store", return_value=test_store):
        from app.telegram_handlers import _handle_pending_title_note_text

        handled = await _handle_pending_title_note_text(99, phone, "The Partner")

    assert handled is False
    assert await get_pending_title_note(test_store, phone) is None
