"""Tests for subject/genre deduplication."""

from __future__ import annotations

from app.subject_clean import (
    apply_clean_genres_subjects,
    clean_subjects_field,
    dedupe_subject_tags,
    genre_teaser_tags,
)


def test_dedupe_repeated_fiction_standalone():
    tags = [
        "Children's fiction",
        "Friendship, fiction",
        "Love, fiction",
        "Interpersonal relations, fiction",
        "Seashore, fiction",
        "Vacations, fiction",
        "Summer, fiction",
    ]
    cleaned = clean_subjects_field(tags)
    assert cleaned is not None
    assert cleaned.lower().count("fiction") <= 2
    assert "Friendship" in cleaned
    assert "Summer" in cleaned
    assert ", fiction" not in cleaned


def test_list_input_ol_style():
    tags = [
        "Children's fiction",
        "Friendship, fiction",
        "Love, fiction",
        "Summer, fiction",
    ]
    out = clean_subjects_field(tags)
    assert out is not None
    parts = [p.strip() for p in out.split(", ")]
    assert len(parts) == len({p.lower() for p in parts})


def test_genres_subjects_identical_after_apply():
    row = apply_clean_genres_subjects(
        {
            "genres": "Science fiction, Fiction, Science fiction",
            "subjects": "Science fiction, Space, Fiction",
        }
    )
    assert row["genres"] == row["subjects"]
    assert row["genres"].lower().count("science fiction") == 1


def test_genre_teaser_skips_nyt_date_meta():
    raw = (
        "=2020-10-18, New York Times reviewed, science fiction, General, "
        "fantasy, Future life, Regret"
    )
    tags = genre_teaser_tags(raw, max_tags=3)
    assert tags == ["science fiction", "fantasy", "Future life"]
    joined = " · ".join(tags)
    assert "2020" not in joined
    assert "New York" not in joined
