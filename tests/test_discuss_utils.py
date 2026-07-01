"""Tests for discuss follow-up detection."""

from app.actions import infer_actions_from_message
from app.discuss_utils import (
    looks_like_alternate_rec_request,
    looks_like_discuss_content,
    looks_like_discuss_continuation_question,
    looks_like_discuss_followup,
)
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


def test_tropes_question_stays_discuss_not_recommend():
    msg = (
        "What tropes and other qualities does this book have "
        "that align with my reading profile?"
    )
    assert not looks_like_alternate_rec_request(msg)
    assert looks_like_discuss_followup(msg, CTX_WITH_RECS)
    actions = infer_actions_from_message(msg, {}, conversation_context=CTX_WITH_RECS)
    assert actions == ["discuss"]


def test_other_books_like_this_one_is_alternate_rec_not_discuss():
    msg = "Are there any other books about survival and moral choices like this one?"
    assert looks_like_alternate_rec_request(msg)
    assert not looks_like_discuss_content(msg)
    actions = infer_actions_from_message(msg, {}, conversation_context=CTX_WITH_RECS)
    assert actions == ["recommend"]


def test_what_about_named_pick_stays_discuss():
    msg = "What about Tanequil makes you think I'll like it?"
    assert looks_like_discuss_followup(msg, CTX_WITH_RECS)
    actions = infer_actions_from_message(msg, {}, conversation_context=CTX_WITH_RECS)
    assert actions == ["discuss"]


def test_audiobook_pick_question_is_discuss_not_find_book():
    msg = "Would the second pick work as an audiobook?"
    from app.find_book_utils import looks_like_find_book_request

    assert looks_like_discuss_content(msg)
    assert not looks_like_find_book_request(msg)
    actions = infer_actions_from_message(msg, {}, conversation_context=CTX_WITH_RECS)
    assert actions == ["discuss"]


def test_tell_me_more_about_book_ordinal_is_discuss_not_recommend():
    msg = "tell me more about book 3"
    from app.discuss_utils import redirect_discuss_to_recommend_topic

    assert looks_like_discuss_content(msg)
    assert not redirect_discuss_to_recommend_topic(msg, [{"title": "The Greek Myths"}])
    actions = infer_actions_from_message(msg, {}, conversation_context=CTX_WITH_RECS)
    assert actions == ["discuss"]


def test_light_inspiring_followup_not_new_rec():
    msg = (
        "I'm hoping that the book will be light but also inspiring enough "
        "to motivate me to embark on another heavy read. Can this do that?"
    )
    assert not looks_like_alternate_rec_request(msg)
    assert not looks_like_new_rec_request(msg)
    assert looks_like_discuss_content(msg)


def test_biography_choice_question_not_paste_import():
    from app.paste_import import looks_like_paste_import

    msg = (
        "Which biography should I choose first? I want the individual that you think "
        "will teach me the most (e.g. Leonardo Davincci, Steve Jobs, Benjamin Franklin, etc)"
    )
    assert looks_like_discuss_continuation_question(msg)
    assert not looks_like_paste_import(msg)


def test_help_me_find_ordinal_not_discuss():
    from app.find_book_utils import looks_like_find_book_request

    msg = "help me find #1"
    assert looks_like_find_book_request(msg)
    assert not looks_like_discuss_content(msg)
