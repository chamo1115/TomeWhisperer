"""M1.696 Phase 4.2 — friend recommendation memory on whisper redeem."""

from __future__ import annotations

import pytest

from app.book_whispers import create_book_whisper
from app.discuss_utils import classify_discuss_intent, resolve_discuss_books
from app.memory_retrieve import (
    extract_friend_name_from_query,
    friend_name_matches,
    list_friend_recs,
    looks_like_friend_rec_query,
)
from app.reading_events import EVENT_RECOMMENDED_BY_FRIEND
from app.whisper_redeem import WhisperRedeemStatus, redeem_whisper

pytestmark = pytest.mark.usefixtures("bind_stores")

SENDER = "tg:111"
RECIPIENT = "tg:999"


def test_friend_rec_query_detection():
    assert looks_like_friend_rec_query("What did Alex recommend?")
    assert looks_like_friend_rec_query("What books has Fabio recommended?")
    assert extract_friend_name_from_query("What did Aurelio recommend?") == "Aurelio"
    assert not looks_like_friend_rec_query("Why did I save Dune?")


def test_which_books_did_elena_recommend_is_friend_rec_not_tbr():
    """Playtest: 'Which books…' must not fall through to backlog recommend."""
    from app.actions import infer_actions_from_message
    from app.intent_utils import looks_like_rec_request

    msg = "Which books did Elena recommend?"
    assert looks_like_friend_rec_query(msg)
    assert extract_friend_name_from_query(msg) == "Elena"
    assert classify_discuss_intent(msg) == "friend_rec_query"
    assert not looks_like_rec_request(msg)
    assert infer_actions_from_message(msg, {}) == ["discuss"]


def test_friend_name_matches_partial():
    assert friend_name_matches("Fabio", "Fabo")
    assert friend_name_matches("Aurelio Miranda", "aurelio")
    assert not friend_name_matches("Simon", "Fabio")


def test_classify_discuss_intent_friend_rec():
    assert classify_discuss_intent("What did Alex recommend?") == "friend_rec_query"
    assert classify_discuss_intent("Which books did Elena recommend?") == "friend_rec_query"


@pytest.mark.asyncio
async def test_resolve_sender_display_name_from_user_profile(test_store):
    from app.memory_retrieve import resolve_sender_display_name

    phone = "tg:8833180999"
    await test_store.get_or_create_user(phone)
    await test_store.update_profile(
        phone,
        {"telegram_first_name": "Simon", "display_name": "Simon"},
    )
    assert await resolve_sender_display_name(test_store, phone) == "Simon"


@pytest.mark.asyncio
async def test_resolve_sender_display_name_falls_back_to_whisper(test_store):
    from app.memory_retrieve import resolve_sender_display_name
    from app.book_whispers import create_book_whisper

    sender = "tg:playtest-elena"
    await create_book_whisper(
        test_store,
        sender_user_id=sender,
        sender_display_name="Elena",
        sender_note="great literary pick for you",
        source="catalog",
        book_id=1,
    )
    assert await resolve_sender_display_name(test_store, sender) == "Elena"


@pytest.mark.asyncio
async def test_redeem_writes_friend_recommendation_and_event(test_store):
    row = await create_book_whisper(
        test_store,
        sender_user_id=SENDER,
        sender_display_name="Aurelio",
        sender_note="mind blowing sci fi epic here",
        source="read_list",
        custom_title="Hyperion",
        custom_author="Dan Simmons",
    )

    result = await redeem_whisper(
        test_store,
        row["whisper_token"],
        recipient_phone=RECIPIENT,
    )
    assert result.status == WhisperRedeemStatus.ADDED

    recs = await test_store.list_friend_recommendations(RECIPIENT)
    assert len(recs) == 1
    assert recs[0]["sender_phone"] == SENDER
    assert "mind blowing" in recs[0]["message"]
    assert recs[0]["custom_title"] == "Hyperion"

    events = await test_store.get_reading_events(RECIPIENT, custom_title="Hyperion")
    friend_events = [e for e in events if e["event_type"] == EVENT_RECOMMENDED_BY_FRIEND]
    assert len(friend_events) == 1
    assert friend_events[0]["metadata"].get("sender_name") == "Aurelio"


@pytest.mark.asyncio
async def test_redeem_already_want_still_records_friend_memory(test_store):
    await test_store.add_custom_want(RECIPIENT, "Already There")
    row = await create_book_whisper(
        test_store,
        sender_user_id=SENDER,
        sender_display_name="Aurelio",
        sender_note="you need this one",
        source="want_list",
        custom_title="Already There",
    )

    result = await redeem_whisper(
        test_store,
        row["whisper_token"],
        recipient_phone=RECIPIENT,
    )
    assert result.status == WhisperRedeemStatus.ALREADY_WANT

    recs = await list_friend_recs(test_store, RECIPIENT, from_friend="Aurelio")
    assert len(recs) == 1
    assert recs[0]["custom_title"] == "Already There"


@pytest.mark.asyncio
async def test_redeem_sets_profile_focus_for_catalog_book(test_store):
    row = await create_book_whisper(
        test_store,
        sender_user_id=SENDER,
        sender_display_name="Aurelio",
        sender_note="great pick for you",
        source="last_rec",
        book_id=1,
    )

    await redeem_whisper(test_store, row["whisper_token"], recipient_phone=RECIPIENT)

    user = await test_store.get_or_create_user(RECIPIENT)
    profile = user.get("profile_json") or {}
    assert profile.get("whisper_redeem_book_id") == 1


def test_format_friend_rec_list_reply_lists_titles():
    from app.memory_retrieve import format_friend_rec_list_reply

    text = format_friend_rec_list_reply(
        [
            {
                "title": "Project Hail Mary",
                "author": "Andy Weir",
                "description": "Recommended by Simon via whisper.\n\nFriend's note: Martian energy.",
            },
            {
                "title": "The Name of the Wind",
                "author": "Patrick Rothfuss",
                "description": "Recommended by Simon via whisper.\n\nFriend's note: give it fifty pages.",
            },
        ],
        friend_name="Simon",
    )
    assert "Simon" in text
    assert "1. *Project Hail Mary*" in text
    assert "2. *The Name of the Wind*" in text
    assert "Martian energy" in text


async def test_resolve_discuss_books_friend_rec_query(test_store):
    row = await create_book_whisper(
        test_store,
        sender_user_id=SENDER,
        sender_display_name="Alex",
        sender_note="perfect for your commute",
        source="want_list",
        custom_title="Project Hail Mary",
        custom_author="Andy Weir",
    )
    await redeem_whisper(test_store, row["whisper_token"], recipient_phone=RECIPIENT)

    books = await resolve_discuss_books(
        test_store,
        RECIPIENT,
        "What did Alex recommend?",
        last_rec_books=None,
    )
    assert len(books) == 1
    assert "Project Hail Mary" in books[0]["title"]
    assert "Alex" in books[0]["description"]
    assert "commute" in books[0]["description"].lower()
