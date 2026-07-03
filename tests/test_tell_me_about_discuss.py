"""Route 'Tell me about {title}' to discuss — not backlog recommend."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.usefixtures("bind_stores")

PHONE = "+15559999500"


@pytest.mark.asyncio
async def test_should_route_tell_me_about_dune_to_discuss(test_store):
    from app.discuss_utils import should_route_to_discuss

    assert await should_route_to_discuss(
        test_store,
        PHONE,
        "Tell me about Dune",
        "",
    )


@pytest.mark.asyncio
async def test_intake_routes_tell_me_about_dune_to_discuss(test_store):
    from app.nodes.intake import intake_node

    state = await intake_node(
        {
            "phone": PHONE,
            "user_msg": "Tell me about Dune",
            "conversation_context": "Want list >= 5.\n1. *Hyperion* by Dan Simmons",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["discuss"]
    assert state["intent"] == "discuss"


@pytest.mark.asyncio
async def test_redirect_skips_tell_me_about_for_catalog_rec(test_store):
    from app.discuss_utils import redirect_discuss_to_recommend_topic

    last_books = [{"id": 1, "title": "Hyperion", "author": "Dan Simmons"}]
    assert redirect_discuss_to_recommend_topic("Tell me about Dune", last_books) is None


@pytest.mark.asyncio
async def test_resolve_discuss_catalog_title_without_list(test_store):
    from app.discuss_utils import resolve_discuss_books

    books = await resolve_discuss_books(
        test_store,
        PHONE,
        "Tell me about Dune",
        last_rec_books=[],
    )
    assert len(books) == 1
    assert books[0]["title"] == "Dune"


@pytest.mark.asyncio
async def test_tell_me_about_want_list_title(test_store):
    from app.nodes.intake import intake_node

    await test_store.add_custom_want(PHONE, "The Master and Margarita", "Bulgakov")
    state = await intake_node(
        {
            "phone": PHONE,
            "user_msg": "Tell me about The Master and Margarita",
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["discuss"]
