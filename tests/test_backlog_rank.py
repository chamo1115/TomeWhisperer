"""M1.8 Phase 2 — TBR ranking for What next?"""

from __future__ import annotations

import pytest

from app.memory_retrieve import fetch_backlog_candidates
from tests.conftest import _fake_embedding


async def _insert_book(conn, book_id: int, title: str, author: str, pages: int, genres: str):
    await conn.execute(
        """
        INSERT INTO books
            (id, goodreads_id, title, author, isbn13, genres, avg_rating, page_count, description, embedding)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            book_id,
            book_id,
            title,
            author,
            f"978{book_id:010d}",
            genres,
            4.0,
            pages,
            "Test book.",
            _fake_embedding(book_id),
        ),
    )


@pytest.mark.asyncio
async def test_palate_cleanser_prefers_short_want(test_store):
    phone = "+15559999120"
    await test_store.get_or_create_user(phone)
    async with test_store.connection() as conn:
        await _insert_book(conn, 801, "Epic Doorstop", "Author A", 900, "fiction")
        await _insert_book(conn, 802, "Quick Read", "Author B", 220, "fiction")
        await _insert_book(conn, 803, "Another Epic", "Author C", 800, "fiction")
        await conn.commit()

    await test_store.add_to_read_list(phone, 801, rating=5, read_note="long")
    await test_store.add_to_want_list(phone, 802)
    await test_store.add_to_want_list(phone, 803)

    ranked = await fetch_backlog_candidates(test_store, phone, limit=2)
    assert ranked[0].title == "Quick Read"
    assert ranked[0].rank_score >= ranked[1].rank_score
    assert any("palate" in r for r in ranked[0].rank_reasons)


@pytest.mark.asyncio
async def test_want_note_boosts_rank(test_store):
    phone = "+15559999121"
    await test_store.get_or_create_user(phone)
    await test_store.add_to_want_list(phone, 1)
    await test_store.add_to_want_list(phone, 2, want_note="must read soon")
    await test_store.add_to_want_list(phone, 3)

    ranked = await fetch_backlog_candidates(test_store, phone, limit=3)
    noted = next(c for c in ranked if c.book_id == 2)
    others = [c for c in ranked if c.book_id != 2]
    assert noted.rank_score >= max(c.rank_score for c in others)


@pytest.mark.asyncio
async def test_fetch_returns_top_k_not_list_order(test_store):
    phone = "+15559999122"
    await test_store.get_or_create_user(phone)
    for bid in (3, 1, 2):
        await test_store.add_to_want_list(phone, bid)
    await test_store.add_to_want_list(phone, 4, want_note="priority")

    ranked = await fetch_backlog_candidates(test_store, phone, limit=2)
    assert len(ranked) == 2
    assert ranked[0].book_id == 4
