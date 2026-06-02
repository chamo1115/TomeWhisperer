"""Unit tests for action plan prioritization."""

from app.actions import (
    coerce_plan_payload,
    infer_actions_from_message,
    normalize_actions,
    prioritize_actions,
    primary_legacy_intent,
)


def test_prioritize_recommend_before_log_read():
    plan = prioritize_actions(["log_read", "recommend"])
    assert plan == ["recommend", "log_read"]


def test_prioritize_discuss_before_backend():
    plan = prioritize_actions(["log_read", "discuss", "list"])
    assert plan == ["discuss", "list", "log_read"]


def test_normalize_dedupes():
    assert normalize_actions(["recommend", "recommend", "log_read"]) == ["recommend", "log_read"]


def test_primary_legacy_intent():
    assert primary_legacy_intent(["log_read", "recommend"]) == "add_read"
    assert primary_legacy_intent(["recommend", "log_read"]) == "rec"


def test_coerce_malformed_book_list_response():
    payload, malformed = coerce_plan_payload(
        {"options": ["The Road", "Beloved"], "entities": {}}
    )
    assert malformed is True
    assert payload["actions"] == []


def test_coerce_legacy_intent_field():
    payload, _malformed = coerce_plan_payload(
        {"intent": "rec", "entities": {"title": "Dune"}}
    )
    assert payload["actions"] == ["recommend"]


def test_infer_ishmael_compound_message():
    msg = "I finished Ishmael. Can you please recommend a similar book but less biblical?"
    plan = infer_actions_from_message(msg, {})
    assert plan == ["recommend", "log_read"]
