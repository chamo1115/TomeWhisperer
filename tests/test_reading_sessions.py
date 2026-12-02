"""Reader state Phase 4 — currently reading + backlog exclude."""

from __future__ import annotations

import pytest

from app.memory_retrieve import fetch_backlog_candidates
from app.reading_sessions import (
    candidate_is_currently_reading,
    fetch_currently_reading,
    record_started_reading,
)
from app.reader_state import build_reader_state_snapshot
from tests.conftest import _fake_embedding
from tests.test_backlog_rank import _insert_book


@pytest.mark.asyncio
async def test_currently_reading_excluded_from_backlog_rank(test_store):
    phone = "+phase4"
    await test_store.get_or_create_user(phone)
    async with test_store.connection() as conn:
        await _insert_book(conn, 901, "In Progress Epic", "Author A", 400, "fiction")
        await _insert_book(conn, 902, "Still Waiting", "Author B", 300, "fiction")
        await conn.commit()
    await test_store.add_to_want_list(phone, 901, want_note="reading now")
    await test_store.add_to_want_list(phone, 902, want_note="next up")
    await record_started_reading(
        test_store, phone, book_id=901, title="In Progress Epic"
    )
    assert len(await fetch_currently_reading(test_store, phone)) == 1

    ranked = await fetch_backlog_candidates(test_store, phone, limit=20)
    titles = [c.title for c in ranked]
    assert "In Progress Epic" not in titles
    assert "Still Waiting" in titles


@pytest.mark.asyncio
async def test_finished_event_clears_in_progress(test_store):
    phone = "+phase4b"
    await test_store.get_or_create_user(phone)
    async with test_store.connection() as conn:
        await _insert_book(conn, 903, "Mid Read", "Author C", 250, "fiction")
        await conn.commit()
    await test_store.add_to_want_list(phone, 903)
    await record_started_reading(test_store, phone, book_id=903, title="Mid Read")
    assert await fetch_currently_reading(test_store, phone)
    await test_store.append_reading_event(
        phone,
        event_type="finished",
        book_id=903,
        custom_title="Mid Read",
    )
    assert await fetch_currently_reading(test_store, phone) == []


@pytest.mark.asyncio
async def test_reader_state_snapshot_lists_in_progress(test_store):
    phone = "+phase4c"
    await test_store.get_or_create_user(phone)
    async with test_store.connection() as conn:
        await _insert_book(conn, 904, "Doorstop Mid", "Author D", 600, "fiction")
        await conn.commit()
    await test_store.add_to_want_list(phone, 904)
    await record_started_reading(test_store, phone, book_id=904, title="Doorstop Mid")
    snap = await build_reader_state_snapshot(test_store, phone)
    assert snap["trajectory"]["currently_reading_count"] == 1
    assert "Doorstop Mid" in snap["trajectory"]["in_progress_titles"]
    assert snap["trajectory"]["in_progress_heavy_doorstop"] is True


def test_candidate_is_currently_reading_by_title():
    class C:
        book_id = None
        title = "Dune"

    assert candidate_is_currently_reading(
        C(),
        [{"title": "Dune", "title_key": "dune", "book_id": 1}],
    )
