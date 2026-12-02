"""Discuss any saved want/read list title — not only last recommendations."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.usefixtures("bind_stores")


@pytest.mark.asyncio
async def test_should_route_discuss_want_list_book_without_rec(test_store):
    from app.discuss_utils import should_route_to_discuss
    from app.store import Store

    phone = "+15559999401"
    store = Store()
    await store.get_or_create_user(phone)
    await store.add_custom_want(phone, "Hyperion", "Dan Simmons", want_note="Epic sci-fi")

    assert await should_route_to_discuss(
        store,
        phone,
        "Tell me about Hyperion",
        "",
    )


@pytest.mark.asyncio
async def test_resolve_discuss_books_from_want_list(test_store):
    from app.discuss_utils import resolve_discuss_books

    phone = "+15559999402"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(
        phone,
        "River of Doubt",
        "Candice Millard",
        want_note="Martin recommended it",
    )

    books = await resolve_discuss_books(
        test_store,
        phone,
        "Why did I save River of Doubt?",
        last_rec_books=[],
    )
    assert len(books) == 1
    assert "River of Doubt" in books[0]["title"]
    assert "Martin recommended it" in books[0]["description"]


@pytest.mark.asyncio
async def test_resolve_discuss_prefers_want_list_over_stale_last_rec(test_store):
    from app.discuss_utils import resolve_discuss_books

    phone = "+15559999403"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(
        phone,
        "Hyperion",
        "Dan Simmons",
        want_note="Epic sci-fi",
    )

    last_rec = [
        {"id": 1, "title": "Dune", "author": "Frank Herbert", "description": "Sand"},
        {"id": 2, "title": "Foundation", "author": "Asimov", "description": "Empire"},
    ]
    books = await resolve_discuss_books(
        test_store,
        phone,
        "Tell me about Hyperion",
        last_rec_books=last_rec,
    )
    assert len(books) == 1
    assert "Hyperion" in books[0]["title"]


@pytest.mark.asyncio
async def test_will_i_like_named_want_not_hijacked_by_last_rec(test_store):
    """Card 'Will I like this?' must resolve the named Want title, not Anathem/#1."""
    from app.book_card_actions import like_utterance
    from app.discuss_utils import classify_discuss_intent, resolve_discuss_books

    phone = "+15559999499"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(
        phone,
        "The Solitaire Mystery",
        "Jostein Gaarder",
        want_note="Loved Sophie's World",
    )

    last_rec = [
        {"id": 147, "title": "Anathem", "author": "Neal Stephenson", "description": "Math monks"},
        {
            "id": 549,
            "title": "Tomorrow, and Tomorrow, and Tomorrow",
            "author": "Gabrielle Zevin",
            "description": "Games",
        },
    ]
    msg = like_utterance("The Solitaire Mystery")
    assert classify_discuss_intent(msg) == "justify_prior"
    books = await resolve_discuss_books(
        test_store,
        phone,
        msg,
        last_rec_books=last_rec,
    )
    assert len(books) == 1
    assert "Solitaire Mystery" in books[0]["title"]
    assert "Anathem" not in books[0]["title"]


@pytest.mark.asyncio
async def test_discuss_guard_allows_want_list_memory_reply(test_store):
    from app.observability import apply_discuss_guard

    reply = (
        "*Hyperion* is on your want list because you saved it for epic sci-fi worldbuilding."
    )
    allowed = [
        {
            "id": -1,
            "title": "Hyperion",
            "author": "Dan Simmons",
            "description": "Your saved note: Epic sci-fi",
        }
    ]
    guarded, triggered = apply_discuss_guard(
        reply,
        allowed,
        read_list=[],
        user_msg="Tell me about Hyperion",
    )
    assert not triggered
    assert guarded == reply
