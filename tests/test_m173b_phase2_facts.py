"""M1.73b Phase 2 — status / provenance facts inject for Synthesis."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.memory_retrieve import (
    build_memory_context_for_book,
    build_status_facts_lines,
    format_status_facts_for_prompt,
)
from app.reading_events import append_want_event
from app.store import Store

pytestmark = pytest.mark.usefixtures("bind_stores")

_NOW = datetime(2026, 8, 7, 12, 0, tzinfo=timezone.utc)


def test_tbr_age_from_added_at():
    row = {
        "title": "Slow Burn",
        "want_note": "leadership before startup",
        "added_at": "2025-11-07T12:00:00+00:00",
    }
    lines = build_status_facts_lines(row, [], now=_NOW)
    joined = " ".join(lines).lower()
    assert "want list" in joined or "tbr" in joined
    assert "month" in joined
    assert "unread" in joined
    assert "BookTok" not in joined


def test_finished_and_rating_present():
    row = {
        "title": "Done Book",
        "read_note": "loved it",
        "finished_at": "2024-08-07T12:00:00+00:00",
        "rating": 5,
    }
    lines = build_status_facts_lines(row, [], now=_NOW)
    joined = " ".join(lines).lower()
    assert "finished" in joined
    assert "rated 5/5" in joined
    assert "want list" not in joined


def test_return_count_when_multiple_touch_events():
    row = {"title": "Returner", "want_note": None, "added_at": "2026-01-01T00:00:00+00:00"}
    # Same-day multi-touch should NOT claim "returned across days"
    events = [
        {"event_type": "added_to_tbr", "created_at": "2026-01-01T00:00:00+00:00", "metadata": {}},
        {
            "event_type": "recommended_by_friend",
            "created_at": "2026-01-01T01:00:00+00:00",
            "event_text": "same whisper text",
            "metadata": {"sender_name": "Maya"},
        },
        {
            "event_type": "added_to_tbr",
            "created_at": "2026-01-01T01:00:00+00:00",
            "event_text": "same whisper text",
            "metadata": {},
        },
    ]
    lines = build_status_facts_lines(row, events, now=_NOW)
    joined = " ".join(lines).lower()
    assert "returned" not in joined or "different days" not in joined
    assert "same-day" in joined or "separate memory moments" in joined


def test_returned_only_across_multiple_days():
    row = {"title": "MultiDay", "want_note": "x", "added_at": "2026-01-01T00:00:00+00:00"}
    events = [
        {
            "event_type": "added_to_tbr",
            "created_at": "2026-01-01T00:00:00+00:00",
            "event_text": "first",
            "metadata": {"source_type": "paste"},
        },
        {
            "event_type": "note",
            "created_at": "2026-03-01T00:00:00+00:00",
            "event_text": "came back",
            "metadata": {},
        },
    ]
    lines = build_status_facts_lines(row, events, now=_NOW)
    assert any("different days" in line for line in lines)


def test_source_label_and_type_from_events():
    row = {"title": "Labeled", "want_note": "fave", "added_at": "2026-07-01T00:00:00+00:00"}
    events = [
        {
            "event_type": "added_to_tbr",
            "created_at": "2026-07-01T00:00:00+00:00",
            "metadata": {"source_type": "screenshot", "source_label": "BookTok"},
        }
    ]
    lines = build_status_facts_lines(row, events, now=_NOW)
    joined = "\n".join(lines)
    assert "BookTok" in joined
    assert "screenshot" in joined.lower()


def test_absent_when_no_evidence():
    """Bare unknown row with no list keys and no events → no invented facts."""
    lines = build_status_facts_lines({"title": "Ghost"}, [], now=_NOW)
    assert lines == []
    assert format_status_facts_for_prompt({"title": "Ghost"}, [], now=_NOW) is None


def test_single_touch_does_not_claim_returned():
    row = {"title": "Once", "want_note": None, "added_at": "2026-07-01T00:00:00+00:00"}
    events = [
        {"event_type": "added_to_tbr", "created_at": "2026-07-01T00:00:00+00:00", "metadata": {}},
    ]
    lines = build_status_facts_lines(row, events, now=_NOW)
    assert not any("Returned" in line for line in lines)


@pytest.mark.asyncio
async def test_build_memory_context_includes_status_block(test_store: Store):
    phone = "tg:m173b_p2"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(
        phone,
        "Status Inject Book",
        "Author",
        want_note="before the interview",
    )
    wants = await test_store.get_want_list(phone)
    row = next(r for r in wants if r["title"] == "Status Inject Book")
    # Backdate added_at via a second event with provenance (return + label).
    await append_want_event(
        test_store,
        phone,
        source="chat",
        book_id=None,
        custom_title="Status Inject Book",
        custom_author="Author",
        want_note="before the interview",
        metadata={"source_type": "paste", "source_label": "Notes app"},
    )
    await append_want_event(
        test_store,
        phone,
        source="chat",
        book_id=None,
        custom_title="Status Inject Book",
        custom_author="Author",
        want_note="came back to it",
        metadata={"source_type": "photo"},
    )

    ctx = await build_memory_context_for_book(test_store, phone, row)
    assert "Status facts" in ctx
    assert "want list" in ctx.lower() or "TBR" in ctx
    assert "Notes app" in ctx
    assert "photo" in ctx.lower()
    # Same-day multi-touch: honest moments line, not fake "returned N times"
    assert "Returned to this title" not in ctx or "different days" in ctx
