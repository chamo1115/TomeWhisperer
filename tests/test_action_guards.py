"""Planner action guard corrections."""

from app.action_guards import apply_action_guards


def test_list_request_strips_spurious_log_read():
    actions, entities = apply_action_guards(
        "list read books",
        ["list", "log_read"],
        {"title": "Neuromancer"},
    )
    assert actions == ["list"]
    assert "title" in entities  # entities unchanged; log_read simply dropped
