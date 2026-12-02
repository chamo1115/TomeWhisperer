"""Dual-catalog numeric id collisions (books vs books_ol)."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.usefixtures("bind_stores")


@pytest.mark.asyncio
async def test_want_list_prefers_ol_title_on_id_collision(test_store):
    """Same id, different titles → use books_ol when events name that title."""
    phone = "tg:collision"
    await test_store.get_or_create_user(phone)

    async with test_store.connection() as conn:
        await conn.execute(
            """
            INSERT OR REPLACE INTO books
                (id, goodreads_id, title, author, isbn13, genres, avg_rating,
                 page_count, description, embedding)
            VALUES (900001, 900001, 'Wrong Legacy Title', 'Someone Else',
                    '9780000000000', '', 4.0, 100, 'x', ?)
            """,
            (b"\x00" * 4,),
        )
        # books_ol may already exist from schema — insert minimal row.
        cur = await conn.execute(
            "PRAGMA table_info(books_ol)"
        )
        cols = {dict(r)["name"] for r in await cur.fetchall()}
        if "title" in cols:
            await conn.execute(
                """
                INSERT OR REPLACE INTO books_ol
                    (id, ol_work_key, title, author, isbn13, embedding)
                VALUES (900001, '/works/OL900001W', 'The Solitaire Mystery',
                        'Jostein Gaarder', '9780425158494', ?)
                """,
                (b"\x00" * 4,),
            )
        await conn.execute(
            "INSERT OR REPLACE INTO want_list (user_phone, book_id, added_at, want_note) "
            "VALUES (?, 900001, datetime('now'), 'Sophie’s world vibes')",
            (phone,),
        )
        await conn.execute(
            """
            INSERT INTO reading_events
                (user_phone, book_id, custom_title, custom_author, event_type, created_at)
            VALUES (?, 900001, 'The Solitaire Mystery', 'Jostein Gaarder',
                    'added_to_tbr', datetime('now'))
            """,
            (phone,),
        )
        await conn.commit()

    want = await test_store.get_want_list(phone)
    row = next(r for r in want if r.get("id") == 900001)
    assert row["title"] == "The Solitaire Mystery"

    book = await test_store.get_book_by_id(900001, phone=phone)
    assert book is not None
    assert book["title"] == "The Solitaire Mystery"
