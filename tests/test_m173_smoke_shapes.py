"""M1.73.6 — smoke shapes S1/S2/S3 (generalize beyond multi-friend Anathem)."""

from __future__ import annotations

import pytest

from app.book_whispers import create_book_whisper
from app.discuss_utils import classify_discuss_intent, classify_discuss_submode, resolve_discuss_books
from app.memory_retrieve import (
    build_memory_context_for_book,
    ensure_memory_raw_section,
    extract_friend_whispers_from_description,
)
from app.whisper_redeem import redeem_whisper

pytestmark = pytest.mark.usefixtures("bind_stores")


@pytest.mark.asyncio
async def test_s1_only_your_note_no_invented_friends(test_store):
    """S1 — want with user note only; Why/What-I-thought never invent friends."""
    phone = "tg:m173_s1"
    title = "Only Note Book"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(
        phone, title, "Test Author", want_note="bought after the bookstore talk"
    )

    for ask in (
        f"Why did I save {title}?",
        f"What did I think about {title}?",
    ):
        books = await resolve_discuss_books(test_store, phone, ask)
        assert len(books) == 1
        assert title in books[0]["title"]
        desc = books[0]["description"]
        assert "bought after the bookstore talk" in desc
        assert "Your note" in desc or "you wrote" in desc.lower()
        assert extract_friend_whispers_from_description(desc) == []
        assert "Friend recommendations" not in desc

        sub = classify_discuss_submode(ask, classify_discuss_intent(ask))
        assembled = ensure_memory_raw_section(
            f"**Synthesis**\nPlaceholder.\n\n**About this book**\nA short blurb.",
            books,
            discuss_submode=sub,
        )
        assert "bought after the bookstore talk" in assembled
        assert "*Maya*" not in assembled
        assert "A friend" not in assembled or "no friend" in assembled.lower()


@pytest.mark.asyncio
async def test_s2_one_friend_exactly(test_store):
    """S2 — single whisper; Who/Why cite exactly one friend, not as user note."""
    phone = "tg:m173_s2"
    title = "One Friend Smoke Book"
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:s2-friend",
        sender_display_name="Casey",
        sender_note="perfect for a rainy weekend",
        source="want_list",
        custom_title=title,
        custom_author="Someone",
    )
    await redeem_whisper(test_store, row["whisper_token"], recipient_phone=phone)

    for ask in (f"Who recommended {title}?", f"Why did I save {title}?"):
        books = await resolve_discuss_books(test_store, phone, ask)
        assert len(books) == 1
        desc = books[0]["description"]
        friends = extract_friend_whispers_from_description(desc)
        assert len(friends) == 1
        assert friends[0][0] == "Casey"
        assert "perfect for a rainy weekend" in friends[0][1]
        assert "Your note" not in desc

        sub = classify_discuss_submode(ask, classify_discuss_intent(ask))
        assembled = ensure_memory_raw_section(
            "**Synthesis**\nCasey recommended this.\n\n**About this book**\nCozy fiction.",
            books,
            discuss_submode=sub,
        )
        assert assembled.count("perfect for a rainy weekend") == 1
        assert "*Casey*" in assembled
        assert "3 friends" not in assembled.lower()


@pytest.mark.asyncio
async def test_s3_custom_title_want_resolves_without_wrong_book(test_store):
    """S3 — custom want (no catalog id) + friend by custom_title; no latest-read fallback."""
    phone = "tg:m173_s3"
    title = "Custom Title Smoke Tomes"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_read(
        phone, "Foundation", "Asimov", rating=5, read_note="loved it"
    )
    await test_store.add_custom_want(phone, title, "Unknown Author", want_note=None)

    whisper = await create_book_whisper(
        test_store,
        sender_user_id="tg:s3-friend",
        sender_display_name="Riley",
        sender_note="weird and wonderful",
        source="want_list",
        custom_title=title,
    )
    await redeem_whisper(test_store, whisper["whisper_token"], recipient_phone=phone)

    ask = f"Why did I save {title}?"
    books = await resolve_discuss_books(test_store, phone, ask)
    assert len(books) == 1
    assert title in books[0]["title"]
    assert "Foundation" not in books[0]["title"]

    want = await test_store.get_want_list(phone)
    row = next(r for r in want if title.lower() in (r.get("title") or "").lower())
    assert row.get("id") is None  # custom path
    ctx = await build_memory_context_for_book(test_store, phone, row)
    assert "Riley" in ctx
    assert "weird and wonderful" in ctx
    assert "Your note" not in ctx
    assert "Foundation" not in ctx
