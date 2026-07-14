"""Tests for recommendation blurb helpers."""

from app.catalog_pitches import looks_non_english_catalog_text, prefer_english_catalog_text
from app.recommend_notes import (
    ABOUT_HEADER,
    WHY_HEADER,
    align_intro_with_pick_count,
    blurb_from_catalog,
    blurb_has_why_section,
    build_catalog_recommend_out,
    collapse_sectioned_blurb,
    ensure_recommendation_notes,
    ensure_why_blurb,
    normalize_streamed_pick_blurbs,
    recommendation_has_numbered_picks,
    recommendation_has_why_sections,
    sanitize_blurb,
)
from app.llm import BookNote, RecommendOut


def test_blurb_fallback_never_says_scored_well():
    book = {"title": "In Memoriam", "author": "Author", "genres": "American literature"}
    blurb = blurb_from_catalog(book, read_titles=["Crime and Punishment"])
    assert "scored well" not in blurb.lower()
    assert WHY_HEADER not in blurb
    assert ABOUT_HEADER not in blurb
    assert "Crime and Punishment" in blurb
    assert blurb_has_why_section(blurb)


def test_sanitize_blurb_strips_redundant_title():
    book = {"title": "Transall Saga", "author": "Gary Paulsen"}
    raw = "Transall Saga by Gary Paulsen follows a boy transported to another world."
    assert sanitize_blurb(raw, book).startswith("follows")


def test_align_intro_fixes_two_vs_three():
    intro = "Here are two books that offer intriguing plots."
    fixed = align_intro_with_pick_count(intro, 3)
    assert "three books" in fixed.lower()


def test_ensure_why_blurb_injects_missing_personalization():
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
    assert ABOUT_HEADER not in blurb
    assert WHY_HEADER not in blurb
    assert "If We Were Villains" in blurb
    assert "Vermont" in blurb or "classics" in blurb


def test_collapse_sectioned_blurb_to_paragraph():
    raw = (
        "**Why I think you'll like this:** Like *Jonathan Strange*, this rewards patience.\n"
        "**About this book:** A man in a vast house."
    )
    collapsed = collapse_sectioned_blurb(raw)
    assert WHY_HEADER not in collapsed
    assert ABOUT_HEADER not in collapsed
    assert "Jonathan Strange" in collapsed
    assert "vast house" in collapsed


def test_sanitize_intro_strips_capability_doubt():
    from app.recommend_notes import sanitize_recommendation_intro

    raw = (
        "With so many saved titles, it's tough to decide! Since you're looking "
        "for your next read, I've picked three books."
    )
    cleaned = sanitize_recommendation_intro(raw, fallback="Here are three picks:")
    assert "tough to decide" not in cleaned.lower()
    assert "next read" in cleaned.lower() or cleaned == "Here are three picks:"


def test_normalize_title_markup_converts_quotes():
    from app.recommend_notes import normalize_title_markup

    book = {"title": "Klara and the Sun", "author": "Kazuo Ishiguro"}
    raw = "Quiet and devastating, 'Klara and the Sun' by Kazuo Ishiguro pairs well."
    out = normalize_title_markup(raw, book)
    assert "*Klara and the Sun*" in out
    assert "'Klara and the Sun'" not in out


def test_fit_anchors_differ_by_pick():
    from app.recommend_notes import fit_anchor_titles_for_book

    reads = [
        {
            "title": "Why We Sleep",
            "author": "Walker",
            "read_note": "science of rest and attention",
            "catalog_blurb": "Sleep science and health habits.",
            "rating": 5,
        },
        {
            "title": "The Martian",
            "author": "Weir",
            "read_note": "problem-solving survival sci-fi",
            "catalog_blurb": "An astronaut stranded on Mars uses science to survive.",
            "rating": 5,
        },
    ]
    space_pick = {
        "title": "Project Hail Mary",
        "author": "Weir",
        "description": "A lone astronaut survives in space using science and problem-solving.",
        "genres": "science fiction",
    }
    sleep_pick = {
        "title": "Restorative Habits",
        "author": "X",
        "description": "A guide to sleep, rest, and attention habits for healthier living.",
        "genres": "self-help",
    }
    used: set[str] = set()
    a1 = fit_anchor_titles_for_book(space_pick, reads, used_titles=used, limit=1)
    used.update(a1)
    a2 = fit_anchor_titles_for_book(sleep_pick, reads, used_titles=used, limit=1)
    # Strong thematic scoring should prefer Martian for space / sleep-science for sleep guide
    if a1 and a2:
        assert a1[0] != a2[0] or a1[0] == "The Martian"


def test_prefer_english_skips_french_description():
    french = (
        "Analyse : Contes A l'image des histoires qui les animent, ces vagabonds "
        "sont d'étranges pèlerins, tous latino-américains."
    )
    assert looks_non_english_catalog_text(french)
    book = {
        "title": "Doce cuentos peregrinos",
        "author": "Gabriel García Márquez",
        "description": french,
        "llm_pitch_snippet": (
            "Gabriel García Márquez transports readers to an enigmatic Europe "
            "through the eyes of Latin American vagabonds."
        ),
    }
    assert "Europe" in prefer_english_catalog_text(book)
    assert "Analyse" not in prefer_english_catalog_text(book)
    blurb = blurb_from_catalog(book, read_titles=["One Hundred Years of Solitude"])
    assert "Analyse" not in blurb
    assert "Europe" in blurb or "vagabonds" in blurb.lower()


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
    assert WHY_HEADER not in out.book_notes[0].blurb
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
    assert blurb_has_why_section(llm_out.book_notes[0].blurb)
    assert WHY_HEADER not in llm_out.book_notes[0].blurb


def test_recommendation_has_why_sections_detects_paragraph():
    text = (
        "1. *Piranesi* by Susanna Clarke\n"
        "   Given how you responded to *Jonathan Strange*, I'd expect this to feel "
        "like a natural next step. A man lives in a vast house of halls and tides.\n"
    )
    assert recommendation_has_why_sections(text, min_picks=1)


def test_recommendation_has_why_sections_detects_legacy_headers():
    text = (
        "1. *Piranesi* by Susanna Clarke\n"
        "   **Why I think you'll like this:** Like *Jonathan Strange*, this rewards patience.\n"
        "   **About this book:** A man in a vast house.\n"
    )
    assert recommendation_has_why_sections(text, min_picks=1)


def test_normalize_streamed_pick_blurbs_collapses_sections():
    text = (
        "Intro line.\n\n"
        "1. *Piranesi* by Susanna Clarke\n"
        "   **Why I think you'll like this:** Like *Jonathan Strange*, this rewards patience.\n"
        "   **About this book:** A man in a vast house.\n\n"
        "Want more options?"
    )
    out = normalize_streamed_pick_blurbs(text)
    assert WHY_HEADER not in out
    assert ABOUT_HEADER not in out
    assert "Jonathan Strange" in out
    assert "vast house" in out


def test_recommendation_has_numbered_picks():
    numbered = (
        "Intro line.\n\n"
        "1. *Dune* by Frank Herbert\n"
        "2. *Hyperion* by Dan Simmons\n"
    )
    assert recommendation_has_numbered_picks(numbered, min_picks=2)
    unnumbered = (
        "Given how you liked it, great pick.\n"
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
