"""Paste/import must use the same looser catalog matcher as shelf ingest."""

from __future__ import annotations

import pytest

from app.shelf_ingest import resolve_import_catalog_match


async def _insert_book(store, *, book_id: int, title: str, author: str) -> None:
    from tests.conftest import _fake_embedding

    async with store.connection() as conn:
        await conn.execute(
            """
            INSERT INTO books
                (id, goodreads_id, title, author, isbn13, genres, avg_rating,
                 page_count, description, embedding)
            VALUES (?, ?, ?, ?, NULL, 'nonfiction', 4.2, 300, 'test', ?)
            """,
            (book_id, book_id, title, author, _fake_embedding(book_id)),
        )
        await conn.commit()


@pytest.mark.asyncio
async def test_resolve_import_matches_subtitle_editions(test_store):
    await _insert_book(
        test_store,
        book_id=9001,
        title="Why We Sleep: Unlocking the Power of Sleep and Dreams",
        author="Matthew Walker",
    )
    book = await resolve_import_catalog_match(
        test_store, "Why We Sleep", "Matthew Walker"
    )
    assert book is not None
    assert int(book["id"]) == 9001


@pytest.mark.asyncio
async def test_resolve_import_applies_alias_and_author_typo(test_store):
    await _insert_book(
        test_store,
        book_id=9002,
        title="Zero to One: Notes on Startups, or How to Build the Future",
        author="Peter Thiel, Blake Masters",
    )
    book = await resolve_import_catalog_match(
        test_store, "Zero to One", "Peter Theil"
    )
    assert book is not None
    assert "Zero to One" in book["title"]


@pytest.mark.asyncio
async def test_batch_log_reads_links_catalog_not_custom(test_store):
    from app.multi_book_log import BatchReadEntry, batch_log_reads

    phone = "+15551112233"
    await test_store.get_or_create_user(phone)
    await _insert_book(
        test_store,
        book_id=9003,
        title="Chip War: The Fight for the World's Most Critical Technology",
        author="Chris Miller",
    )
    result = await batch_log_reads(
        test_store,
        phone,
        entries=[BatchReadEntry(fragment="Chip War by Chris Miller")],
        source="import",
    )
    assert result.logged_catalog
    assert not result.logged_custom
    assert "Chip War" in result.logged_catalog[0]
