"""Tests for read_note column on read_list / read_list_custom (M1.68 Phase 2)."""

import pytest

from app.multi_book_log import BatchReadEntry, batch_log_reads
from app.store import Store

pytestmark = pytest.mark.usefixtures("bind_stores")


@pytest.mark.asyncio
async def test_migration_adds_read_note_columns(test_store):
    async with test_store.connection() as conn:
        for table in ("read_list", "read_list_custom"):
            cur = await conn.execute(f"PRAGMA table_info({table})")
            cols = {row[1] for row in await cur.fetchall()}
            assert "read_note" in cols


@pytest.mark.asyncio
async def test_add_to_read_list_stores_note(test_store):
    phone = "+15559999200"
    note = "Loved the worldbuilding and political intrigue."
    await test_store.add_to_read_list(phone, 1, rating=5, read_note=note)
    reads = await test_store.get_read_list(phone)
    assert len(reads) == 1
    assert reads[0]["read_note"] == note
    assert reads[0]["rating"] == 5


@pytest.mark.asyncio
async def test_add_custom_read_stores_note(test_store):
    phone = "+15559999201"
    note = "Not in catalog but unforgettable."
    await test_store.add_custom_read(phone, "Obscure Title", "Jane Doe", read_note=note)
    reads = await test_store.get_read_list(phone)
    assert len(reads) == 1
    assert reads[0]["title"] == "Obscure Title"
    assert reads[0]["read_note"] == note


@pytest.mark.asyncio
async def test_read_note_no_length_cap(test_store):
    phone = "+15559999202"
    long_note = "x" * 5000
    await test_store.add_to_read_list(phone, 2, read_note=long_note)
    reads = await test_store.get_read_list(phone)
    assert reads[0]["read_note"] == long_note


@pytest.mark.asyncio
async def test_empty_note_stored_as_null(test_store):
    phone = "+15559999203"
    await test_store.add_to_read_list(phone, 3, read_note="   ")
    reads = await test_store.get_read_list(phone)
    assert reads[0]["read_note"] is None


@pytest.mark.asyncio
async def test_migration_idempotent(tmp_path):
    db_path = tmp_path / "migrate_twice.db"
    for _ in range(2):
        store = Store(db_path)
        await store.init_schema()
    async with store.connection() as conn:
        cur = await conn.execute("PRAGMA table_info(read_list)")
        read_note_cols = [row for row in await cur.fetchall() if row[1] == "read_note"]
        assert len(read_note_cols) == 1


@pytest.mark.asyncio
async def test_batch_log_reads_with_entries(test_store):
    phone = "+15559999204"
    result = await batch_log_reads(
        test_store,
        phone,
        entries=[
            BatchReadEntry(fragment="The Martian", read_note="Great survival story", rating=5),
            BatchReadEntry(
                fragment="Unknown Book XYZ",
                read_note="DNF — too slow",
                rating=2,
            ),
        ],
    )
    assert "The Martian" in result.logged_catalog
    assert "Unknown Book XYZ" in result.logged_custom

    reads = await test_store.get_read_list(phone)
    by_title = {r["title"]: r for r in reads}
    assert by_title["The Martian"]["read_note"] == "Great survival story"
    assert by_title["The Martian"]["rating"] == 5
    assert by_title["Unknown Book XYZ"]["read_note"] == "DNF — too slow"
    assert by_title["Unknown Book XYZ"]["rating"] == 2


@pytest.mark.asyncio
async def test_batch_log_reads_distinct_deep_learning_titles(test_store):
    """Regression: 'Deep Learning' must not block 'Understanding Deep Learning'."""
    phone = "+15559999206"
    result = await batch_log_reads(
        test_store,
        phone,
        entries=[
            BatchReadEntry(fragment="Deep Learning by John D. Kelleher"),
            BatchReadEntry(fragment="Understanding Deep Learning by Simon JD Prince"),
        ],
    )
    assert len(result.already_on_list) == 0
    assert len(result.logged_custom) == 2
    titles = {r["title"] for r in await test_store.get_read_list(phone)}
    assert "Deep Learning" in titles
    assert "Understanding Deep Learning" in titles


@pytest.mark.asyncio
async def test_batch_log_reads_legacy_titles_kwarg(test_store):
    phone = "+15559999205"
    result = await batch_log_reads(
        test_store,
        phone,
        titles=["Dune", "The Martian"],
        sentiment="loved",
    )
    assert len(result.logged_catalog) == 2
    reads = await test_store.get_read_list(phone)
    assert all(r["rating"] == 5 for r in reads)
    assert all(r["read_note"] is None for r in reads)
