"""M1.73.1 — Harden why / who / what-I-thought routing."""

from __future__ import annotations

from app.discuss_utils import (
    classify_discuss_intent,
    classify_discuss_submode,
    extract_saved_book_from_memory_query,
)
from app.intent_utils import looks_like_add_want_request, looks_like_rec_request
from app.memory_retrieve import looks_like_friend_rec_query, looks_like_memory_discuss_query
from app.prompts import get_discuss_system


def test_why_did_i_save_still_why_saved():
    msg = "Why did I save Anathem?"
    assert looks_like_memory_discuss_query(msg)
    assert classify_discuss_intent(msg) == "memory_query"
    assert classify_discuss_submode(msg, "memory_query") == "why_saved"
    assert extract_saved_book_from_memory_query(msg) == "Anathem"


def test_why_is_this_here_routes_why_saved():
    msg = "Why is Anathem on my want list?"
    assert looks_like_memory_discuss_query(msg)
    assert classify_discuss_intent(msg) == "memory_query"
    assert classify_discuss_submode(msg, "memory_query") == "why_saved"
    assert extract_saved_book_from_memory_query(msg) == "Anathem"


def test_who_recommended_title_not_friend_list_query():
    """Book-centric who ≠ 'What did Maya recommend?'"""
    msg = "Who recommended Anathem?"
    assert looks_like_memory_discuss_query(msg)
    assert not looks_like_friend_rec_query(msg)
    assert classify_discuss_intent(msg) == "memory_query"
    assert classify_discuss_submode(msg, "memory_query") == "who_recommended"
    assert extract_saved_book_from_memory_query(msg) == "Anathem"
    assert "WHO-RECOMMENDED MODE" in get_discuss_system(
        "memory_query", discuss_submode="who_recommended"
    )


def test_what_did_maya_recommend_still_friend_rec():
    msg = "What did Maya recommend?"
    assert looks_like_friend_rec_query(msg)
    assert classify_discuss_intent(msg) == "friend_rec_query"


def test_what_did_i_think_about_routes():
    msg = "What did I think about Dune?"
    assert looks_like_memory_discuss_query(msg)
    assert classify_discuss_intent(msg) == "memory_query"
    assert classify_discuss_submode(msg, "memory_query") == "what_i_thought"
    assert extract_saved_book_from_memory_query(msg) == "Dune"
    assert "WHAT-I-THOUGHT MODE" in get_discuss_system(
        "memory_query", discuss_submode="what_i_thought"
    )


def test_what_was_my_note_on_routes():
    msg = "What was my note on Circe?"
    assert classify_discuss_intent(msg) == "memory_query"
    assert classify_discuss_submode(msg, "memory_query") == "what_i_thought"
    assert extract_saved_book_from_memory_query(msg) == "Circe"


def test_signature_asks_not_stolen_by_rec_or_want():
    for msg in (
        "Why did I save Anathem?",
        "Who recommended Anathem?",
        "What did I think about Dune?",
    ):
        assert not looks_like_rec_request(msg)
        assert not looks_like_add_want_request(msg)
