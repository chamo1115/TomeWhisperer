"""Tests for find_book session memory."""

import pytest

from app.acquisition_links import BookAcquisitionTarget
from app.find_book_context import (
    get_last_recommendation_books,
    load_find_book_session,
    parse_discuss_pick_ordinal,
    recommendation_find_book_footer_extras,
    record_backlog_recommendation_session,
    record_discuss_focus,
    record_find_book,
    record_recommendation_session,
    resolve_conversation_focus_target,
)


class FakeStore:
    def __init__(self):
        self.profile: dict = {}

    async def get_or_create_user(self, phone: str):
        return {"phone": phone, "profile_json": dict(self.profile)}

    async def get_book_by_id(self, book_id: int):
        books = {
            10: {"id": 10, "title": "Alpha", "author": "A Author"},
            20: {"id": 20, "title": "Beta", "author": "B Author"},
            30: {"id": 30, "title": "Gamma", "author": "G Author"},
        }
        return books.get(book_id)

    async def get_books_by_ids(self, ids):
        out = []
        for i in ids:
            b = await self.get_book_by_id(int(i))
            if b:
                out.append(b)
        return out

    async def search_books_by_title_author(self, *args, **kwargs):
        return []

    async def update_profile(self, phone: str, profile: dict):
        self.profile = dict(profile)

    async def get_last_recommendations(self, phone: str):
        session = self.profile.get("find_book_session") or {}
        return list(session.get("rec_book_ids") or [])


def test_parse_discuss_pick_ordinal():
    assert parse_discuss_pick_ordinal("tell me more about pick #1 - what kind of book is it?") == 1
    assert parse_discuss_pick_ordinal("What about the second pick makes you think I'll like it?") == 2
    assert parse_discuss_pick_ordinal("more about #3") == 3
    assert parse_discuss_pick_ordinal("tell me more about book 3") == 3
    assert parse_discuss_pick_ordinal("Would the second pick work as an audiobook?") == 2


@pytest.mark.asyncio
async def test_discuss_focus_follows_ordinal_then_pronoun():
    store = FakeStore()
    books = [
        {"id": 10, "title": "Alpha", "author": "A Author"},
        {"id": 20, "title": "Beta", "author": "B Author"},
        {"id": 30, "title": "Gamma", "author": "G Author"},
    ]
    await record_recommendation_session(store, "+1", [10, 20, 30])
    await record_discuss_focus(store, "+1", books, "tell me more about pick #2")
    session = await load_find_book_session(store, "+1")
    assert session["focus_book_id"] == 20
    assert session["focus_title"] == "Beta"

    target = await resolve_conversation_focus_target(store, "+1")
    assert target is not None
    assert target.title == "Beta"


@pytest.mark.asyncio
async def test_discuss_focus_single_book_with_ordinal_picks_that_book():
    """tell me more about #3 when only one book resolved still sets focus."""
    store = FakeStore()
    books = [{"id": -3, "title": "Gamma", "author": "G Author"}]
    await record_discuss_focus(store, "+1", books, "tell me more about #3")
    session = await load_find_book_session(store, "+1")
    assert session["focus_title"] == "Gamma"


@pytest.mark.asyncio
async def test_record_find_book_tracks_ordinals():
    store = FakeStore()
    target = BookAcquisitionTarget(title="Dune", author="Frank Herbert", in_catalog=True)
    await record_recommendation_session(store, "+1", [10, 20, 30])
    await record_find_book(store, "+1", target, from_ordinal=1, rec_book_ids=[10, 20, 30])
    session = await load_find_book_session(store, "+1")
    assert session["found_ordinals"] == [1]


@pytest.mark.asyncio
async def test_footer_suggests_next_ordinal():
    store = FakeStore()
    target = BookAcquisitionTarget(title="Dune", in_catalog=True)
    await record_recommendation_session(store, "+1", [10, 20, 30])
    await record_find_book(store, "+1", target, from_ordinal=1, rec_book_ids=[10, 20, 30])
    extras = await recommendation_find_book_footer_extras(store, "+1", pick_count=3)
    assert extras
    assert "#2" in extras[0]


@pytest.mark.asyncio
async def test_discuss_focus_chain_pick1_then_pick2_then_pronoun():
    """Suite 1: pronoun find_book follows last discussed pick, not pick #1."""
    store = FakeStore()
    books = [
        {"id": 10, "title": "Alpha", "author": "A Author"},
        {"id": 20, "title": "Beta", "author": "B Author"},
        {"id": 30, "title": "Gamma", "author": "G Author"},
    ]
    await record_recommendation_session(store, "+1", [10, 20, 30])
    await record_discuss_focus(store, "+1", books, "tell me more about pick #1 — what kind of book is it?")
    await record_discuss_focus(
        store, "+1", books, "What about pick #2 makes you think I'll like it?"
    )
    session = await load_find_book_session(store, "+1")
    assert session["focus_book_id"] == 20

    from app.find_book_utils import resolve_find_book_target

    target = await resolve_find_book_target(store, "+1", "Where can I find it?")
    assert target is not None
    assert target.title == "Beta"


@pytest.mark.asyncio
async def test_new_rec_resets_found_ordinals():
    store = FakeStore()
    await record_recommendation_session(store, "+1", [10, 20])
    await record_find_book(
        store,
        "+1",
        BookAcquisitionTarget(title="A", in_catalog=True),
        from_ordinal=1,
        rec_book_ids=[10, 20],
    )
    await record_recommendation_session(store, "+1", [40, 50])
    session = await load_find_book_session(store, "+1")
    assert session["found_ordinals"] == []


@pytest.mark.asyncio
async def test_backlog_rec_session_enables_discuss_lookup():
    store = FakeStore()
    picks = [
        {
            "key": "custom:0",
            "title": "The Remains of the Day",
            "author": "Kazuo Ishiguro",
            "book_id": None,
            "want_note": "Short and introspective",
        }
    ]
    await record_backlog_recommendation_session(store, "+1", picks)
    books = await get_last_recommendation_books(store, "+1")
    assert len(books) == 1
    assert books[0]["title"] == "The Remains of the Day"
    assert "introspective" in books[0]["description"]
