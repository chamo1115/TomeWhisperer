"""Backlog recommendation formatting and session behavior."""

from __future__ import annotations

from app.formatting import _sanitize_backlog_follow_up, format_backlog_recommendations
from app.llm import BacklogPickNote, BacklogRecommendOut
from app.observability import apply_discuss_guard


def test_sanitize_backlog_follow_up_strips_add_want():
    assert "want list" not in _sanitize_backlog_follow_up(
        "Should I add #1 to your want list?"
    ).lower()


def test_format_backlog_uses_want_list_footer():
    out = BacklogRecommendOut(
        intro="From your saved list:",
        pick_keys=["custom:0"],
        pick_notes=[BacklogPickNote(candidate_key="custom:0", blurb="You noted this for a deep commodity dive.")],
        follow_up="Should I add this to your want list?",
    )
    candidates = [
        {
            "key": "custom:0",
            "title": "The World for Sale",
            "author": "Javier Blas",
        }
    ]
    text = format_backlog_recommendations(out, candidates)
    assert "already on your want list" in text.lower()
    assert "add first" not in text.lower()
    assert "tell you more" in text.lower()


def test_discuss_guard_allows_backlog_pick_title_variant():
    reply = (
        "The World for Sale fits because your note mentions wanting a deep commodity read."
    )
    allowed = [{"id": -1, "title": "The World for Sale", "author": "Javier Blas"}]
    user_msg = "Why do you think The World For Sale fits my mood?"

    guarded, triggered = apply_discuss_guard(
        reply,
        allowed,
        read_list=[],
        user_msg=user_msg,
    )
    assert not triggered
    assert guarded == reply
