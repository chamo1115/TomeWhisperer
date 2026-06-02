"""Tests for discuss follow-up detection."""

from app.actions import infer_actions_from_message
from app.discuss_utils import looks_like_discuss_followup
from app.intent_utils import looks_like_new_rec_request


CTX_WITH_RECS = """Recent conversation (oldest first):
User: recommend something
Bot: 1. *The Greek Myths* by Robin Waterfield

Last recommendations (user may say 'add first', 'the second one', or ask about these):
1. id=42: The Greek Myths by Robin Waterfield — retold myths"""


def test_philosophical_question_is_discuss_not_help():
    msg = "Does this book dive into the philosophical aspects of the stories or does it just tell them?"
    assert looks_like_discuss_followup(msg, CTX_WITH_RECS)
    actions = infer_actions_from_message(msg, {}, conversation_context=CTX_WITH_RECS)
    assert actions == ["discuss"]


def test_still_applicable_is_discuss_not_new_rec():
    msg = "Is this recommendation still applicable for Daoism and Buddhism?"
    assert not looks_like_new_rec_request(msg)
    assert looks_like_discuss_followup(msg, CTX_WITH_RECS)
    actions = infer_actions_from_message(msg, {}, conversation_context=CTX_WITH_RECS)
    assert actions == ["discuss"]


def test_also_read_sapiens_triggers_log_read():
    from app.actions import infer_actions_from_message
    from app.read_log import infer_finished_title

    msg = "I have also read Sapiens"
    assert infer_finished_title(msg) == "Sapiens"
    assert infer_actions_from_message(msg, {}) == ["log_read"]


def test_fresh_rec_request_still_works():
    msg = "Can you recommend something like Dune?"
    assert looks_like_new_rec_request(msg)
    assert not looks_like_discuss_followup(msg, CTX_WITH_RECS)


def test_new_topic_after_rejection_is_recommend_not_discuss():
    msg = (
        "hmm it seems cool but not super interesting. "
        "Are there any books that talk about how energy sources shaped human evolution?"
    )
    assert looks_like_new_rec_request(msg)
    assert not looks_like_discuss_followup(msg, CTX_WITH_RECS)
    actions = infer_actions_from_message(msg, {}, conversation_context=CTX_WITH_RECS)
    assert actions == ["recommend"]


def test_pages_question_about_second_pick_stays_discuss():
    msg = "The second one. How many pages does it have?"
    assert looks_like_discuss_followup(msg, CTX_WITH_RECS)
    actions = infer_actions_from_message(msg, {}, conversation_context=CTX_WITH_RECS)
    assert actions == ["discuss"]
