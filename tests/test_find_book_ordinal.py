"""Find-book ordinal resolution for backlog recommendations."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.usefixtures("bind_stores")

from app.find_book_context import record_backlog_recommendation_session
from app.find_book_utils import resolve_find_book_target


@pytest.mark.asyncio
async def test_help_me_find_second_backlog_pick(test_store):
    phone = "+15559999200"
    await test_store.get_or_create_user(phone)
    picks = [
        {"key": "custom:0", "title": "The Genius Biographies", "author": "Walter Isaacson"},
        {
            "key": "custom:1",
            "title": "Designing Data Intensive Applications",
            "author": "Martin Kleppmann",
        },
    ]
    await record_backlog_recommendation_session(test_store, phone, picks)

    target = await resolve_find_book_target(
        test_store,
        phone,
        "Help me find #2",
        {},
    )
    assert target is not None
    assert "Designing Data Intensive" in target.title


@pytest.mark.asyncio
async def test_find_book_after_first_ordinal_keeps_backlog_picks(test_store):
    """help me find #1 must not wipe rec_pick_books before #2."""
    from app.find_book_context import load_find_book_session, record_find_book

    phone = "+15559999201"
    await test_store.get_or_create_user(phone)
    picks = [
        {"key": "custom:0", "title": "East of Eden", "author": "Steinbeck"},
        {"key": "custom:1", "title": "The Master and Margarita", "author": "Bulgakov"},
        {"key": "custom:2", "title": "Why Fish Don't Exist", "author": "Lulu Miller"},
    ]
    await record_backlog_recommendation_session(test_store, phone, picks)

    first = await resolve_find_book_target(test_store, phone, "Help me find #1", {})
    assert first is not None
    assert "East of Eden" in first.title

    await record_find_book(
        test_store,
        phone,
        first,
        from_ordinal=1,
        rec_book_ids=[999, 998, 997],
    )

    second = await resolve_find_book_target(test_store, phone, "Help me find #2", {})
    assert second is not None
    assert "Master and Margarita" in second.title

    session = await load_find_book_session(test_store, phone)
    assert len(session.get("rec_pick_books") or []) == 3
