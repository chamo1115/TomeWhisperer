"""Tests for recommendation blurb helpers."""

from app.recommend_notes import (
    align_intro_with_pick_count,
    blurb_from_catalog,
    sanitize_blurb,
)


def test_blurb_fallback_never_says_scored_well():
    book = {"title": "In Memoriam", "author": "Author", "genres": "American literature"}
    blurb = blurb_from_catalog(book, read_titles=["Crime and Punishment"])
    assert "scored well" not in blurb.lower()
    assert "Crime and Punishment" in blurb


def test_sanitize_blurb_strips_redundant_title():
    book = {"title": "Transall Saga", "author": "Gary Paulsen"}
    raw = "Transall Saga by Gary Paulsen follows a boy transported to another world."
    assert sanitize_blurb(raw, book).startswith("follows")


def test_align_intro_fixes_two_vs_three():
    intro = "Here are two books that offer intriguing plots."
    fixed = align_intro_with_pick_count(intro, 3)
    assert "three books" in fixed.lower()
