"""Routing guards — memory discuss must not trigger batch add-to-want."""

from __future__ import annotations

from app.discuss_utils import (
    classify_discuss_intent,
    extract_named_book_for_discuss,
    looks_like_justify_prior_pick,
    looks_like_saved_book_discuss_query,
)
from app.intent_utils import looks_like_add_want_request, looks_like_rec_request
from app.list_utils import looks_like_list_request
from app.memory_retrieve import apply_friend_whisper_attribution, looks_like_memory_discuss_query
from app.want_list_log import extract_want_titles_from_message, looks_like_batch_add_want


def test_why_did_i_save_klara_not_batch_add_want():
    msg = "why did I save klara and the sun?"
    assert not looks_like_add_want_request(msg)
    assert not looks_like_batch_add_want(msg, {})
    assert extract_want_titles_from_message(msg) == []


def test_why_did_i_save_kite_runner_not_add_want():
    msg = "Why did I save the Kite Runner?"
    assert not looks_like_add_want_request(msg)


def test_tell_me_more_about_saved_book_routes_to_discuss_not_rec():
    msg = "Tell me more about Klara and the Sun. Why is this a good next book for me?"
    assert looks_like_saved_book_discuss_query(msg)
    assert not looks_like_rec_request(msg)
    assert classify_discuss_intent(msg) == "memory_query"


def test_extract_named_book_for_discuss_stops_at_sentence():
    msg = "Tell me more about Klara and the Sun. Why is this a good next book for me?"
    assert extract_named_book_for_discuss(msg) == "Klara and the Sun"


def test_justify_prior_pick_with_read_history_routes_to_last_rec():
    msg = "Given my previous read books why do you think I'll like this?"
    assert looks_like_justify_prior_pick(msg)
    assert not looks_like_memory_discuss_query(msg)
    assert classify_discuss_intent(msg) == "justify_prior"


def test_justify_with_curly_apostrophe_and_ordinal():
    msg = "Given my previous read books why do you think I\u2019ll like #3?"
    assert looks_like_justify_prior_pick(msg)
    assert not looks_like_list_request(msg)
    assert classify_discuss_intent(msg) == "justify_prior"


def test_recommend_not_in_catalog_is_catalog_discovery():
    from app.memory_retrieve import (
        infer_recommend_mode,
        looks_like_explicit_catalog_request,
    )

    msg = "Recommend reads not in my catalog"
    assert looks_like_explicit_catalog_request(msg)
    assert infer_recommend_mode(msg, want_count=19, actions=["recommend"]) == "catalog"


def test_recommend_not_in_backlog_is_catalog_not_backlog():
    from app.memory_retrieve import (
        infer_recommend_mode,
        looks_like_backlog_rec_request,
        looks_like_explicit_catalog_request,
    )

    msg = "Recommend books not in my backlog"
    assert looks_like_explicit_catalog_request(msg)
    assert not looks_like_backlog_rec_request(msg)
    assert infer_recommend_mode(msg, want_count=19, actions=["recommend"]) == "catalog"


def test_recommend_outside_of_my_backlog_is_catalog():
    from app.memory_retrieve import (
        infer_recommend_mode,
        looks_like_backlog_rec_request,
        looks_like_explicit_catalog_request,
    )

    msg = "Recommend books outside of my backlog"
    assert looks_like_explicit_catalog_request(msg)
    assert not looks_like_backlog_rec_request(msg)
    assert infer_recommend_mode(msg, want_count=15, actions=["recommend"]) == "catalog"


def test_list_utils_does_not_steal_justify_query():
    from app.list_utils import looks_like_list_request

    msg = "Given my previous read books why do you think I'll like Project Hail Mary?"
    assert not looks_like_list_request(msg)


def test_list_tbr_does_not_recursion_error():
    assert not looks_like_memory_discuss_query("list my TBR")


def test_apply_friend_whisper_attribution_rewrites_you_noted():
    books = [
        {
            "title": "The Kite Runner",
            "description": (
                'Friend recommendation from Simon (whisper): "Heavy but beautiful — '
                'reminded me why you liked Demon Copperhead\'s perspective."'
            ),
        }
    ]
    bad = (
        "You noted that it was heavy but beautiful when you saved this book. "
        "It fits your taste for emotional literary fiction."
    )
    fixed = apply_friend_whisper_attribution(bad, books)
    assert "*Simon* thinks you'll like *The Kite Runner*" in fixed
    assert "you noted" not in fixed.lower()
    assert "Demon Copperhead" in fixed or "heavy but beautiful" in fixed.lower()
