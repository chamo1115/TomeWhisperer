"""Cover matching safety — wrong-title rejection, English preference, ISBN hygiene."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from app.covers import (
    isbn_checksum_valid,
    isbn_likely_english,
    lookup_openlibrary_cover_keys,
    normalize_isbn13,
    pick_openlibrary_cover_doc,
)


def test_rejects_truncated_isbn_fragments():
    # Truncated ISBN-13 stored on The $100 Startup catalog row.
    assert normalize_isbn13("9780230766") is None
    assert isbn_checksum_valid("9780230766") is False
    assert normalize_isbn13("9780307951526") == "9780307951526"
    assert isbn_checksum_valid("9780307951526") is True


def test_isbn_language_heuristics():
    assert isbn_likely_english("9783596703128") is False  # German Overstory
    assert isbn_likely_english("9780393356687") is True
    assert isbn_likely_english("9780262035774") is True  # MIT Press Energy…


def test_pick_rejects_wrong_title_cold_blooded_for_solitaire():
    docs = [
        {
            "title": "A Cold Blooded Business",
            "author_name": ["Dana Stabenow"],
            "cover_i": 111,
            "language": ["eng"],
        },
        {
            "title": "The Solitaire Mystery",
            "author_name": ["Jostein Gaarder"],
            "cover_i": 222,
            "language": ["eng"],
        },
    ]
    picked = pick_openlibrary_cover_doc(
        docs, title="The Solitaire Mystery", author="Jostein Gaarder"
    )
    assert picked is not None
    assert picked["title"] == "The Solitaire Mystery"
    assert picked["cover_i"] == 222


def test_pick_rejects_energy_in_world_history_sibling():
    docs = [
        {
            "title": "Energy in World History",
            "author_name": ["Vaclav Smil"],
            "cover_i": 10,
            "language": ["eng"],
        },
        {
            "title": "Energy and Civilization: A History",
            "author_name": ["Vaclav Smil"],
            "cover_i": 20,
            "language": ["eng"],
        },
    ]
    picked = pick_openlibrary_cover_doc(
        docs,
        title="Energy and Civilization: A History",
        author="Vaclav Smil",
    )
    assert picked is not None
    assert "Civilization" in picked["title"]
    assert picked["cover_i"] == 20


def test_pick_prefers_english_overstory_over_german():
    docs = [
        {
            "title": "Die Wurzeln des Lebens",
            "author_name": ["Richard Powers"],
            "cover_i": 1,
            "language": ["ger"],
            "cover_edition_key": "OL111M",
        },
        {
            "title": "The Overstory",
            "author_name": ["Richard Powers"],
            "cover_i": 2,
            "language": ["eng"],
            "cover_edition_key": "OL222M",
        },
    ]
    # Query uses English title — German title is incompatible anyway.
    picked = pick_openlibrary_cover_doc(
        docs, title="The Overstory", author="Richard Powers"
    )
    assert picked is not None
    assert picked["title"] == "The Overstory"
    assert picked["cover_i"] == 2


def test_pick_rejects_non_english_even_when_title_matches():
    """Locked: no cover rather than a non-English edition image."""
    docs = [
        {
            "title": "The Overstory",
            "author_name": ["Richard Powers"],
            "cover_i": 1,
            "language": ["ger"],
        },
    ]
    assert (
        pick_openlibrary_cover_doc(docs, title="The Overstory", author="Richard Powers")
        is None
    )


def test_pick_prefers_english_when_both_titles_match():
    docs = [
        {
            "title": "The Overstory",
            "author_name": ["Richard Powers"],
            "cover_i": 1,
            "language": ["ger"],
        },
        {
            "title": "The Overstory",
            "author_name": ["Richard Powers"],
            "cover_i": 2,
            "language": ["eng"],
        },
    ]
    picked = pick_openlibrary_cover_doc(
        docs, title="The Overstory", author="Richard Powers"
    )
    assert picked is not None
    assert picked["cover_i"] == 2


def test_pick_rejects_italian_isbn_when_language_omitted():
    """OL often omits language but still pins an Italian cover_edition_key + ISBN."""
    docs = [
        {
            "title": "The Broker",
            "author_name": ["John Grisham"],
            "cover_i": 9889264,
            "cover_edition_key": "OL28122577M",
            # no language field
            "isbn": ["9788811665588", "881166558X"],  # Italian 97888…
        },
        {
            "title": "The Broker",
            "author_name": ["John Grisham"],
            "cover_i": 555,
            "cover_edition_key": "OL999M",
            "language": ["eng"],
            "isbn": ["9780385510455"],  # English 9780…
        },
    ]
    picked = pick_openlibrary_cover_doc(
        docs, title="The Broker", author="John Grisham"
    )
    assert picked is not None
    assert picked["cover_i"] == 555


def test_lookup_uses_picker_not_first_cover_hit():
    docs = [
        {
            "title": "A Cold Blooded Business",
            "author_name": ["Dana Stabenow"],
            "cover_i": 111,
            "language": ["eng"],
        },
        {
            "title": "The Solitaire Mystery",
            "author_name": ["Jostein Gaarder"],
            "cover_i": 222,
            "language": ["eng"],
        },
    ]

    class _Resp:
        def raise_for_status(self):
            return None

        def json(self):
            return {"docs": docs}

    class _Client:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    with (
        patch("app.openlibrary_client.ol_http_client", return_value=_Client()),
        patch("app.openlibrary_client.ol_get", return_value=_Resp()),
    ):
        keys = lookup_openlibrary_cover_keys(
            title="The Solitaire Mystery",
            author="Jostein Gaarder",
            isbn13=None,
        )
    assert keys.get("cover_id") == "222"
    assert "111" not in (keys.get("cover_url") or "")


@pytest.mark.asyncio
async def test_ensure_skips_german_isbn_cover_offline(test_store):
    from app.book_card_access import ensure_catalog_cover
    from app.covers import openlibrary_cover_url

    book = {
        "id": None,
        "title": "The Overstory",
        "author": "Richard Powers",
        "isbn13": "9783596703128",
        "cover_url": openlibrary_cover_url(isbn13="9783596703128"),
    }
    # Offline path must not keep / re-pin the German ISBN cover.
    url = await ensure_catalog_cover(test_store, book, persist=False, verify=False)
    assert url is None or "/isbn/9783596703128" not in (url or "")


@pytest.mark.asyncio
async def test_build_card_progress_then_fallback_on_slow_cover(test_store):
    """Slow cover lookup: status ping, then text card (no hang)."""
    import asyncio
    from unittest.mock import AsyncMock, patch

    phone = "+15550001111"
    await test_store.get_or_create_user(phone)
    async with test_store.connection() as conn:
        await conn.execute(
            """
            INSERT INTO books
                (id, goodreads_id, title, author, isbn13, genres, avg_rating,
                 page_count, description, embedding)
            VALUES (41901, 41901, 'The Partner', 'John Grisham', NULL, 'legal',
                    4.0, 300, 'thriller', ?)
            """,
            (b"\x00\x00\x00\x00",),
        )
        await conn.commit()
    await test_store.add_to_want_list(phone, 41901)

    async def _slow_cover(*_a, **_k):
        await asyncio.sleep(30)
        return "https://example.com/cover.jpg"

    row = {"id": 41901, "title": "The Partner", "author": "John Grisham"}
    mock_send = AsyncMock(return_value={"message_id": 1})
    with (
        patch(
            "app.book_card_access.ensure_catalog_cover",
            new=AsyncMock(side_effect=_slow_cover),
        ),
        patch("app.telegram_client.send_message", new=mock_send),
        patch(
            "app.book_card_access._COVER_PROGRESS_AFTER_S",
            0.05,
        ),
        patch(
            "app.book_card_access._COVER_ENRICH_BUDGET_S",
            0.15,
        ),
    ):
        from app.book_card_access import build_user_book_card

        card = await asyncio.wait_for(
            build_user_book_card(
                test_store,
                phone,
                row,
                enrich_cover=True,
                progress_chat_id=42,
            ),
            timeout=2.0,
        )
    assert card.title == "The Partner"
    assert card.has_cover is False
    assert "The Partner by John Grisham — cover image" in card.caption_plain
    mock_send.assert_awaited()
    assert "catalog" in mock_send.await_args.args[1].lower()
