"""M1.8 Phase 1 — reader state snapshot + cache."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from tests.conftest import _fake_embedding

from app.reader_state import (
    PAGE_HEAVY_THRESHOLD,
    build_reader_state_snapshot,
    effective_page_count,
    get_reader_state,
    mark_reader_state_stale,
    recency_weight,
)


@pytest.mark.asyncio
async def test_empty_user_snapshot(test_store):
    phone = "+15559999050"
    await test_store.get_or_create_user(phone)
    state = await build_reader_state_snapshot(test_store, phone)
    assert state["version"] == 1
    assert state["read_count"] == 0
    assert state["want_count"] == 0
    assert state["recent_finishes"] == []
    assert state["trajectory"]["palate_cleanser_suggested"] is False


@pytest.mark.asyncio
async def test_palate_cleanser_after_heavy_finish(test_store):
    phone = "+15559999051"
    await test_store.get_or_create_user(phone)
    async with test_store.connection() as conn:
        await conn.execute(
            """
            INSERT INTO books
                (id, goodreads_id, title, author, isbn13, genres, avg_rating, page_count, description, embedding)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                9001,
                9001,
                "War and Peace",
                "Leo Tolstoy",
                "9780000000001",
                "classics",
                4.5,
                1225,
                "Epic.",
                _fake_embedding(9001),
            ),
        )
        await conn.commit()

    await test_store.add_to_read_list(phone, 9001, rating=5, read_note="long haul")
    state = await build_reader_state_snapshot(test_store, phone)
    assert state["trajectory"]["last_finish_pages"] == 1225
    assert state["trajectory"]["last_finish_pages"] >= PAGE_HEAVY_THRESHOLD
    assert state["trajectory"]["palate_cleanser_suggested"] is True


@pytest.mark.asyncio
async def test_state_hash_changes_on_new_read(test_store):
    phone = "+15559999052"
    await test_store.get_or_create_user(phone)
    await test_store.add_to_read_list(phone, 1, rating=5, read_note="loved it")
    s1 = await build_reader_state_snapshot(test_store, phone)
    await test_store.add_to_read_list(phone, 2, rating=4, read_note="good")
    s2 = await build_reader_state_snapshot(test_store, phone)
    assert s1["state_hash"] != s2["state_hash"]
    assert s2["read_count"] == 2


@pytest.mark.asyncio
async def test_get_reader_state_cache_hit(test_store):
    phone = "+15559999053"
    await test_store.get_or_create_user(phone)
    await test_store.add_to_want_list(phone, 3, want_note="later")
    first = await get_reader_state(test_store, phone)
    second = await get_reader_state(test_store, phone)
    assert second["as_of"] == first["as_of"]
    assert second["state_hash"] == first["state_hash"]


@pytest.mark.asyncio
async def test_stale_flag_triggers_rebuild(test_store):
    phone = "+15559999054"
    await test_store.get_or_create_user(phone)
    before = await get_reader_state(test_store, phone)
    await test_store.add_to_read_list(phone, 1, rating=5)
    await mark_reader_state_stale(test_store, phone)
    after = await get_reader_state(test_store, phone)
    assert after["read_count"] == 1
    assert after["state_hash"] != before["state_hash"]


def test_recency_weight_recent_beats_old():
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    recent = (now - timedelta(days=7)).isoformat()
    old = (now - timedelta(days=400)).isoformat()
    assert recency_weight(recent, now=now) > recency_weight(old, now=now)


@pytest.mark.asyncio
async def test_fingerprint_with_custom_read_rows(test_store):
    phone = "+15559999055"
    await test_store.get_or_create_user(phone)
    await test_store.add_to_read_list(phone, 1, rating=5)
    await test_store.add_custom_read(phone, "Foundation", read_note="loved it", rating=5)
    state = await build_reader_state_snapshot(test_store, phone)
    assert state["state_hash"]
    assert state["read_count"] >= 2


def test_effective_page_count_complexity_fallback():
    row: dict = {}
    catalog = {"structural_complexity": "Light"}
    assert effective_page_count(row, catalog) == 250
