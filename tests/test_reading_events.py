"""Pytest coverage for reading_events dual-write (M1.7a Phase 2)."""

from __future__ import annotations

import pytest

from app.multi_book_log import BatchReadEntry, batch_log_reads
from app.reading_events import EVENT_ABANDONED, EVENT_ADDED_TO_TBR, EVENT_FINISHED, EVENT_IMPORTED
from app.want_list_log import BatchWantEntry, batch_add_wants

PHONE = "+15551234567"


@pytest.mark.asyncio
async def test_reading_events_table_exists(test_store):
    async with test_store.connection() as conn:
        cur = await conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='reading_events'"
        )
        assert await cur.fetchone() is not None


@pytest.mark.asyncio
async def test_import_reads_create_imported_events(test_store):
    entries = [
        BatchReadEntry(fragment="The Martian"),
        BatchReadEntry(fragment="Dune"),
        BatchReadEntry(fragment="Project Hail Mary"),
        BatchReadEntry(fragment="The Hitchhiker's Guide to the Galaxy"),
        BatchReadEntry(fragment="Unknown Sci-Fi Book"),
    ]
    result = await batch_log_reads(
        test_store,
        PHONE,
        entries=entries,
        source="import",
    )
    assert len(result.logged_catalog) + len(result.logged_custom) == 5
    assert await test_store.count_reading_events(PHONE) == 5
    events = await test_store.get_reading_events(PHONE)
    assert all(e["event_type"] == EVENT_IMPORTED for e in events)


@pytest.mark.asyncio
async def test_import_dnf_creates_abandoned_event(test_store):
    await batch_log_reads(
        test_store,
        PHONE,
        entries=[BatchReadEntry(fragment="Foundation", read_note="dnf chapter 3", rating=2)],
        source="import",
    )
    events = await test_store.get_reading_events(PHONE)
    assert len(events) == 1
    assert events[0]["event_type"] == EVENT_ABANDONED
    assert events[0]["event_text"] == "dnf chapter 3"
    assert events[0]["metadata"]["rating"] == 2


@pytest.mark.asyncio
async def test_chat_log_read_creates_finished_event(test_store):
    await batch_log_reads(
        test_store,
        PHONE,
        titles=["The Martian"],
        sentiment="loved",
    )
    events = await test_store.get_reading_events(PHONE, book_id=1)
    assert len(events) == 1
    assert events[0]["event_type"] == EVENT_FINISHED
    assert events[0]["book_id"] == 1
    assert events[0]["custom_title"] == "The Martian"


@pytest.mark.asyncio
async def test_catalog_event_stores_denormalized_title(test_store):
    from app.reading_events import append_read_event

    await append_read_event(
        test_store,
        PHONE,
        source="chat",
        book_id=1,
        rating=5,
    )
    events = await test_store.get_reading_events(PHONE, book_id=1)
    assert events[0]["custom_title"] == "The Martian"
    assert events[0]["custom_author"] == "Andy Weir"


@pytest.mark.asyncio
async def test_add_want_creates_added_to_tbr_event(test_store):
    await batch_add_wants(
        test_store,
        PHONE,
        entries=[BatchWantEntry(fragment="Dune", want_note="for vacation")],
    )
    events = await test_store.get_reading_events(PHONE, book_id=3)
    assert len(events) == 1
    assert events[0]["event_type"] == EVENT_ADDED_TO_TBR
    assert events[0]["event_text"] == "for vacation"


@pytest.mark.asyncio
async def test_import_wants_share_batch_id(test_store):
    await batch_add_wants(
        test_store,
        PHONE,
        entries=[
            BatchWantEntry(fragment="Dune"),
            BatchWantEntry(fragment="The Martian"),
        ],
        source="import",
    )
    events = await test_store.get_reading_events(PHONE)
    assert len(events) == 2
    batch_ids = {e["metadata"].get("import_batch_id") for e in events}
    assert len(batch_ids) == 1
    assert None not in batch_ids


@pytest.mark.asyncio
async def test_events_queryable_by_custom_title(test_store):
    await batch_log_reads(
        test_store,
        PHONE,
        entries=[BatchReadEntry(fragment="Obscure Title XYZ")],
        source="import",
    )
    events = await test_store.get_reading_events(PHONE, custom_title="Obscure Title XYZ")
    assert len(events) == 1
    assert events[0]["custom_title"] == "Obscure Title XYZ"


@pytest.mark.asyncio
async def test_list_behavior_unchanged_when_events_written(test_store):
    await batch_log_reads(
        test_store,
        PHONE,
        titles=["The Martian", "Dune"],
        source="import",
    )
    read_list = await test_store.get_read_list(PHONE)
    titles = {b["title"] for b in read_list}
    assert "The Martian" in titles
    assert "Dune" in titles
    assert await test_store.count_reading_events(PHONE) == 2


@pytest.mark.asyncio
async def test_real_multi_book_still_batches(test_store):
    from app.multi_book_log import extract_book_titles_from_message, looks_like_multi_book_log

    msg = "I read Dune, The Martian, and Project Hail Mary"
    titles = extract_book_titles_from_message(msg)
    assert len(titles) >= 3
    assert looks_like_multi_book_log(msg, {})
    result = await batch_log_reads(test_store, PHONE, titles=titles[:3])
    assert len(result.logged_catalog) + len(result.logged_custom) == 3
    assert await test_store.count_reading_events(PHONE) == 3
