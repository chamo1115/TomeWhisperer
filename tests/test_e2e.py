"""End-to-end user story tests for TomeWhisperer v0.1."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.graph import run_agent
from app.llm import BookNote, PlanOut, RecommendOut


PHONE = "+15551234567"

pytestmark = pytest.mark.usefixtures("bind_stores")


@pytest.mark.asyncio
async def test_us1_add_read_martian(test_store):
    """US1: 'I finished The Martian, loved it' -> logged + asks rec type."""
    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        mock_plan.return_value = (
            PlanOut(
                actions=["log_read"],
                entities={"title": "The Martian", "author": "Andy Weir", "sentiment": "loved"},
            ),
            False,
        )
        reply = await run_agent(PHONE, "I finished The Martian, loved it")

    assert "Martian" in reply
    assert "what should i read next" in reply.lower() or "mood" in reply.lower()

    read = await test_store.get_read_list(PHONE)
    assert len(read) == 1
    assert read[0]["title"] == "The Martian"
    assert read[0]["read_note"] == "loved it"
    assert read[0]["rating"] == 5


@pytest.mark.asyncio
async def test_us2_similar_scifi_rec(test_store):
    """US2: 'similar sci-fi' -> recommendations with valid book IDs."""
    from app.store import blob_to_embedding

    await test_store.add_to_read_list(PHONE, 1, rating=5)
    book = await test_store.get_book_by_id(2)
    query_vec = blob_to_embedding(book["embedding"])

    with (
        patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan,
        patch("app.nodes.recommend.recommend_books", new_callable=AsyncMock) as mock_rec,
        patch("app.nodes.retrieve.embed_text", return_value=query_vec),
    ):
        mock_plan.return_value = (PlanOut(actions=["recommend"], entities={}), False)
        mock_rec.return_value = (
            RecommendOut(
                intro="Since you liked The Martian, here are similar sci-fi picks.",
                book_ids=[2, 4],
                book_notes=[
                    BookNote(book_id=2, blurb="Hard sci-fi survival like The Martian."),
                    BookNote(book_id=4, blurb="Playful space adventure with clever humor."),
                ],
                follow_up="Want more like Andy Weir or something different?",
            ),
            False,
        )
        reply = await run_agent(PHONE, "similar sci-fi")

    assert "Project Hail Mary" in reply or "Hitchhiker" in reply
    assert "amazon.com" not in reply
    assert "Martian" in reply


@pytest.mark.asyncio
async def test_us3_add_first_to_want(test_store):
    """US3: 'add first' -> adds first recommended book to want list."""
    await test_store.log_interaction(
        phone=PHONE,
        user_msg="similar sci-fi",
        intent="rec",
        bot_msg="recs",
        book_ids_recommended=[2, 4],
    )

    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        mock_plan.return_value = (PlanOut(actions=["add_want"], entities={"ordinal": 1}), False)
        reply = await run_agent(PHONE, "add first")

    assert "Project Hail Mary" in reply
    want = await test_store.get_want_list(PHONE)
    assert len(want) == 1
    assert want[0]["title"] == "Project Hail Mary"


@pytest.mark.asyncio
async def test_us4_list_want(test_store):
    """US4: 'list' -> shows want list."""
    await test_store.add_to_want_list(PHONE, 2)

    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        mock_plan.return_value = (PlanOut(actions=["list"], entities={}), False)
        reply = await run_agent(PHONE, "list")

    assert "Project Hail Mary" in reply
    assert "Want List" in reply


@pytest.mark.asyncio
async def test_us5_help(test_store):
    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        mock_plan.return_value = (PlanOut(actions=["help"], entities={}), False)
        reply = await run_agent(PHONE, "help")

    assert "TomeWhisperer" in reply
    assert "finished" in reply.lower()


@pytest.mark.asyncio
async def test_us6_multi_book_batch_log(test_store):
    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        mock_plan.return_value = (
            PlanOut(
                actions=["log_read"],
                entities={
                    "multiple_books": True,
                    "book_titles": ["Dune", "The Martian"],
                },
            ),
            False,
        )
        reply = await run_agent(PHONE, "I read Dune and The Martian")

    assert "added" in reply.lower()
    assert "read list" in reply.lower()
    assert "one book at a time" not in reply.lower()


@pytest.mark.asyncio
async def test_us7_unknown_book_fallback(test_store):
    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        mock_plan.return_value = (
            PlanOut(actions=["log_read"], entities={"title": "Obscure Book XYZ"}),
            False,
        )
        reply = await run_agent(PHONE, "I finished Obscure Book XYZ")

    assert "noted" in reply.lower()


@pytest.mark.asyncio
async def test_compound_recommend_before_log_read(test_store):
    """Recommendations appear before read-list confirmation."""
    from app.store import blob_to_embedding

    book = await test_store.get_book_by_id(2)
    query_vec = blob_to_embedding(book["embedding"])

    with (
        patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan,
        patch("app.nodes.recommend.recommend_books", new_callable=AsyncMock) as mock_rec,
        patch("app.nodes.retrieve.embed_text", return_value=query_vec),
    ):
        mock_plan.return_value = (
            PlanOut(
                actions=["log_read", "recommend"],
                entities={
                    "finished_book": {"title": "The Martian", "author": "Andy Weir"},
                    "rec_query": "similar sci-fi",
                },
            ),
            False,
        )
        mock_rec.return_value = (
            RecommendOut(
                intro="You might enjoy these sci-fi adventures next.",
                book_ids=[2, 4],
                book_notes=[
                    BookNote(book_id=2, blurb="Hard sci-fi survival."),
                    BookNote(book_id=4, blurb="Playful space adventure."),
                ],
                follow_up="Want something lighter?",
            ),
            False,
        )
        reply = await run_agent(PHONE, "I finished The Martian, recommend similar sci-fi")

    rec_pos = reply.lower().find("project hail mary")
    log_pos = reply.lower().find("read list")
    assert rec_pos != -1
    assert log_pos != -1
    assert rec_pos < log_pos

    read = await test_store.get_read_list(PHONE)
    assert len(read) == 1
    assert read[0]["title"] == "The Martian"


@pytest.mark.asyncio
async def test_us8_vector_search_excludes_read(test_store):
    """US8: vector search excludes books already read."""
    import numpy as np

    from app.store import blob_to_embedding

    await test_store.add_to_read_list(PHONE, 1)
    await test_store.add_to_read_list(PHONE, 2)

    book = await test_store.get_book_by_id(3)
    assert book is not None
    query_vec = blob_to_embedding(book["embedding"])

    results = await test_store.vector_search(
        query_vec,
        exclude_ids={1, 2},
        top_k=5,
    )
    ids = {r["id"] for r in results}
    assert 1 not in ids
    assert 2 not in ids
    assert len(results) > 0


@pytest.mark.asyncio
async def test_validate_book_ids(test_store):
    await test_store.validate_book_ids([1, 2])
    with pytest.raises(ValueError, match="Invalid book_ids"):
        await test_store.validate_book_ids([99999])
