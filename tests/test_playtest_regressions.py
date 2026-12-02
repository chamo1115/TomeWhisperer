"""Playtest regressions from M1.7a memory-first validation."""

from __future__ import annotations

import pytest

from app.actions import infer_actions_from_message
from app.discuss_utils import (
    classify_discuss_intent,
    match_list_book_in_message,
    resolve_discuss_books,
)
from app.find_book_context import parse_discuss_pick_ordinal
from app.list_match_utils import title_matches_query
from app.read_log import (
    apply_chat_log_read_routing,
    infer_finished_title,
    looks_like_chat_single_log_read,
    message_mentions_read_log,
)

pytestmark = pytest.mark.usefixtures("bind_stores")

PHONE = "+15559999599"


def test_unicode_apostrophe_dnf_extracts_title():
    msg = "I didn\u2019t finish The last Book in the Universe because it was too boring"
    assert infer_finished_title(msg) == "The last Book in the Universe"
    assert looks_like_chat_single_log_read(msg)


def test_why_should_i_read_is_not_read_log():
    msg = "Why should I read The Art of War?"
    assert not message_mentions_read_log(msg)
    assert not looks_like_chat_single_log_read(msg)
    plan, _entities, applied = apply_chat_log_read_routing(msg, ["recommend"], {})
    assert applied is False


def test_mood_should_i_choose_is_not_read_log():
    msg = (
        "I'm exhausted tonight. Should I read Project Hail Mary "
        "or Doce cuentos peregrinos?"
    )
    assert not message_mentions_read_log(msg)
    assert not looks_like_chat_single_log_read(msg)
    _plan, _entities, applied = apply_chat_log_read_routing(msg, ["log_read"], {})
    assert applied is False
    assert infer_actions_from_message(msg, {}) == ["discuss"]
    assert classify_discuss_intent(msg) == "compare_backlog"


def test_past_tense_i_read_still_logs():
    msg = "I read Project Hail Mary last week"
    assert message_mentions_read_log(msg)
    assert looks_like_chat_single_log_read(msg)


def test_why_should_i_read_routes_to_discuss():
    msg = "Why should I read The Art of War?"
    assert infer_actions_from_message(msg, {}) == ["discuss"]
    assert classify_discuss_intent(msg) == "memory_query"


def test_art_of_war_title_matches_with_leading_the():
    assert title_matches_query("The Art of War", "Art of War")
    assert title_matches_query("Why did I save The Art of War?", "Art of War") is False
    rows = [{"title": "Art of War", "author": "Sun Tzu", "want_note": "strategy classic"}]
    row = match_list_book_in_message("Why did I save The Art of War?", rows)
    assert row is not None
    assert row["title"] == "Art of War"


def test_parse_discuss_pick_ordinal_hash_only():
    assert parse_discuss_pick_ordinal("Why do you think I'll like #1?") == 1
    assert parse_discuss_pick_ordinal("Tell me more about #3") == 3


def test_classify_why_like_hash_is_justify_prior():
    """Ordinal Will I like #N? is justify_prior (uses last_rec picks via ordinal resolve)."""
    assert classify_discuss_intent("Why do you think I'll like #1?") == "justify_prior"


@pytest.mark.asyncio
async def test_resolve_discuss_pick_three_from_last_rec(test_store):
    phone = PHONE
    await test_store.get_or_create_user(phone)
    last_rec = [
        {"id": 1, "title": "Dune", "author": "Herbert", "description": "Sand"},
        {"id": 2, "title": "Neuromancer", "author": "Gibson", "description": "Cyberspace"},
        {"id": 3, "title": "Distress", "author": "Stross", "description": "Nanotech"},
    ]
    books = await resolve_discuss_books(
        test_store,
        phone,
        "Why do you think I'll like #3?",
        last_rec_books=last_rec,
    )
    assert len(books) == 1
    assert books[0]["title"] == "Distress"


@pytest.mark.asyncio
async def test_resolve_discuss_east_of_eden_from_want_list(test_store):
    phone = PHONE
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(phone, "East of Eden", "Steinbeck", want_note="American epic")
    books = await resolve_discuss_books(
        test_store,
        phone,
        "Why do you think I'll like East of Eden?",
        last_rec_books=[{"id": 1, "title": "Dune", "author": "Herbert", "description": "Sand"}],
    )
    assert len(books) == 1
    assert books[0]["title"] == "East of Eden"
    assert "American epic" in books[0]["description"]


def test_want_list_paste_add_below_books_intro():
    from app.paste_import import parse_combined_import

    msg = """Add the below books to my want list:
Art of War
East of Eden
The Martian"""
    combined = parse_combined_import(msg)
    assert [e.fragment for e in combined.want_entries] == [
        "Art of War",
        "East of Eden",
        "The Martian",
    ]
    assert combined.read_entries == []


def test_discuss_guard_allows_ordinal_pick_question():
    from app.observability import apply_discuss_guard

    reply = (
        "Pick #1 works because it matches your interest in strategy, "
        "similar to Brothers Karamazov from your read list."
    )
    guarded, triggered = apply_discuss_guard(
        reply,
        [{"id": 1, "title": "Dune", "author": "Herbert"}],
        read_list=[{"title": "Brothers Karamazov"}],
        user_msg="Why do you think I'll like #1?",
    )
    assert not triggered
    assert guarded == reply


def test_add_want_not_list_when_readding_to_want_phrase():
    from app.actions import infer_actions_from_message
    from app.list_utils import looks_like_list_request

    msg = "add Art of War to my want to read list"
    assert not looks_like_list_request(msg)
    assert infer_actions_from_message(msg, {}) == ["add_want"]


@pytest.mark.asyncio
async def test_stop_reading_angela_dnf_discuss(test_store):
    phone = PHONE
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_read(
        phone,
        "Angela's Ashes",
        "Frank McCourt",
        rating=2,
        read_note="I couldn't connect with the author",
    )
    msg = "Why did I stop reading Angela's Ashes?"
    assert classify_discuss_intent(msg) == "memory_query"

    last_rec = [
        {"id": 1, "title": "Dune", "author": "Herbert", "description": "Sand"},
        {"id": 2, "title": "Neuromancer", "author": "Gibson", "description": "Cyberspace"},
    ]
    books = await resolve_discuss_books(test_store, phone, msg, last_rec_books=last_rec)
    assert len(books) == 1
    assert "Angela" in books[0]["title"]
    assert "couldn't connect" in books[0]["description"]

    from app.observability import apply_discuss_guard

    reply = "You stopped because you couldn't connect with the author's voice."
    guarded, triggered = apply_discuss_guard(
        reply,
        books,
        read_list=[{"title": "Angela's Ashes"}],
        user_msg=msg,
        discuss_intent="memory_query",
    )
    assert not triggered
    assert guarded == reply
