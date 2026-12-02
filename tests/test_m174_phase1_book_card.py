"""M1.74 Phase 1 — book card renderer (caption, short why, actions, covers)."""

from __future__ import annotations

import pytest

from app.book_card import (
    BookCardRef,
    book_card_callback_data,
    book_card_more_keyboard,
    build_book_card,
    build_short_why,
    parse_book_card_callback,
    send_book_card,
)
from app.covers import openlibrary_cover_url, resolve_cover_url


def test_anathem_multi_friend_short_why():
    row = {
        "id": 101,
        "title": "Anathem",
        "author": "Neal Stephenson",
        "want_note": "denseness + last year",
        "added_at": "2025-11-01T00:00:00+00:00",
        "isbn13": "9780061696725",
        "genres": "science fiction, philosophy",
    }
    friends = [
        {"sender_name": "Maya", "message": "denseness"},
        {"sender_name": "Jordan", "message": "try this"},
        {"sender_name": "Priya", "message": "last year"},
    ]
    card = build_book_card(row, friends=friends)
    assert card.status == "want"
    assert card.status_label == "Want to read"
    # M1.74.9: teaser is catalog genres, not friend memory.
    assert "science fiction" in card.short_why.casefold()
    assert "Maya" not in card.short_why
    assert "<b>Anathem</b>" in card.caption_html
    assert "by Neal Stephenson" in card.caption_html
    assert "Memory" in str(card.reply_markup)
    assert "Will I like this?" in str(card.reply_markup)
    assert "Find" in str(card.reply_markup)
    assert "More" in str(card.reply_markup)
    assert card.has_cover
    assert "isbn/9780061696725" in (card.cover_url or "")


def test_klara_elena_friend_teaser():
    row = {
        "id": 202,
        "title": "Klara and the Sun",
        "author": "Kazuo Ishiguro",
        "want_note": "",
        "added_at": "2026-01-15T00:00:00+00:00",
        "isbn13": "9780593318171",
        "description": "A quiet yet profound look at what it means to love.",
    }
    friends = [
        {
            "sender_name": "Elena",
            "message": "quiet yet profound look at what it means to love",
        }
    ]
    why = build_short_why(row, friends=friends)
    assert "quiet yet profound" in why.casefold()
    assert "Elena" not in why
    card = build_book_card(row, friends=friends)
    assert "Klara and the Sun" in card.caption_plain
    assert "Elena recommended this to you." not in card.caption_plain
    # Must not dump full Synthesis essay onto the card.
    assert "Artificial Friend" not in card.short_why


def test_circe_finished_with_note():
    row = {
        "id": 303,
        "title": "Circe",
        "author": "Madeline Miller",
        "read_note": "Finished after Lex Fridman mentioned it",
        "finished_at": "2025-06-01T00:00:00+00:00",
        "isbn13": "9780316556347",
        "genres": "mythology, literary fiction",
    }
    card = build_book_card(row)
    assert card.status == "read"
    assert card.status_label == "Finished"
    assert "mythology" in card.short_why.casefold()
    assert "Lex" not in card.short_why
    assert "Status: Finished" in card.caption_plain
    assert "What I thought" in str(card.reply_markup)


def test_humanized_want_note_teaser():
    row = {
        "id": 505,
        "title": "Atomic Habits",
        "author": "James Clear",
        "want_note": "start before Monday",
        "added_at": "2026-03-01T00:00:00+00:00",
    }
    why = build_short_why(row, friends=[])
    # M1.74.9: no memory teaser — status fallback when no catalog genres/blurb.
    assert why == "On your want list"


def test_educated_empty_honest_short_why():
    row = {
        "id": 404,
        "title": "Educated",
        "author": "Tara Westover",
        "want_note": None,
        "added_at": "2026-02-01T00:00:00+00:00",
        # No ISBN → cover miss
    }
    card = build_book_card(row, friends=[])
    assert card.short_why == "On your want list"
    assert card.cover_url is None
    assert card.has_cover is False
    assert "Educated by Tara Westover — cover image" in card.caption_plain
    assert "Educated by Tara Westover — cover image" in card.caption_html


