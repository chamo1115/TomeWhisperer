"""Note-mentioned finished reads — ingest offer + discuss fallback."""

from __future__ import annotations

import pytest

from app.note_mentioned_reads import (
    extract_finished_title_mentions,
    format_note_mention_offer,
    parse_note_mention_callback,
)


def test_extract_loved_title_from_want_note():
    note = "I want to read it because I loved The Da Vinci Code"
    assert extract_finished_title_mentions(note) == ["The Da Vinci Code"]


def test_extract_sophie_from_solitaire_style_note():
    note = "Loved Sophie's world so I hope to replicate an experience by the same author"
    mentions = extract_finished_title_mentions(note)
    assert len(mentions) == 1
    assert "sophie" in mentions[0].lower()


def test_davinci_glued_normalizes():
    mentions = extract_finished_title_mentions("because I loved The DaVinci Code")
    assert mentions
    assert "da vinci" in mentions[0].lower()


def test_parse_note_mention_callback():
    assert parse_note_mention_callback("nmr:y:968") == ("y", 968)
    assert parse_note_mention_callback("nmr:n:12") == ("n", 12)
    assert parse_note_mention_callback("bc:like:i1") is None


@pytest.mark.asyncio
async def test_resolve_unlogged_davinci_offer(test_store):
    from app.note_mentioned_reads import offer_for_note, resolve_unlogged_finished_mentions

    phone = "+15559999601"
    await test_store.get_or_create_user(phone)
    note = "I want to read it because I loved The Da Vinci Code"
    books = await resolve_unlogged_finished_mentions(
        test_store,
        phone,
        note,
        exclude_titles=["Angels and Demons"],
    )
    # Catalog may or may not have Dan Brown in the tiny test DB — only assert shape
    # when a match exists; always assert extraction path is non-empty attempt.
    assert extract_finished_title_mentions(note)
    footer, kb, book = await offer_for_note(
        test_store, phone, note, exclude_title="Angels and Demons"
    )
    if books:
        assert footer is not None
        assert "finished list" in footer.lower() or "noticed" in footer.lower()
        assert kb is not None
        assert "inline_keyboard" in kb
        assert book is not None
        assert "Da Vinci" in (book.get("title") or "") or "Vinci" in (
            book.get("title") or ""
        )
    else:
        assert footer is None


@pytest.mark.asyncio
async def test_offer_skips_when_already_on_read_list(test_store):
    from app.note_mentioned_reads import offer_for_note

    phone = "+15559999602"
    await test_store.get_or_create_user(phone)
    # Seed a finished read that matches the note mention if catalog has it.
    await test_store.add_custom_read(phone, "The Da Vinci Code", "Dan Brown")
    footer, kb, book = await offer_for_note(
        test_store,
        phone,
        "because I loved The Da Vinci Code",
        exclude_title="Angels & Demons",
    )
    assert footer is None
    assert kb is None
    assert book is None


def test_format_offer_copy():
    text = format_note_mention_offer(
        {"title": "The Da Vinci Code", "author": "Dan Brown"}
    )
    assert "Da Vinci Code" in text
    assert "Dan Brown" in text


@pytest.mark.asyncio
async def test_declined_note_mention_suppresses_reoffer(test_store):
    from app.note_mentioned_reads import (
        offer_for_note,
        remember_declined_note_mention,
        resolve_unlogged_finished_mentions,
    )

    phone = "+15559999603"
    await test_store.get_or_create_user(phone)
    note = "I loved The Da Vinci Code"
    books = await resolve_unlogged_finished_mentions(test_store, phone, note)
    if not books:
        pytest.skip("Da Vinci Code not in test catalog")
    bid = int(books[0]["id"])
    await remember_declined_note_mention(test_store, phone, bid)
    again = await resolve_unlogged_finished_mentions(test_store, phone, note)
    assert all(int(b["id"]) != bid for b in again)
    footer, kb, book = await offer_for_note(test_store, phone, note)
    assert footer is None
    assert kb is None
    assert book is None
