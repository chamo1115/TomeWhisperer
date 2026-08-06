"""M1.91 Phase A — provenance contract unit tests (no DB / OCR)."""

from __future__ import annotations

import pytest

from app.provenance import (
    Provenance,
    build_provenance,
    format_reason_note,
    has_attribution,
    merge_reason_notes,
    normalize_source_person,
    normalize_source_type,
    provenance_event_metadata,
    provenance_from_paste,
    provenance_from_photo,
    provenance_from_whisper,
)


# --- normalize ---


@pytest.mark.parametrize(
    "raw,expected",
    [
        (None, None),
        ("", None),
        ("  ", None),
        ("myself", None),
        ("Myself", None),
        ("ME", None),
        ("self", None),
        ("Ryan", "Ryan"),
        ("  Anna  Smith  ", "Anna Smith"),
    ],
)
def test_normalize_source_person_rejects_myself(raw, expected):
    assert normalize_source_person(raw) == expected


def test_normalize_source_type():
    assert normalize_source_type("Photo") == "photo"
    assert normalize_source_type("SCREENSHOT") == "screenshot"
    assert normalize_source_type("nope", default="paste") == "paste"


def test_build_provenance_rejects_invalid_type():
    with pytest.raises(ValueError, match="invalid source_type"):
        Provenance(source_type="tiktok")  # type: ignore[arg-type]


# --- constructors ---


def test_self_discovery_booktok_null_person():
    p = provenance_from_photo(
        is_screenshot=True,
        source_person="myself",
        source_label="BookTok",
        reason="looked fun",
    )
    assert p.source_type == "screenshot"
    assert p.source_person is None
    assert p.source_label == "BookTok"
    assert p.reason == "looked fun"
    assert has_attribution(p)


def test_photo_without_attribution():
    p = provenance_from_photo()
    assert p.source_type == "photo"
    assert not has_attribution(p)
    assert format_reason_note(p) is None
    meta = provenance_event_metadata(p)
    assert meta == {"source_type": "photo"}


def test_paste_recommender_and_via():
    p = provenance_from_paste(
        recommender="Martin",
        provenance_source="podcast",
        note="chapter 2 hit hard",
    )
    assert p.source_type == "paste"
    assert p.source_person == "Martin"
    assert p.source_label == "podcast"
    note = format_reason_note(p)
    assert note == (
        "Recommended by Martin — via podcast — chapter 2 hit hard"
    )


def test_paste_via_only_self_discovery():
    p = provenance_from_paste(provenance_source="Lex Fridman")
    assert p.source_person is None
    assert format_reason_note(p) == "via Lex Fridman"
    meta = provenance_event_metadata(p)
    assert meta["source_type"] == "paste"
    assert "source_person" not in meta
    assert meta["source_label"] == "Lex Fridman"


def test_whisper_sender():
    p = provenance_from_whisper(
        sender_name="Ryan",
        sender_note="Best sci-fi I've ever read.",
    )
    assert p.source_type == "whisper"
    assert p.source_person == "Ryan"
    assert format_reason_note(p) == (
        "Recommended by Ryan — Best sci-fi I've ever read."
    )
    meta = provenance_event_metadata(p, extra={"sender_phone": "tg:1"})
    assert meta["source_type"] == "whisper"
    assert meta["source_person"] == "Ryan"
    assert meta["sender_phone"] == "tg:1"


# --- notes + metadata ---


def test_format_reason_note_via_already_prefixed():
    p = build_provenance(source_type="paste", source_label="via Goodreads")
    assert format_reason_note(p) == "via Goodreads"


def test_provenance_event_metadata_omits_nulls():
    p = build_provenance(
        source_type="whisper",
        source_person="Anna",
        reason="try this",
    )
    meta = provenance_event_metadata(p)
    assert meta == {
        "source_type": "whisper",
        "source_person": "Anna",
    }
    # reason lives on want_note / event_text, not forced into metadata
    assert "reason" not in meta


# --- multi-source append (note merge helper) ---


def test_merge_reason_notes_appends_second_source():
    first = format_reason_note(
        provenance_from_whisper(sender_name="Ryan", sender_note="best sci-fi")
    )
    second = format_reason_note(
        provenance_from_whisper(sender_name="Anna", sender_note="you will cry")
    )
    merged = merge_reason_notes(first, second, append=True)
    assert merged is not None
    assert "Ryan" in merged and "Anna" in merged
    assert "best sci-fi" in merged and "you will cry" in merged


def test_merge_reason_notes_no_silent_overwrite_default():
    merged = merge_reason_notes("Recommended by Ryan", "via BookTok", append=True)
    assert merged == "Recommended by Ryan\nvia BookTok"


def test_merge_reason_notes_skips_duplicate():
    note = "Recommended by Ryan — best sci-fi"
    assert merge_reason_notes(note, "best sci-fi", append=True) == note


def test_merge_reason_notes_append_false_keeps_latest():
    assert (
        merge_reason_notes("old", "new", append=False) == "new"
    )


def test_two_independent_provenance_payloads_for_same_book():
    """Callers append two events — each payload stays independent (no clobber)."""
    a = provenance_from_whisper(sender_name="Ryan", sender_note="A")
    b = provenance_from_photo(
        is_screenshot=True,
        source_label="BookTok",
        reason="trending",
    )
    meta_a = provenance_event_metadata(a)
    meta_b = provenance_event_metadata(b)
    assert meta_a["source_person"] == "Ryan"
    assert "source_person" not in meta_b
    assert meta_b["source_label"] == "BookTok"
    assert meta_a != meta_b
