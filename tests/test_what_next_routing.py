"""WS-A — What next jobs bar must route to backlog recommend, never discuss."""

from __future__ import annotations

import pytest

from app.moment_nav import looks_like_non_book_capture_text, what_next_agent_message
from app.nodes.intake import intake_node
from app.observability import apply_discuss_guard
from app.telegram_routes import is_what_next_pinned_message


def test_what_next_message_is_pinned_and_non_book_capture():
    msg = what_next_agent_message()
    assert is_what_next_pinned_message(msg)
    assert is_what_next_pinned_message("What should I read next?")
    assert looks_like_non_book_capture_text(msg)


@pytest.mark.asyncio
async def test_intake_canonical_what_next_is_recommend_not_discuss(test_store):
    import app.nodes.intake as intake_mod

    intake_mod.store = test_store
    phone = "+15559999300"
    await test_store.get_or_create_user(phone)
    msg = what_next_agent_message()
    state = await intake_node(
        {
            "phone": phone,
            "user_msg": msg,
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["recommend"]
    assert state["intent"] == "rec"


def test_discuss_guard_skips_read_list_stub_for_what_next():
    reply = "Try Dune — you already finished Project Hail Mary."
    read_list = [{"title": "Project Hail Mary"}]
    guarded, triggered = apply_discuss_guard(
        reply,
        [],
        read_list=read_list,
        user_msg=what_next_agent_message(),
    )
    assert not triggered
    assert guarded == reply
