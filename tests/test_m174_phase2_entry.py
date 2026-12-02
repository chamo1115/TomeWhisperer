"""M1.74 Phase 2 — cover persistence + resolve-title / Open card entry hooks."""

from __future__ import annotations

import pytest

from app.book_card import BookCardRef, parse_book_card_callback
from app.book_card_access import (
    build_user_book_card,
    ensure_catalog_cover,
    extract_open_book_title,
    open_card_for_title,
    open_card_keyboard_for_book_id,
    resolve_user_book_row,
)
from app.covers import openlibrary_cover_url

pytestmark = pytest.mark.usefixtures("bind_stores")


def test_extract_open_book_title_aliases():
    assert extract_open_book_title("show Anathem") == "Anathem"
    assert extract_open_book_title("open card for Klara and the Sun") == "Klara and the Sun"
    assert extract_open_book_title("book card Circe") == "Circe"
    assert extract_open_book_title("card for Educated") == "Educated"
    assert extract_open_book_title("show my want list") is None
    assert extract_open_book_title("why did I save Anathem?") is None
    assert extract_open_book_title("list my books") is None


@pytest.mark.asyncio
async def test_persist_cover_url_on_catalog(test_store):
    book = await test_store.get_book_by_id(1)
    assert book is not None
    assert not (book.get("cover_url") or "").strip()

    url = await ensure_catalog_cover(test_store, book, persist=True, verify=False)
    expected = openlibrary_cover_url(isbn13=book["isbn13"])
    assert url == expected

    again = await test_store.get_book_by_id(1)
    assert again is not None
    assert again.get("cover_url") == expected


@pytest.mark.asyncio
async def test_cover_miss_does_not_invent_url(test_store):
    async with test_store.connection() as conn:
        await conn.execute(
            """
            INSERT INTO books
                (id, goodreads_id, title, author, isbn13, genres, avg_rating,
                 page_count, description, embedding)
            VALUES (99, 99, 'No Cover Book', 'Anon', NULL, '', 4.0, 100, 'x', ?)
            """,
            (b"\x00" * 4,),
        )
        await conn.commit()
    book = await test_store.get_book_by_id(99)
    assert book is not None
    assert await ensure_catalog_cover(test_store, book, persist=True, verify=False) is None


@pytest.mark.asyncio
async def test_resolve_title_opens_want_card(test_store, monkeypatch):
    monkeypatch.setattr(
        "app.book_card_access.cover_url_reachable",
        lambda url, **_kw: bool(url),
    )
    phone = "tg:phase2"
    await test_store.get_or_create_user(phone)
    await test_store.add_to_want_list(phone, 1)  # The Martian
    async with test_store.connection() as conn:
        await conn.execute(
            "UPDATE want_list SET want_note = ? WHERE user_phone = ? AND book_id = ?",
            ("survival on Mars", phone, 1),
        )
        await conn.commit()

    row = await resolve_user_book_row(test_store, phone, "Martian")
    assert row is not None
    assert row["title"] == "The Martian"

    # My books / show: no OL enrich — missing stored cover → placeholder, not blank ISBN guess.
    card = await open_card_for_title(test_store, phone, "The Martian")
    assert card is not None
    assert card.title == "The Martian"
    assert card.short_why
    assert "survival" not in card.short_why.lower()
    assert card.has_cover is False
    assert "The Martian by Andy Weir — cover image" in card.caption_plain

    # Ingest-style enrich persists a cover for later My books opens.
    enriched = await build_user_book_card(
        test_store, phone, row, enrich_cover=True
    )
    assert enriched.has_cover
    stored = await test_store.get_book_by_id(1)
    assert stored and stored.get("cover_url")


@pytest.mark.asyncio
async def test_resolve_prefers_want_over_read(test_store):
    phone = "tg:phase2b"
    await test_store.get_or_create_user(phone)
    await test_store.add_to_read_list(phone, 2)  # Project Hail Mary
    await test_store.add_to_want_list(phone, 3)  # Dune
    row = await resolve_user_book_row(test_store, phone, "Dune")
    assert row is not None
    assert "want_note" in row or row.get("added_at") is not None


@pytest.mark.asyncio
async def test_open_card_keyboard_callback():
    kb = open_card_keyboard_for_book_id(42)
    data = kb["inline_keyboard"][0][0]["callback_data"]
    parsed = parse_book_card_callback(data)
    assert parsed is not None
    action, ref = parsed
    assert action == "open"
    assert ref == BookCardRef(kind="id", book_id=42)


@pytest.mark.asyncio
async def test_build_user_book_card_keeps_friend_off_teaser(test_store, monkeypatch):
    from app.reading_events import append_friend_rec_event

    monkeypatch.setattr(
        "app.book_card_access.cover_url_reachable",
        lambda url, **_kw: bool(url),
    )
    phone = "tg:phase2c"
    await test_store.get_or_create_user(phone)
    await test_store.add_to_want_list(phone, 4)
    await append_friend_rec_event(
        test_store,
        phone,
        sender_phone="tg:maya",
        sender_name="Maya",
        book_id=4,
        message="laugh-out-loud space romp",
    )

    row = await resolve_user_book_row(
        test_store, phone, "The Hitchhiker's Guide to the Galaxy"
    )
    assert row is not None
    card = await build_user_book_card(test_store, phone, row)
    # Friend pitch lives behind Memory — not on the V1 teaser line.
    assert "Maya" not in card.short_why
    assert card.short_why
