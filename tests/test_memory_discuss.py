"""Phase 3 — memory-aware discuss routing and context."""

from __future__ import annotations

import pytest

from app.discuss_utils import classify_discuss_intent, resolve_discuss_books
from app.memory_retrieve import (
    extract_compare_backlog_segment,
    looks_like_compare_backlog_query,
    resolve_compare_backlog_rows,
)
from app.multi_book_log import BatchReadEntry, batch_log_reads
from app.reading_events import EVENT_ABANDONED

pytestmark = pytest.mark.usefixtures("bind_stores")

PHONE = "+15559999501"


def test_classify_discuss_intent_memory_query():
    assert classify_discuss_intent("Why did I save River of Doubt?") == "memory_query"
    assert classify_discuss_intent("why did I even start it?") == "memory_query"
    assert classify_discuss_intent("Why did I stop reading Angela's Ashes?") == "memory_query"


def test_classify_discuss_intent_compare_bare_titles():
    assert classify_discuss_intent("Compare East of Eden to Material World") == "compare_backlog"


def test_extract_compare_bare_to_segment():
    assert extract_compare_backlog_segment("Compare East of Eden to Material World") == (
        "East of Eden to Material World"
    )


def test_split_compare_title_segments_to():
    from app.memory_retrieve import split_compare_title_segments

    assert split_compare_title_segments("East of Eden to Material World") == [
        "East of Eden",
        "Material World",
    ]


def test_classify_discuss_intent_compare_backlog():
    msg = "Compare East of Eden and Brothers Karamazov from my want list"
    assert classify_discuss_intent(msg) == "compare_backlog"


def test_classify_discuss_intent_last_rec_ordinal():
    assert classify_discuss_intent("Tell me more about #1") == "last_rec"


def test_extract_compare_backlog_segment():
    msg = "Compare East of Eden and Brothers Karamazov from my want list"
    assert extract_compare_backlog_segment(msg) == "East of Eden and Brothers Karamazov"


@pytest.mark.asyncio
async def test_resolve_compare_backlog_rows(test_store):
    phone = PHONE
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(phone, "East of Eden", "John Steinbeck", want_note="American epic")
    await test_store.add_custom_want(
        phone, "Brothers Karamazov", "Dostoyevsky", want_note="Heavy philosophy"
    )

    rows = await resolve_compare_backlog_rows(
        test_store,
        phone,
        "Compare East of Eden and Brothers Karamazov from my want list",
    )
    assert len(rows) == 2
    titles = {r["title"] for r in rows}
    assert "East of Eden" in titles
    assert "Brothers Karamazov" in titles


@pytest.mark.asyncio
async def test_resolve_discuss_compare_returns_two_books(test_store):
    phone = PHONE
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(phone, "East of Eden", want_note="American epic")
    await test_store.add_custom_want(phone, "Brothers Karamazov", want_note="Heavy philosophy")

    books = await resolve_discuss_books(
        test_store,
        phone,
        "Compare East of Eden and Brothers Karamazov from my want list",
        last_rec_books=[{"id": 1, "title": "Dune", "author": "Herbert", "description": "Sand"}],
    )
    assert len(books) == 2
    assert all("American epic" in b["description"] or "Heavy philosophy" in b["description"] for b in books)


@pytest.mark.asyncio
async def test_resolve_compare_bare_titles_from_want_list(test_store):
    phone = PHONE
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(phone, "East of Eden", want_note="American epic")
    await test_store.add_custom_want(phone, "Material World", want_note="Science history")

    rows = await resolve_compare_backlog_rows(
        test_store,
        phone,
        "Compare East of Eden to Material World",
    )
    assert len(rows) == 2
    titles = {r["title"] for r in rows}
    assert "East of Eden" in titles
    assert "Material World" in titles


