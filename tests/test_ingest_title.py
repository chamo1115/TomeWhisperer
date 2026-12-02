"""Ingest title/author normalization — Title by Author + accent fold."""

from __future__ import annotations

import pytest

from app.ingest_title import (
    fold_accents,
    normalize_title_author_input,
    title_for_catalog_search,
)


def test_splits_title_by_author():
    title, author = normalize_title_author_input(
        "The Master and Margarita by Mikhail Bulgakov"
    )
    assert title == "The Master and Margarita"
    assert author == "Mikhail Bulgakov"


def test_sanitize_entities_splits_title_by_author():
    from app.ingest_title import sanitize_title_author_entities

    cleaned = sanitize_title_author_entities(
        {
            "title": "Angels & Demons by Dan Brown",
            "book_titles": [
                "Origin by Dan Brown",
                "The Boys from Biloxi by John Grisham",
            ],
            "finished_book": {
                "title": "Deception Point by Dan Brown",
            },
        }
    )
    assert cleaned["title"] == "Angels & Demons"
    assert cleaned["author"] == "Dan Brown"
    assert cleaned["book_titles"] == ["Origin", "The Boys from Biloxi"]
    assert cleaned["finished_book"]["title"] == "Deception Point"
    assert cleaned["finished_book"]["author"] == "Dan Brown"


def test_splits_even_when_author_also_passed():
    title, author = normalize_title_author_input(
        "The Master and Margarita by Mikhail Bulgakov",
        "Someone Else",
    )
    assert title == "The Master and Margarita"
    assert author == "Someone Else"


def test_accent_fold_for_search():
    assert fold_accents("The Máster and Margarita") == "The Master and Margarita"
    assert title_for_catalog_search("The Máster and Margarita") == "The Master and Margarita"
    title, author = normalize_title_author_input(
        "The Máster and Margarita by Mikhail Bulgakov"
    )
    assert title == "The Máster and Margarita"
    assert title_for_catalog_search(title) == "The Master and Margarita"
    assert author == "Mikhail Bulgakov"


@pytest.mark.asyncio
async def test_search_finds_accented_master(test_store):
    """SQL search must hit catalog Master when query has Máster."""
    # Seed the classic title into the tiny test catalog.
    async with test_store.connection() as conn:
        await conn.execute(
            """
            INSERT INTO books
                (id, goodreads_id, title, author, isbn13, genres, avg_rating,
                 page_count, description, embedding)
            VALUES (5699, 5699, 'The Master and Margarita',
                    'Mikhail Bulgakov', '9780141180144', 'fiction', 4.3,
                    400, 'satire', ?)
            """,
            (b"\x00\x00\x00\x00",),
        )
        await conn.commit()

    hits = await test_store.search_books_by_title_author(
        "The Máster and Margarita", "Mikhail Bulgakov", limit=5
    )
    assert hits
    assert hits[0]["title"] == "The Master and Margarita"


@pytest.mark.asyncio
async def test_add_custom_want_never_glues_by_author(test_store):
    phone = "tg:ingest-title"
    await test_store.get_or_create_user(phone)
    async with test_store.connection() as conn:
        await conn.execute(
            """
            INSERT INTO books
                (id, goodreads_id, title, author, isbn13, genres, avg_rating,
                 page_count, description, embedding)
            VALUES (5699, 5699, 'The Master and Margarita',
                    'Mikhail Bulgakov', '9780141180144', 'fiction', 4.3,
                    400, 'satire', ?)
            """,
            (b"\x00\x00\x00\x00",),
        )
        await conn.commit()

    added = await test_store.add_custom_want(
        phone,
        "The Máster and Margarita by Mikhail Bulgakov",
        None,
    )
    assert added is True
    want = await test_store.get_want_list(phone)
    assert len(want) == 1
    assert want[0]["title"] == "The Master and Margarita"
    assert want[0].get("id") == 5699
    # Must not create a custom row with glued Title by Author.
    async with test_store.connection() as conn:
        cur = await conn.execute(
            "SELECT title, author FROM want_list_custom WHERE user_phone=?",
            (phone,),
        )
        customs = await cur.fetchall()
    assert customs == []
