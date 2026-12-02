"""M1.74.9 — V1 surface package (Memory · Will I like / What I thought · Find · More)."""

from __future__ import annotations

from app.book_card import (
    BookCardRef,
    book_card_actions_keyboard,
    book_card_more_keyboard,
    build_book_card,
    build_short_why,
)
from app.book_card_actions import (
    format_memory_receipts_markdown,
    like_utterance,
    thought_utterance,
)
from app.discuss_utils import classify_discuss_intent, classify_discuss_submode
from app.memory_retrieve import looks_like_memory_discuss_query


def test_primary_keyboard_want_vs_read():
    ref = BookCardRef(kind="id", book_id=42)
    want = str(book_card_actions_keyboard(ref, status="want"))
    assert "Memory" in want
    assert "Will I like this?" in want
    assert "What I thought" not in want
    assert "Find" in want
    assert "More" in want
    assert "Why it's here" not in want

    read = str(book_card_actions_keyboard(ref, status="read"))
    assert "Memory" in read
    assert "What I thought" in read
    assert "Will I like this?" not in read


def test_more_menu_hides_who_notes_like():
    ref = BookCardRef(kind="id", book_id=1)
    more = str(book_card_more_keyboard(ref, status="want"))
    assert "Discuss" in more
    assert "Whisper" in more
    assert "Change status" in more
    assert "Remove" in more
    assert "« Back" in more
    assert "Notes" not in more
    assert "Who recommended" not in more
    assert "Why I'd like this" not in more
    assert "Will I like this?" not in more


def test_catalog_teaser_prefers_genres_then_blurb():
    genres = build_short_why(
        {
            "id": 1,
            "title": "Dune",
            "want_note": "Simon said dense worldbuilding",
            "genres": "science fiction, political fiction, adventure",
            "description": "A long catalog blurb that should lose to genres.",
        },
        friends=[{"sender_name": "Simon", "message": "try this"}],
        status="want",
    )
    assert "science fiction" in genres.casefold()
    assert "Simon" not in genres

    # OL NYT list metadata must not become the teaser.
    cleaned = build_short_why(
        {
            "id": 11,
            "title": "The Midnight Library",
            "genres": "=2020-10-18, New York Times reviewed, science fiction, fantasy",
            "llm_pitch_snippet": "Nora Seed explores infinite lives she could have lived.",
        },
        status="want",
    )
    assert "2020" not in cleaned
    assert "New York" not in cleaned
    assert "science fiction" in cleaned.casefold()

    blurb = build_short_why(
        {
            "id": 2,
            "title": "Custom",
            "want_note": "friend pitch",
            "description": "A quiet novel about memory and belonging across years.",
        },
        friends=[{"sender_name": "Maya", "message": "read this"}],
        status="want",
    )
    assert "quiet novel" in blurb.casefold()
    assert "Maya" not in blurb

    empty = build_short_why(
        {"id": 3, "title": "Bare", "want_note": "secret reason", "added_at": "2026-01-01"},
        friends=[],
        status="want",
    )
    assert empty == "On your want list"
    assert "secret" not in empty

    # Placeholder author-novel blurbs are not useful card teasers.
    biloxi = build_short_why(
        {
            "id": 109678,
            "title": "The Boys from Biloxi",
            "author": "John Grisham",
            "description": "John Grisham novel.",
        },
        status="want",
    )
    assert biloxi == "On your want list"
    assert "Grisham novel" not in biloxi


def test_card_uses_v1_keyboard_and_teaser():
    card = build_book_card(
        {
            "id": 9,
            "title": "Anathem",
            "author": "Neal Stephenson",
            "want_note": "denseness",
            "genres": "science fiction, philosophy",
            "isbn13": "9780061696725",
        },
        friends=[{"sender_name": "Maya", "message": "denseness"}],
    )
    assert "science fiction" in card.short_why.casefold()
    assert "Maya" not in card.short_why
    blob = str(card.reply_markup)
    assert "Memory" in blob
    assert "Will I like this?" in blob


def test_thought_utterance_routes_to_what_i_thought():
    msg = thought_utterance("Circe")
    assert msg == 'what did I think about "Circe"?'
    assert looks_like_memory_discuss_query(msg)
    assert classify_discuss_intent(msg) == "memory_query"
    assert classify_discuss_submode(msg, "memory_query") == "what_i_thought"
    assert like_utterance("Circe") != msg


def test_memory_receipts_chronological_includes_tbr():
    row = {
        "id": 7,
        "title": "Circe",
        "want_note": "try this",
        "added_at": "2025-01-01T12:00:00+00:00",
    }
    events = [
        {
            "id": 2,
            "event_type": "recommended_by_friend",
            "event_text": "try this",
            "created_at": "2025-02-03T12:00:00+00:00",
            "metadata": {"sender_name": "Elena"},
        },
        {
            "id": 1,
            "event_type": "added_to_tbr",
            "event_text": "",
            "created_at": "2025-01-02T12:00:00+00:00",
            "metadata": {},
        },
    ]
    md = format_memory_receipts_markdown(row, events)
    assert "**Receipts**" in md
    assert "Added to TBR" in md
    assert "Elena" in md
    # Chronological: TBR date before friend rec.
    tbr_i = md.index("Added to TBR")
    friend_i = md.index("Elena")
    assert tbr_i < friend_i


def test_memory_receipts_synthesizes_tbr_from_added_at():
    row = {
        "id": 8,
        "title": "Klara",
        "added_at": "2026-03-15T00:00:00+00:00",
    }
    md = format_memory_receipts_markdown(row, [])
    assert "2026-03-15" in md
    assert "Added to TBR" in md
