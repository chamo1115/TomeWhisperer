"""Phase 0 regression tests (routing + batch behaviors)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

pytestmark = pytest.mark.usefixtures("bind_stores")

from app.actions import infer_actions_from_message
from app.discuss_utils import looks_like_alternate_rec_request, looks_like_discuss_followup
from app.list_utils import looks_like_list_request
from app.multi_book_log import extract_book_titles_from_message, looks_like_multi_book_log
from app.want_list_utils import looks_like_remove_want_request

CTX_REC = """Recent conversation:
Bot: 1. *Early Latin America* by Marie Arana

Last recommendations:
1. id=10: Early Latin America
"""


def test_multi_book_title_extraction():
    msg = "I read Dune, The Martian, and Project Hail Mary"
    titles = extract_book_titles_from_message(msg)
    assert len(titles) == 3
    assert set(titles) == {"Dune", "The Martian", "Project Hail Mary"}
    assert looks_like_multi_book_log(msg, {})


def test_read_and_and_contrast_tail_splits_two_finished_books():
    """Simon's playtest: 'I read red rising and golden sun. The rest I have not read…'"""
    msg = (
        "I read red rising and golden sun. The rest I have not read. "
        "I am in the process of reading morning star"
    )
    titles = extract_book_titles_from_message(msg)
    assert len(titles) == 2
    assert titles[0].lower() == "red rising"
    assert titles[1].lower() == "golden sun"
    assert looks_like_multi_book_log(msg, {})
    from app.read_log import looks_like_chat_single_log_read

    assert not looks_like_chat_single_log_read(msg)


def test_more_options_routes_recommend():
    msg = "Can you give me more options?"
    assert looks_like_alternate_rec_request(msg)
    actions = infer_actions_from_message(msg, {}, conversation_context=CTX_REC)
    assert actions == ["recommend"]
    assert not looks_like_discuss_followup(msg, CTX_REC)


def test_list_books_read_not_discuss():
    msg = "Can you list books I've read?"
    assert infer_actions_from_message(msg, {}) == ["list"]
    assert not looks_like_discuss_followup(msg, CTX_REC)


def test_what_book_next_from_completed_list_is_recommend():
    from app.taste import wants_rec_from_reading_history

    msg = "What book should I read next based on my current completed list?"
    assert wants_rec_from_reading_history(msg)
    assert infer_actions_from_message(msg, {}) == ["recommend"]
    assert not looks_like_list_request(msg)


def test_stay_away_from_dune_sets_avoid():
    from app.rec_constraints import infer_avoid_from_message, infer_rec_constraints

    msg = "Lets stay away from Dune books right now. Can you give me another recommendation?"
    assert "dune" in infer_avoid_from_message(msg).lower()
    entities = infer_rec_constraints(msg, {})
    assert "dune" in (entities.get("rec_avoid") or "").lower()


def test_remove_read_heuristic():
    from app.read_list_utils import looks_like_remove_read_request

    assert looks_like_remove_read_request("delete Dune from my read list")
    actions = infer_actions_from_message("remove Dune from read list", {})
    assert "remove_read" in actions


def test_remove_want_heuristic():
    assert looks_like_remove_want_request("delete from my want list")
    assert looks_like_remove_want_request("remove The Outsider from want list")
    actions = infer_actions_from_message("remove first from want list", {})
    assert "remove_want" in actions


def test_bolivar_discuss_redirect_topic():
    from app.discuss_utils import redirect_discuss_to_recommend_topic

    allowed = [{"title": "Early Latin America", "author": "Marie Arana"}]
    topic = redirect_discuss_to_recommend_topic(
        "Can you tell me about Bolivar?",
        allowed,
    )
    assert topic is None


@pytest.mark.asyncio
async def test_multi_book_batch_log_reply(test_store):
    from app.graph import run_agent
    from app.llm import PlanOut

    phone = "+15559999002"
    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        mock_plan.return_value = (
            PlanOut(
                actions=["log_read"],
                entities={
                    "multiple_books": True,
                    "book_titles": ["The Martian", "Dune"],
                },
            ),
            False,
        )
        reply = await run_agent(phone, "I read The Martian and Dune")

    assert "2 books were added" in reply.lower() or "all 2" in reply.lower()
    read = await test_store.get_read_list(phone)
    assert len(read) >= 1


@pytest.mark.asyncio
async def test_remove_want_by_ordinal(test_store):
    from app.graph import run_agent
    from app.llm import PlanOut

    phone = "+15559999003"
    await test_store.add_to_want_list(phone, 2)
    await test_store.add_to_want_list(phone, 3)

    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        mock_plan.return_value = (
            PlanOut(actions=["remove_want"], entities={"ordinal": 1}),
            False,
        )
        reply = await run_agent(phone, "remove first from want list")

    assert "removed" in reply.lower()
    want = await test_store.get_want_list(phone)
    assert len(want) == 1
    assert want[0]["title"] == "Dune"
