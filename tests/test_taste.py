"""Tests for read-history taste and list vs recommend routing."""

import pytest

from app.list_utils import looks_like_list_request
from app.nodes.intake import intake_node
from app.onboarding import looks_like_paste_import
from app.taste import mentions_want_backlog_for_rec, wants_rec_from_reading_history
from app.actions import _prefer_recommend_over_list

pytestmark = pytest.mark.usefixtures("bind_stores")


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


# --- List vs import routing ---


PROSE_INTRO_PASTE = (
    "Books I've read recently:\n"
    "Dune\n"
    "Hyperion\n"
    "Foundation"
)


def test_list_request_not_triggered_on_import_intro():
    from app.list_utils import looks_like_list_request

    assert not looks_like_list_request(PROSE_INTRO_PASTE)
    assert looks_like_paste_import(PROSE_INTRO_PASTE)


@pytest.mark.asyncio
async def test_intake_routes_prose_intro_to_import_not_list(test_store):
    state = await intake_node(
        {
            "phone": "+15559999150",
            "user_msg": PROSE_INTRO_PASTE,
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["import_reads"]
    assert state["intent"] == "add_read"
    assert len(state["entities"]["import_titles"]) == 3


def test_plain_list_still_works():
    assert looks_like_list_request("List my read books")
    assert not wants_rec_from_reading_history("List my read books")


def test_discuss_about_recommendation_is_not_history_rec():
    msg = "Is this recommendation still applicable for Daoism and Buddhism?"
    assert not wants_rec_from_reading_history(msg)


def test_want_list_rec_is_not_read_history():
    msg = "can you recommend from my want list?"
    assert not wants_rec_from_reading_history(msg)
    assert mentions_want_backlog_for_rec(msg)


def test_recommend_new_ones_triggers_rec_heuristic():
    from app.intent_utils import looks_like_rec_request
    from app.actions import infer_actions_from_message

    msg = "Use my list of read books to recommend new ones."
    assert looks_like_rec_request(msg)
    assert infer_actions_from_message(msg, {}) == ["recommend"]
