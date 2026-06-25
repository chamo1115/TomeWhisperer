"""Tests for recommendation blurb helpers."""

from app.recommend_notes import (
    ABOUT_HEADER,
    WHY_HEADER,
    align_intro_with_pick_count,
    blurb_from_catalog,
    blurb_has_why_section,
    build_catalog_recommend_out,
    ensure_recommendation_notes,
    ensure_why_blurb,
    recommendation_has_numbered_picks,
    recommendation_has_why_sections,
    sanitize_blurb,
)
from app.llm import BookNote, RecommendOut


def test_blurb_fallback_never_says_scored_well():
    book = {"title": "In Memoriam", "author": "Author", "genres": "American literature"}
    blurb = blurb_from_catalog(book, read_titles=["Crime and Punishment"])
    assert "scored well" not in blurb.lower()
    assert WHY_HEADER in blurb
    assert ABOUT_HEADER in blurb
    assert "Crime and Punishment" in blurb


def test_sanitize_blurb_strips_redundant_title():
    book = {"title": "Transall Saga", "author": "Gary Paulsen"}
    raw = "Transall Saga by Gary Paulsen follows a boy transported to another world."
    assert sanitize_blurb(raw, book).startswith("follows")


def test_align_intro_fixes_two_vs_three():
    intro = "Here are two books that offer intriguing plots."
    fixed = align_intro_with_pick_count(intro, 3)
    assert "three books" in fixed.lower()


def test_ensure_why_blurb_injects_missing_section():
    book = {
        "title": "The Secret History",
        "author": "Donna Tartt",
        "description": "A group of classics students at a Vermont college.",
        "tropes": '["unreliable-narrator", "dark-academia"]',
    }
    raw = "A group of classics students at a Vermont college."
    blurb = ensure_why_blurb(
        raw, book, read_titles=["If We Were Villains"], read_taste_summary="dark academia"
    )
    assert blurb_has_why_section(blurb)
    assert ABOUT_HEADER in blurb
    assert "If We Were Villains" in blurb


def test_build_catalog_recommend_out_always_has_why():
    candidates = [
        {
            "id": 1,
            "title": "Piranesi",
            "author": "Susanna Clarke",
            "description": "A man lives in a vast house of halls and tides.",
            "tropes": '["literary-fiction"]',
        }
    ]
    out = build_catalog_recommend_out([1], candidates, read_titles=["The Night Circus"])
    assert len(out.book_notes) == 1
    assert WHY_HEADER in out.book_notes[0].blurb
    assert "Night Circus" in out.book_notes[0].blurb


def test_ensure_recommendation_notes_upgrades_llm_blurb():
    llm_out = RecommendOut(
        intro="Two picks for you.",
        book_ids=[1],
        book_notes=[BookNote(book_id=1, blurb="A labyrinthine house and tides.")],
        follow_up="Want more options?",
    )
    candidates = [
        {
            "id": 1,
            "title": "Piranesi",
            "author": "Susanna Clarke",
            "description": "A labyrinthine house and tides.",
        }
    ]
    ensure_recommendation_notes(
        llm_out, candidates, read_titles=["Jonathan Strange & Mr Norrell"]
    )
    assert WHY_HEADER in llm_out.book_notes[0].blurb


def test_recommendation_has_why_sections_detects_stream():
    text = (
        "1. *Piranesi* by Susanna Clarke\n"
        "   **Why I think you'll like this:** Like *Jonathan Strange*, this rewards patience.\n"
        "   **About this book:** A man in a vast house.\n"
    )
    assert recommendation_has_why_sections(text, min_picks=1)


def test_recommendation_has_numbered_picks():
    numbered = (
        "Intro line.\n\n"
        "1. *Dune* by Frank Herbert\n"
        "2. *Hyperion* by Dan Simmons\n"
    )
    assert recommendation_has_numbered_picks(numbered, min_picks=2)
    unnumbered = (
        "**Why I think you'll like this:** Great pick.\n"
        "*Dune* by Frank Herbert\n"
    )
    assert not recommendation_has_numbered_picks(unnumbered, min_picks=1)


def test_build_catalog_recommend_out_has_default_intro():
    out = build_catalog_recommend_out(
        [1],
        [{"id": 1, "title": "Dune", "author": "Frank Herbert", "genres": "sci-fi"}],
        read_titles=["The Martian"],
    )
    assert "think you'll like" in out.intro.lower()
    assert "Martian" in out.intro
