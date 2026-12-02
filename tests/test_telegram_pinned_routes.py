"""WS-E — Pinned Telegram routes bypass planner where buttons define intent."""

from __future__ import annotations

from app.telegram_routes import (
    is_what_next_pinned_message,
    pinned_card_discuss_actions,
    what_next_agent_message,
)


def test_what_next_pinned_message():
    assert is_what_next_pinned_message(what_next_agent_message())


def test_pinned_card_discuss_includes_who():
    actions = pinned_card_discuss_actions()
    assert "who_recommended" in actions
    assert "memory" in actions
    assert "will_like" in actions
