"""Tests for read-history taste and list vs recommend routing."""

from app.list_utils import looks_like_list_request
from app.taste import wants_rec_from_reading_history
from app.actions import _prefer_recommend_over_list


def test_use_read_list_to_recommend_is_not_list_request():
    msg = "Use my list of read books to recommend new ones."
    assert wants_rec_from_reading_history(msg)
    assert not looks_like_list_request(msg)


def test_prefer_recommend_over_list():
    actions = _prefer_recommend_over_list(
        "Use my list of read books to recommend new ones.",
        ["list", "recommend"],
    )
    assert actions == ["recommend"]


def test_prefer_recommend_when_only_list_wrong():
    actions = _prefer_recommend_over_list(
        "Use my read books to recommend something new",
        ["list"],
    )
    assert actions == ["recommend"]


def test_plain_list_still_works():
    assert looks_like_list_request("List my read books")
    assert not wants_rec_from_reading_history("List my read books")


def test_discuss_about_recommendation_is_not_history_rec():
    msg = "Is this recommendation still applicable for Daoism and Buddhism?"
    assert not wants_rec_from_reading_history(msg)


def test_recommend_new_ones_triggers_rec_heuristic():
    from app.intent_utils import looks_like_rec_request
    from app.actions import infer_actions_from_message

    msg = "Use my list of read books to recommend new ones."
    assert looks_like_rec_request(msg)
    assert infer_actions_from_message(msg, {}) == ["recommend"]