@pytest.mark.asyncio
async def test_resolve_memory_discuss_pronoun_after_read_log(test_store):
    phone = PHONE
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_read(
        phone,
        "Angela's Ashes",
        "Frank McCourt",
        rating=2,
        read_note="couldn't relate to the author",
    )
    from app.memory_retrieve import resolve_memory_discuss_row

    row = await resolve_memory_discuss_row(test_store, phone, "why did I even start it?")
    assert row is not None
    assert "Angela" in row["title"]

    books = await resolve_discuss_books(
        test_store,
        phone,
        "why did I even start it?",
        last_rec_books=[{"id": 1, "title": "Dune", "author": "H", "description": "Sand"}],
    )
    assert len(books) == 1
    assert "Angela" in books[0]["title"]
    assert "couldn't relate" in books[0]["description"]


def test_discuss_guard_skips_for_memory_query_intent():
    from app.observability import apply_discuss_guard

    reply = "You started Angela's Ashes because a friend recommended it."
    read_list = [{"title": "Angela's Ashes"}]
    guarded, triggered = apply_discuss_guard(
        reply,
        [{"title": "Angela's Ashes", "description": "Read note: couldn't relate"}],
        read_list=read_list,
        user_msg="why did I even start it?",
        discuss_intent="memory_query",
    )
    assert not triggered
    assert guarded == reply


def test_discuss_guard_skips_for_compare_backlog_intent():
    from app.observability import apply_discuss_guard

    reply = "East of Eden is slower; Material World is more science-focused."
    guarded, triggered = apply_discuss_guard(
        reply,
        [
            {"title": "East of Eden", "description": "Want-list note: American epic"},
            {"title": "Material World", "description": "Want-list note: Science history"},
        ],
        user_msg="Compare East of Eden to Material World",
        discuss_intent="compare_backlog",
    )
    assert not triggered
    assert guarded == reply


@pytest.mark.asyncio
async def test_build_memory_context_attributes_friend_whisper_note(test_store):
    from app.book_whispers import create_book_whisper
    from app.memory_retrieve import build_memory_context_for_book
    from app.whisper_redeem import redeem_whisper

    recipient = PHONE
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:111",
        sender_display_name="Simon",
        sender_note="heavy but beautiful perspective on family",
        source="catalog",
        custom_title="The Kite Runner",
        custom_author="Khaled Hosseini",
    )
    await redeem_whisper(test_store, row["whisper_token"], recipient_phone=recipient)

    want = await test_store.get_want_list(recipient)
    kite = next(r for r in want if "Kite" in (r.get("title") or ""))
    context = await build_memory_context_for_book(test_store, recipient, kite)
    assert "Simon" in context
    assert "(whisper)" in context
    assert "Your note" not in context
    assert "heavy but beautiful" in context


@pytest.mark.asyncio
async def test_build_memory_context_user_note_when_no_whisper(test_store):
    from app.memory_retrieve import build_memory_context_for_book

    phone = PHONE
    await test_store.add_custom_want(phone, "Dune", "Frank Herbert", want_note="for the spice lore")
    want = await test_store.get_want_list(phone)
    context = await build_memory_context_for_book(test_store, phone, want[0])
    assert 'Your note (the user wrote this): "for the spice lore"' in context
    assert "Friend recommendation" not in context


@pytest.mark.asyncio
async def test_discuss_book_includes_reading_events(test_store):
    phone = PHONE
    await test_store.get_or_create_user(phone)
    await batch_log_reads(
        test_store,
        phone,
        entries=[
            BatchReadEntry(
                fragment="Angela's Ashes",
                read_note="couldn't connect with the author",
                rating=2,
            )
        ],
    )

    read = await test_store.get_read_list(phone)
    assert len(read) == 1

    from app.discuss_utils import list_row_to_discuss_book

    book = await list_row_to_discuss_book(test_store, phone, read[0])
    assert "couldn't connect" in book["description"].lower() or "abandoned" in book["description"].lower()

    events = await test_store.get_reading_events(phone, custom_title="Angela's Ashes")
    assert events[0]["event_type"] == EVENT_ABANDONED
