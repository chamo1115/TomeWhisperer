"""M1.7 playtest routing — backlog default, phrase card, discuss stickiness."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.actions import infer_actions_from_message
from app.discuss_utils import (
    apply_discuss_override,
    looks_like_discuss_content,
    looks_like_discuss_followup,
    looks_like_rec_refinement_request,
    redirect_discuss_to_recommend_topic,
)
from app.intent_utils import looks_like_rec_request
from app.memory_retrieve import infer_recommend_mode, looks_like_backlog_rec_request
from app.nodes.intake import intake_node
from app.onboarding import format_import_confirmation, import_confirmation_follow_up, render_welcome
from app.taste import wants_rec_from_reading_history

pytestmark = pytest.mark.usefixtures("bind_stores")

CTX_WITH_RECS = """Recent conversation (oldest first):
User: recommend from my backlog
Bot: 1. *Notes from Underground* by Fyodor Dostoevsky
2. *The Stranger* by Albert Camus

Last recommendations (user may say 'add first', 'the second one', or ask about these):
1. id=1: Notes from Underground by Fyodor Dostoevsky
2. id=2: The Stranger by Albert Camus"""


# --- 1. Backlog default ---


@pytest.mark.parametrize(
    "msg",
    [
        "What should I read next?",
        "What book should I read next?",
        "What can I read next?",
        "Please recommend my next read",
    ],
)
def test_vague_next_read_defaults_to_backlog_with_populated_tbr(msg: str):
    assert not wants_rec_from_reading_history(msg)
    assert looks_like_backlog_rec_request(msg)
    assert infer_recommend_mode(msg, "", ["recommend"], want_count=15) == "backlog"


def test_explicit_read_history_still_routes_read_history():
    msg = "Use my list of read books to recommend new ones."
    assert wants_rec_from_reading_history(msg)
    assert infer_recommend_mode(msg, "", ["recommend"], want_count=15) == "read_history"


def test_explicit_catalog_still_routes_catalog_with_tbr():
    msg = "Recommend something new in sci-fi I haven't heard of"
    assert infer_recommend_mode(msg, "", ["recommend"], want_count=15) == "catalog"


def test_what_book_should_i_read_next_is_rec_not_discuss():
    msg = "What book should I read next?"
    assert looks_like_rec_request(msg)
    assert not looks_like_discuss_content(msg)
    assert not looks_like_discuss_followup(msg, CTX_WITH_RECS)
    actions = infer_actions_from_message(msg, {}, conversation_context=CTX_WITH_RECS)
    assert actions == ["recommend"]


@pytest.mark.asyncio
async def test_intake_b1_routes_recommend_with_prior_rec_context(test_store):
    phone = "+15559999410"
    for book_id in (1, 2, 3):
        await test_store.add_to_want_list(phone, book_id)
    ctx = CTX_WITH_RECS
    state = await intake_node(
        {
            "phone": phone,
            "user_msg": "What book should I read next?",
            "conversation_context": ctx,
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["recommend"]
    assert state.get("recommend_mode") == "backlog"


# --- 2. Playtest phrase card ---


def test_default_welcome_includes_playtest_phrases():
    text = render_welcome("default")
    assert "Try these (copy & paste)" in text
    assert "recommend from my backlog" in text
    assert "why did I save [title]?" in text
    assert "recommend something new" in text
    assert "help me find #1" in text
    assert "ships soon" not in text


def test_returning_welcome_mentions_lists_and_help():
    text = render_welcome("returning")
    assert "list read books" in text or "list want books" in text
    assert "help" in text.casefold()


def test_import_follow_up_includes_playtest_phrases():
    text = format_import_confirmation(count=3, list_type="want", notes_count=2)
    assert "recommend from my backlog" in text
    assert "You can paste want or read lists anytime." in text
    assert import_confirmation_follow_up() in text


# --- 3. Discuss vs rec stickiness ---


def test_reflect_question_stays_discuss():
    msg = "What will it make me reflect on?"
    assert looks_like_discuss_content(msg)
    assert looks_like_discuss_followup(msg, CTX_WITH_RECS)
    actions = infer_actions_from_message(msg, {}, conversation_context=CTX_WITH_RECS)
    assert actions == ["discuss"]


def test_tell_me_more_about_named_pick_not_redirected_to_rec():
    last_books = [{"title": "Notes from Underground"}]
    msg = "What might Notes from Underground make me reflect on?"
    assert redirect_discuss_to_recommend_topic(msg, last_books) is None
    assert looks_like_discuss_content(msg)


def test_adjust_recommend_refinement_routes_to_recommend():
    msg = "Short educative, adjust recommend"
    assert looks_like_rec_refinement_request(msg)
    ctx = CTX_WITH_RECS
    assert not looks_like_discuss_followup(msg, ctx)
    actions = apply_discuss_override(msg, ctx, ["discuss"])
    assert actions == ["recommend"]


def test_adjust_recommend_backlog_mode_with_tbr():
    msg = "Short educative, adjust recommend"
    assert infer_recommend_mode(msg, CTX_WITH_RECS, ["recommend"], want_count=12) == "backlog"


def test_why_pick_stays_discuss_after_backlog_rec():
    msg = "Why do you think I'll like #1?"
    assert looks_like_discuss_followup(msg, CTX_WITH_RECS)
    actions = infer_actions_from_message(msg, {}, conversation_context=CTX_WITH_RECS)
    assert actions == ["discuss"]


@pytest.mark.asyncio
async def test_intake_reflect_question_stays_discuss(test_store):
    phone = "+15559999400"
    await test_store.get_or_create_user(phone)
    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        from app.llm import PlanOut

        mock_plan.return_value = (
            PlanOut(actions=["discuss"], entities={}),
            False,
        )
        state = await intake_node(
            {
                "phone": phone,
                "user_msg": "What will it make me reflect on?",
                "conversation_context": CTX_WITH_RECS,
                "parse_fail": False,
                "book_ids_recommended": [],
            }
        )
    assert state["action_plan"] == ["discuss"]
    assert state["intent"] == "discuss"


@pytest.mark.asyncio
async def test_list_my_want_list_routes_to_list_not_backlog_rec(test_store):
    """Regression: 'want list' in display phrase must not trigger backlog recommend."""
    from app.pending_whisper_send import set_pending_whisper_send

    phone = "tg:5988752925"
    await set_pending_whisper_send(test_store, phone, "stale_token_abc")

    state = await intake_node(
        {
            "phone": phone,
            "user_msg": "list my want list",
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["list"]
    assert state["intent"] == "list"
    assert state.get("recommend_mode") is None

    from app.pending_whisper_send import get_pending_whisper_send

    assert await get_pending_whisper_send(test_store, phone) is None
