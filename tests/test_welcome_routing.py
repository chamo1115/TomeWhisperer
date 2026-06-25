"""M1.68 Phase 3 — welcome routing (intake + action_runner)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.action_runner import run_action_plan
from app.nodes.intake import intake_node
from app.onboarding import (
    ONBOARDING_WELCOME_SENT_KEY,
    is_new_user,
    is_start_command,
    normalize_telegram_start,
    render_welcome,
    resolve_welcome_routing,
)

pytestmark = pytest.mark.usefixtures("bind_stores")


def test_is_start_command():
    assert is_start_command("/start")
    assert is_start_command("/start@TomeWhispererBot")
    assert not is_start_command("hi")


def test_normalize_telegram_start():
    assert normalize_telegram_start("/start@TomeWhispererBot") == "/start"
    assert normalize_telegram_start("hello") == "hello"


@pytest.mark.asyncio
async def test_resolve_welcome_first_greeting(test_store):
    phone = "+15559999200"
    assert await resolve_welcome_routing(test_store, phone, "hi") == "default"


@pytest.mark.asyncio
async def test_resolve_welcome_returning_start(test_store):
    phone = "+15559999201"
    await test_store.get_or_create_user(phone)
    await test_store.log_interaction(phone, user_msg="hi", intent="welcome", bot_msg="menu")
    profile = {ONBOARDING_WELCOME_SENT_KEY: "2026-01-01T00:00:00+00:00"}
    await test_store.update_profile(phone, profile)
    assert await resolve_welcome_routing(test_store, phone, "/start") == "returning"


@pytest.mark.asyncio
async def test_resolve_welcome_stale_flag_still_gets_full_menu_on_start(test_store):
    """Fresh user with orphaned welcome_sent flag still sees full menu on /start."""
    phone = "+15559999203"
    await test_store.get_or_create_user(phone)
    await test_store.update_profile(
        phone,
        {ONBOARDING_WELCOME_SENT_KEY: "2026-01-01T00:00:00+00:00"},
    )
    assert await is_new_user(test_store, phone) is True
    assert await resolve_welcome_routing(test_store, phone, "/start") == "default"


@pytest.mark.asyncio
async def test_resolve_welcome_returning_hi_falls_through(test_store):
    phone = "+15559999202"
    await test_store.get_or_create_user(phone)
    profile = {ONBOARDING_WELCOME_SENT_KEY: "2026-01-01T00:00:00+00:00"}
    await test_store.update_profile(phone, profile)
    assert await resolve_welcome_routing(test_store, phone, "hi") is None


@pytest.mark.asyncio
async def test_intake_routes_hi_to_welcome(test_store):
    state = await intake_node(
        {
            "phone": "+15559999210",
            "user_msg": "hi",
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["welcome"]
    assert state["intent"] == "welcome"
    assert state["entities"]["welcome_variant"] == "default"


@pytest.mark.asyncio
async def test_intake_finished_book_not_welcome(test_store):
    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        from app.llm import PlanOut

        mock_plan.return_value = (
            PlanOut(actions=["log_read"], entities={"title": "Dune"}),
            False,
        )
        state = await intake_node(
            {
                "phone": "+15559999211",
                "user_msg": "I finished The Martian",
                "conversation_context": "",
                "parse_fail": False,
                "book_ids_recommended": [],
            }
        )
    assert state["action_plan"] == ["log_read"]
    assert state["intent"] == "add_read"


@pytest.mark.asyncio
async def test_intake_find_book_not_welcome(test_store):
    state = await intake_node(
        {
            "phone": "+15559999212",
            "user_msg": "help me find Dune",
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["find_book"]


@pytest.mark.asyncio
async def test_intake_returning_hi_uses_planner(test_store):
    phone = "+15559999213"
    await test_store.get_or_create_user(phone)
    await test_store.update_profile(
        phone,
        {ONBOARDING_WELCOME_SENT_KEY: "2026-01-01T00:00:00+00:00"},
    )
    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        from app.llm import PlanOut

        mock_plan.return_value = (PlanOut(actions=["help"], entities={}), False)
        state = await intake_node(
            {
                "phone": phone,
                "user_msg": "hi",
                "conversation_context": "",
                "parse_fail": False,
                "book_ids_recommended": [],
            }
        )
    mock_plan.assert_awaited_once()
    assert state["action_plan"] == ["help"]


@pytest.mark.asyncio
async def test_intake_returning_start_short_ack(test_store):
    phone = "+15559999214"
    await test_store.get_or_create_user(phone)
    await test_store.log_interaction(phone, user_msg="hi", intent="welcome", bot_msg="menu")
    await test_store.update_profile(
        phone,
        {ONBOARDING_WELCOME_SENT_KEY: "2026-01-01T00:00:00+00:00"},
    )
    state = await intake_node(
        {
            "phone": phone,
            "user_msg": "/start",
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["welcome"]
    assert state["entities"]["welcome_variant"] == "returning"


@pytest.mark.asyncio
async def test_run_welcome_default_marks_sent(test_store):
    phone = "+15559999220"
    reply, _ = await run_action_plan(
        {
            "phone": phone,
            "user_msg": "hi",
            "action_plan": ["welcome"],
            "entities": {"welcome_variant": "default"},
            "read_list": [],
        },
        test_store,
    )
    assert "TomeWhisperer" in reply
    assert "Import" in reply
    user = await test_store.get_or_create_user(phone)
    assert user["profile_json"].get(ONBOARDING_WELCOME_SENT_KEY)


@pytest.mark.asyncio
async def test_run_welcome_returning_is_short(test_store):
    phone = "+15559999221"
    reply, _ = await run_action_plan(
        {
            "phone": phone,
            "user_msg": "/start",
            "action_plan": ["welcome"],
            "entities": {"welcome_variant": "returning"},
            "read_list": [],
        },
        test_store,
    )
    assert reply == render_welcome("returning")


@pytest.mark.asyncio
async def test_intake_what_should_i_read_next_is_recommend_not_discuss(test_store):
    phone = "+15559999230"
    await test_store.add_to_read_list(phone, 1)
    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        from app.llm import PlanOut

        mock_plan.return_value = (
            PlanOut(actions=["recommend"], entities={"rec_want": "next read"}),
            False,
        )
        state = await intake_node(
            {
                "phone": phone,
                "user_msg": "What should I read next?",
                "conversation_context": "",
                "parse_fail": False,
                "book_ids_recommended": [],
            }
        )
    assert state["action_plan"] == ["recommend"]
    assert state["intent"] == "rec"
    mock_plan.assert_awaited_once()


@pytest.mark.asyncio
async def test_should_route_to_discuss_false_after_find_book_for_rec_ask(test_store):
    from app.discuss_utils import should_route_to_discuss
    from app.find_book_context import record_find_book
    from app.acquisition_links import BookAcquisitionTarget

    phone = "+15559999231"
    await record_find_book(
        test_store,
        phone,
        BookAcquisitionTarget(title="Dune", author="Herbert", book_id=None),
        from_ordinal=None,
        rec_book_ids=[],
    )
    routed = await should_route_to_discuss(
        test_store,
        phone,
        "What should I read next?",
        "",
    )
    assert routed is False