def test_cover_miss_and_stored_url():
    assert openlibrary_cover_url(isbn13=None, olid=None) is None
    assert resolve_cover_url({"title": "Ghost"}) is None
    by_id = openlibrary_cover_url(cover_id=10313767, size="M")
    assert by_id and "/b/id/10313767-M.jpg" in by_id
    url = openlibrary_cover_url(isbn13="978-0-307-95152-6", size="M")
    assert url is not None
    assert "isbn/9780307951526" in url
    assert "default=false" in url
    stored = resolve_cover_url(
        {"isbn13": "9780000000000", "cover_url": "https://example.com/cover.jpg"}
    )
    assert stored == "https://example.com/cover.jpg"


def test_callback_roundtrip_and_byte_budget():
    ref = BookCardRef(kind="id", book_id=12345)
    data = book_card_callback_data("why", ref)
    assert data == "bc:why:i12345"
    assert len(data.encode("utf-8")) <= 64
    parsed = parse_book_card_callback(data)
    assert parsed == ("why", ref)
    assert parse_book_card_callback("pi:import") is None


def test_more_menu_includes_discuss_and_tbr_like():
    ref = BookCardRef(kind="id", book_id=1)
    want_kb = book_card_more_keyboard(ref, status="want")
    blob = str(want_kb)
    assert "Discuss" in blob
    assert "Whisper" in blob
    # M1.74.9: like/who/notes moved off More (like is primary; Memory owns who/notes).
    assert "Why I'd like this" not in blob
    assert "Who recommended" not in blob
    assert "Notes" not in blob
    assert "« Back" in blob
    read_kb = book_card_more_keyboard(ref, status="read")
    assert "Discuss" in str(read_kb)


@pytest.mark.asyncio
async def test_send_book_card_falls_back_when_photo_fails():
    row = {
        "id": 1,
        "title": "Anathem",
        "author": "Neal Stephenson",
        "want_note": "math monastery",
        "added_at": "2026-01-01T00:00:00+00:00",
        "isbn13": "9780061696725",
    }
    card = build_book_card(row)
    assert card.cover_url

    async def boom(*_a, **_k):
        raise RuntimeError("404 cover")

    calls: list[dict] = []

    async def fake_send_message(chat_id, text, **kwargs):
        calls.append({"chat_id": chat_id, "text": text, "kwargs": kwargs})
        return {"message_id": 9}

    result = await send_book_card(
        42,
        card,
        send_photo_fn=boom,
        send_message_fn=fake_send_message,
    )
    assert result["message_id"] == 9
    assert len(calls) == 1  # card only — no jobs-bar placeholder message
    assert calls[0]["chat_id"] == 42
    assert "<b>Anathem</b>" in calls[0]["text"]
    assert "Anathem by Neal Stephenson — cover image" in calls[0]["text"]
    assert calls[0]["kwargs"].get("parse_mode") == "HTML"
    assert calls[0]["kwargs"].get("reply_markup") == card.reply_markup


@pytest.mark.asyncio
async def test_send_book_card_uses_photo_when_available():
    row = {
        "id": 2,
        "title": "Klara and the Sun",
        "author": "Kazuo Ishiguro",
        "want_note": None,
        "added_at": "2026-01-01T00:00:00+00:00",
        "isbn13": "9780593318171",
    }
    card = build_book_card(row, friends=[{"sender_name": "Elena"}])
    calls: list[tuple] = []
    extra_msgs: list[dict] = []

    async def fake_photo(chat_id, photo, **kwargs):
        calls.append((chat_id, photo, kwargs))
        return {"message_id": 3}

    async def fake_msg(chat_id, text, **kwargs):
        extra_msgs.append({"chat_id": chat_id, "text": text, "kwargs": kwargs})
        return {"message_id": 4}

    result = await send_book_card(
        7,
        card,
        send_photo_fn=fake_photo,
        send_message_fn=fake_msg,
    )
    assert result["message_id"] == 3
    assert calls[0][0] == 7
    assert "isbn/" in calls[0][1]
    assert calls[0][2]["parse_mode"] == "HTML"
    assert extra_msgs == []  # no placeholder "." / "·" after the card
