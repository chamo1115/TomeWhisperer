"""Tests for planner guard rails."""

from app.action_guards import apply_action_guards


def test_planner_log_read_overridden_by_remove_read():
    msg = 'delete "God Emperor of Dune" from my read list'
    actions, entities = apply_action_guards(
        msg,
        ["log_read"],
        {"title": "God Emperor of Dune", "finished_book": {"title": "God Emperor of Dune"}},
    )
    assert actions == ["remove_read"]
    assert entities.get("title") == "God Emperor of Dune"
    assert "finished_book" not in entities
