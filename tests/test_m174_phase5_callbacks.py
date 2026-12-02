"""M1.74 Phase 5 — Why / Find / More callback wiring."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.book_card import (
    BookCardRef,
    book_card_callback_data,
    book_card_more_keyboard,
    book_card_remove_confirm_keyboard,
    book_card_status_keyboard,
    parse_book_card_callback,
)
from app.book_card_actions import (
    filter_notes_timeline_events,
    find_reply_for_row,
    format_notes_timeline_html,
    like_utterance,
    whisper_target_from_row,
    why_utterance,
)
from app.discuss_utils import classify_discuss_intent, looks_like_justify_prior_pick


def test_phase5_callback_roundtrips():
    ref = BookCardRef(kind="id", book_id=99)
    for action in (
        "why",
        "find",
        "more",
        "back",
        "notes",
        "who",
        "discuss",
        "whisper",
        "like",
        "status",
        "stW",
        "stR",
        "remove",
        "rmok",
        "rmno",
    ):
        data = book_card_callback_data(action, ref)  # type: ignore[arg-type]
        assert len(data.encode("utf-8")) <= 64
        assert parse_book_card_callback(data) == (action, ref)


def test_more_menu_has_back_and_status_remove_keyboards():
    ref = BookCardRef(kind="id", book_id=1)
    more = str(book_card_more_keyboard(ref, status="want"))
    assert "« Back" in more
    assert "Why I'd like this" not in more
    assert "Discuss" in more
    status_kb = str(book_card_status_keyboard(ref, status="want"))
    assert "Mark as Finished" in status_kb
    assert "Put on Want" not in status_kb
    remove_kb = str(book_card_remove_confirm_keyboard(ref))
    assert "Yes, remove" in remove_kb
    assert "Cancel" in remove_kb


def test_utterances_and_find_reply():
    assert 'why did I save "Anathem"?' == why_utterance("Anathem")
    like = like_utterance("Klara and the Sun")
    assert like == "Why do you think I'll like Klara and the Sun?"
    assert looks_like_justify_prior_pick(like)
    assert classify_discuss_intent(like) == "justify_prior"
    # Natural NL (same as button) must not fall into memory Synthesis.
    nl = "Why do you think I'll like Anathem?"
    assert looks_like_justify_prior_pick(nl)
    assert classify_discuss_intent(nl) == "justify_prior"
    row = {
        "id": 1,
        "title": "Anathem",
        "author": "Neal Stephenson",
        "isbn13": "9780061696725",
    }
    reply = find_reply_for_row(row)
    assert "Anathem" in reply
    assert "Libby" in reply or "Amazon" in reply
    target = whisper_target_from_row(row)
    assert target.book_id == 1
    assert target.display_title == "Anathem"


def test_notes_timeline_formatter():
    row = {
        "id": 7,
        "title": "Circe",
        "author": "Madeline Miller",
        "read_note": "Loved the ending",
        "finished_at": "2025-06-01T00:00:00+00:00",
    }
    events = [
        {
            "id": 1,
            "event_type": "added_to_tbr",
            "event_text": "try this",
            "created_at": "2025-01-02T12:00:00+00:00",
            "metadata": {},
        },
        {
            "id": 2,
            "event_type": "recommended_by_friend",
            "event_text": "try this",
            "created_at": "2025-02-03T12:00:00+00:00",
            "metadata": {"sender_name": "Elena"},
        },
        {
            "id": 3,
            "event_type": "added_to_tbr",
            "event_text": "",
            "created_at": "2025-03-01T12:00:00+00:00",
            "metadata": {},
        },
    ]
    filtered = filter_notes_timeline_events(events, current_note="Loved the ending")
    types = [e["event_type"] for e in filtered]
    assert types == ["added_to_tbr", "recommended_by_friend"]
    assert (filtered[0].get("event_text") or "") == ""  # deduped body, date kept
    html = format_notes_timeline_html(row, events, status="read")
    assert "Notes — Circe" in html
    assert "Loved the ending" in html
    assert "Elena" in html
    assert "2025-01-02" in html  # first TBR date
    assert html.count("Added to TBR") == 1


@pytest.mark.asyncio
async def test_why_callback_delivers_agent_utterance(test_store):
    phone = "tg:5988752925"
    await test_store.get_or_create_user(phone)
    # Use a custom want so resolve_card_ref can find it without catalog seed.
    await test_store.add_custom_want(phone, "Phase5 Why Book", "Author A", want_note="mood")
    from app.book_card import custom_card_key
    from app.telegram_handlers import _handle_book_card_action_callback

    ref = __import__("app.book_card", fromlist=["BookCardRef"]).BookCardRef(
        kind="custom",
        custom_key=custom_card_key("Phase5 Why Book", "Author A"),
    )
    callback = {
        "id": "cb1",
        "message": {
            "message_id": 10,
            "chat": {"id": 5988752925},
            "text": "card",
        },
        "data": book_card_callback_data("why", ref),
    }
    with (
        patch(
            "app.telegram_handlers.answer_callback_query",
            new_callable=AsyncMock,
        ) as ack,
        patch(
            "app.telegram_handlers._deliver_memory_card_reply",
            new_callable=AsyncMock,
        ) as deliver,
    ):
        await _handle_book_card_action_callback(callback, "why", ref)
    ack.assert_awaited()
    deliver.assert_awaited_once()
    assert deliver.await_args.args[4] == "Phase5 Why Book"


@pytest.mark.asyncio
async def test_more_callback_edits_keyboard(test_store):
    phone = "tg:5988752925"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(phone, "Phase5 More Book", "Author B")
    from app.book_card import custom_card_key
    from app.telegram_handlers import _handle_book_card_action_callback

    ref = __import__("app.book_card", fromlist=["BookCardRef"]).BookCardRef(
        kind="custom",
        custom_key=custom_card_key("Phase5 More Book", "Author B"),
    )
    callback = {
        "id": "cb2",
        "message": {
            "message_id": 11,
            "chat": {"id": 5988752925},
            "text": "card",
        },
        "data": book_card_callback_data("more", ref),
    }
    with (
        patch(
            "app.telegram_handlers.answer_callback_query",
            new_callable=AsyncMock,
        ),
        patch(
            "app.telegram_handlers.edit_message_reply_markup",
            new_callable=AsyncMock,
        ) as edit_kb,
    ):
        await _handle_book_card_action_callback(callback, "more", ref)
    edit_kb.assert_awaited_once()
    markup = edit_kb.await_args.kwargs.get("reply_markup") or edit_kb.await_args.args[2]
    blob = str(markup)
    assert "Notes" not in blob
    assert "Whisper" in blob
    assert "« Back" in blob
