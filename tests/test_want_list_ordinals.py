"""Add-to-want by recommendation ordinal (first/second/third)."""

import pytest
from unittest.mock import AsyncMock, patch

from app.graph import run_agent
from app.llm import PlanOut
from app.want_list_log import (
    batch_add_wants_by_ordinals,
    parse_add_want_ordinals,
)

PHONE = "+15559990001"

pytestmark = pytest.mark.usefixtures("bind_stores")


def test_parse_add_want_ordinals_batch():
    assert parse_add_want_ordinals("add third and second") == [3, 2]


def test_parse_add_want_ordinals_single():
    assert parse_add_want_ordinals("add first") == [1]


def test_parse_add_want_ordinals_not_titles():
    assert parse_add_want_ordinals("add The Martian and Dune") == []


def test_parse_add_want_ordinals_the_second_one():
    assert parse_add_want_ordinals("add the second and third") == [2, 3]


@pytest.mark.asyncio
async def test_batch_add_wants_by_ordinals(test_store):
    await test_store.log_interaction(
        phone=PHONE,
        user_msg="recommend",
        intent="rec",
        bot_msg="recs",
        book_ids_recommended=[3, 4, 2],
    )
    result = await batch_add_wants_by_ordinals(test_store, PHONE, [3, 2])
    assert result.added == ["Project Hail Mary", "The Hitchhiker's Guide to the Galaxy"]
    assert not result.not_found

    want = await test_store.get_want_list(PHONE)
    titles = {b["title"] for b in want}
    assert "The Hitchhiker's Guide to the Galaxy" in titles
    assert "Project Hail Mary" in titles


@pytest.mark.asyncio
async def test_add_third_and_second_e2e(test_store):
    await test_store.log_interaction(
        phone=PHONE,
        user_msg="recommend more",
        intent="rec",
        bot_msg="recs",
        book_ids_recommended=[3, 4, 2],
    )

    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        mock_plan.return_value = (PlanOut(actions=["add_want"], entities={}), False)
        reply = await run_agent(PHONE, "add third and second")

    assert "All 2 books were added" in reply or "Added 2 book" in reply
    assert "Third Degree" not in reply
    assert "Not in catalog: second" not in reply

    want = await test_store.get_want_list(PHONE)
    titles = {b["title"] for b in want}
    assert "Project Hail Mary" in titles
    assert "The Hitchhiker's Guide to the Galaxy" in titles
    assert len(want) == 2
