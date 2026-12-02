"""Phase A/B/C — unified evidence, prompt sub-modes, cross-book contrast (M1.7a 5.1)."""

from __future__ import annotations

import pytest

from app.discuss_utils import classify_discuss_intent, classify_discuss_submode
from app.find_book_context import backlog_picks_to_discuss_books
from app.llm import _discuss_books_prompt
from app.memory_retrieve import (
    build_read_context_lines_for_discuss,
    build_read_context_section_for_discuss,
    format_contrast_titles_section,
    format_read_context_section,
    pick_read_contrast_titles,
)
from app.prompts import get_discuss_system


def test_classify_discuss_submode_why_saved():
    assert classify_discuss_submode("Why did I save River of Doubt?", "memory_query") == "why_saved"
    assert classify_discuss_submode("why did I add this to my list?", "memory_query") == "why_saved"


def test_classify_discuss_submode_memory_synthesis():
    assert classify_discuss_submode("Tell me more about Dune", "memory_query") == "memory_synthesis"


def test_classify_discuss_submode_why_should_read():
    assert (
        classify_discuss_submode("Why should I read Project Hail Mary?", "memory_query")
        == "why_should_read"
    )


def test_classify_discuss_submode_dnf_reflect():
    assert classify_discuss_submode("why did I even start it?", "memory_query") == "dnf_reflect"
    assert classify_discuss_submode("Why did I stop reading Angela's Ashes?", "memory_query") == "dnf_reflect"


def test_classify_discuss_submode_last_rec_pick():
    assert classify_discuss_submode("Tell me more about #1", "last_rec") == "pick_synthesis"
    assert classify_discuss_submode("Why the third one?", "last_rec") == "pick_synthesis"


def test_get_discuss_system_routes_submode_addenda():
    why_saved = get_discuss_system("memory_query", discuss_submode="why_saved")
    assert "WHY-SAVED MODE" in why_saved
    synthesis = get_discuss_system("memory_query", discuss_submode="memory_synthesis")
    assert "MEMORY SYNTHESIS MODE" in synthesis
    dnf = get_discuss_system("memory_query", discuss_submode="dnf_reflect")
    assert "DNF / REFLECTION MODE" in dnf
    pick = get_discuss_system("last_rec", discuss_submode="pick_synthesis")
    assert "PICK SYNTHESIS MODE" in pick
    justify = get_discuss_system("justify_prior")
    assert "JUSTIFY MODE" in justify
    assert "CROSS-BOOK FIT RULES" in justify
    assert "CROSS-BOOK FIT RULES" in get_discuss_system(
        "last_rec", discuss_submode="pick_synthesis"
    )


def test_discuss_prompt_why_saved_inline_hint():
    prompt = _discuss_books_prompt(
        "Why did I save Dune?",
        "",
        [{"id": 2, "title": "Dune", "author": "Herbert", "description": "Your note: spice lore\nCatalog: desert epic.", "genres": ""}],
        discuss_intent="memory_query",
        discuss_submode="why_saved",
    )
    assert "WHY-SAVED" in prompt


def test_discuss_prompt_pick_synthesis_inline_hint():
    prompt = _discuss_books_prompt(
        "Tell me more about #2",
        "",
        [{"id": 2, "title": "Beta", "author": "B", "description": "Second pick.", "genres": ""}],
        discuss_intent="last_rec",
        discuss_submode="pick_synthesis",
    )
    assert "PICK SYNTHESIS" in prompt


def test_discuss_prompt_neutralizes_martian_energy_metaphor():
    prompt = _discuss_books_prompt(
        "Why do you think I'll like number 2?",
        "Bot: very Martian energy but weirder\n",
        [
            {
                "id": 41,
                "title": "Project Hail Mary",
                "author": "Andy Weir",
                "description": (
                    "Your note: You'll love the problem-solving vibe — "
                    "very Martian energy but weirder and funnier.\n\nCatalog: Space mission."
                ),
                "genres": "science-fiction",
            }
        ],
        discuss_intent="last_rec",
        discuss_submode="pick_synthesis",
    )
    assert "Martian energy" not in prompt or "Vibe metaphor only" in prompt
    assert "hard-SF problem-solving energy" in prompt
    assert "CRITICAL" in prompt
    assert "NOT logged The Martian" in prompt or "NOT a finished read" in prompt


def test_backlog_pick_description_neutralizes_martian_energy():
    from app.find_book_context import backlog_picks_to_discuss_books

    books = backlog_picks_to_discuss_books(
        [
            {
                "book_id": 41,
                "title": "Project Hail Mary",
                "author": "Andy Weir",
                "want_note": "You'll love the problem-solving vibe — very Martian energy but weirder.",
                "catalog_blurb": "Space mission.",
            }
        ]
    )
    desc = books[0]["description"]
    assert "Martian energy" not in desc
    assert "hard-SF problem-solving energy" in desc
    assert "Vibe metaphor only" in desc


@pytest.mark.asyncio
async def test_build_read_context_includes_note_rating_and_catalog(test_store):
    phone = "+15550001001"
    await test_store.add_to_read_list(
        phone,
        1,
        rating=5,
        read_note="Loved the problem-solving tone",
    )

    lines = await build_read_context_lines_for_discuss(test_store, phone)
    assert len(lines) == 1
    text = lines[0]
    assert "The Martian" in text
    assert "Loved the problem-solving tone" in text
    assert "Rating: 5/5" in text
    assert "Catalog:" in text
    assert "stranded on Mars" in text


@pytest.mark.asyncio
async def test_build_read_context_prefers_rows_with_notes(test_store):
    phone = "+15550001002"
    await test_store.add_to_read_list(phone, 2)
    await test_store.add_to_read_list(phone, 3, read_note="Epic worldbuilding")

    lines = await build_read_context_lines_for_discuss(test_store, phone, limit=2)
    assert len(lines) == 2
    assert "Epic worldbuilding" in lines[0]
    assert "Dune" in lines[0]
    assert "Project Hail Mary" in lines[1]


@pytest.mark.asyncio
async def test_build_read_context_section_empty_when_no_reads(test_store):
    phone = "+15550001003"
    section = await build_read_context_section_for_discuss(test_store, phone)
    assert section == ""


def test_discuss_prompt_uses_rich_read_context_section():
    read_section = format_read_context_section(
        ["- *Dune* by Frank Herbert\n  Read note: desert politics"]
    )
    prompt = _discuss_books_prompt(
        "Why would I like this?",
        "",
        [
            {
                "id": 3,
                "title": "Dune",
                "author": "Frank Herbert",
                "description": "Politics on Arrakis.",
                "genres": "science-fiction",
            }
        ],
        read_context_section=read_section,
    )
    assert "Read note: desert politics" in prompt
    assert "Books they've read (use notes + catalog" in prompt


def test_backlog_picks_combines_note_and_catalog():
    books = backlog_picks_to_discuss_books(
        [
            {
                "book_id": 1,
                "title": "The Martian",
                "author": "Andy Weir",
                "want_note": "for the flight",
                "catalog_blurb": "An astronaut stranded on Mars.",
            }
        ]
    )
    desc = books[0]["description"]
    assert "Your note: for the flight" in desc
    assert "Catalog: An astronaut stranded on Mars." in desc


def test_backlog_picks_note_only_when_no_blurb():
    books = backlog_picks_to_discuss_books(
        [
            {
                "book_id": None,
                "title": "Custom Title",
                "author": "Someone",
                "want_note": "heard good things",
                "catalog_blurb": "",
            }
        ]
    )
    assert books[0]["description"] == "Your note: heard good things"


@pytest.mark.asyncio
async def test_list_row_custom_want_marks_no_catalog(test_store):
    phone = "+15550001005"
    await test_store.add_custom_want(
        phone,
        "The world for sale",
        "Javier Blas and Jack Farchy",
        want_note="bought it and waiting for the right time.",
    )
    from app.discuss_utils import list_row_to_discuss_book

    want = await test_store.get_want_list(phone)
    book = await list_row_to_discuss_book(test_store, phone, want[0])
    assert "bought it and waiting" in book["description"]
    assert "No catalog entry on file" in book["description"]
    assert "Catalog:" not in book["description"]


@pytest.mark.asyncio
async def test_resolve_discuss_justify_returns_single_pick_with_ordinal(test_store):
    phone = "+15550001006"
    last_rec = [
        {"id": 1, "title": "Alpha", "author": "A", "description": "First.", "genres": ""},
        {"id": 2, "title": "Beta", "author": "B", "description": "Second.", "genres": ""},
        {"id": 3, "title": "Gamma", "author": "C", "description": "Third.", "genres": ""},
    ]
    from app.discuss_utils import resolve_discuss_books

    books = await resolve_discuss_books(
        test_store,
        phone,
        "Given my previous read books why do you think I'll like #3?",
        last_rec_books=last_rec,
    )
    assert len(books) == 1
    assert books[0]["title"] == "Gamma"


def test_pick_read_evidence_excludes_want_and_incomplete():
    from app.list_match_utils import normalize_title_key
    from app.memory_retrieve import pick_read_evidence_rows

    read_rows = [
        {"title": "Crime and Punishment", "author": "Dostoyevsky", "read_note": "favorite", "rating": 5},
        {"title": "Chip War", "author": "Miller", "read_note": "geopolitics and tech", "rating": 5},
        {"title": "At the Existentialist Cafe", "author": "Bakewell", "read_note": "not finished", "rating": None},
    ]
    want_keys = {normalize_title_key("The Kite Runner")}
    pick = {"title": "The Warded Man", "description": "survival fantasy demons", "genres": "fantasy"}
    chosen = pick_read_evidence_rows(
        read_rows, pick=pick, want_title_keys=want_keys, limit=2
    )
    titles = {r["title"] for r in chosen}
    assert "At the Existentialist Cafe" not in titles


def test_want_guard_section_lists_tbr():
    from app.memory_retrieve import format_want_list_guard_section

    section = format_want_list_guard_section([{"title": "The Kite Runner"}])
    assert "NOT finished" in section
    assert "Kite Runner" in section


def test_discuss_guard_catches_want_as_read():
    from app.observability import discuss_reply_cites_want_as_finished

    msg = discuss_reply_cites_want_as_finished(
        "This fits like *The Kite Runner* did for you.",
        [{"title": "The Kite Runner"}],
        [{"title": "Crime and Punishment"}],
    )
    assert msg is not None
    assert "want list" in msg.lower()

    # Discuss subject (allowed) must not be flagged — Will I like on that Want title.
    assert (
        discuss_reply_cites_want_as_finished(
            "You'll like *The Kite Runner* because you loved Crime and Punishment.",
            [{"title": "The Kite Runner"}],
            [{"title": "Crime and Punishment"}],
            allowed_books=[{"title": "The Kite Runner"}],
        )
        is None
    )


@pytest.mark.asyncio
async def test_list_row_combines_memory_and_catalog(test_store):
    phone = "+15550001004"
    await test_store.add_to_want_list(phone, 2, want_note="Andy Weir again please")

    from app.discuss_utils import list_row_to_discuss_book

    want = await test_store.get_want_list(phone)
    book = await list_row_to_discuss_book(test_store, phone, want[0])
    assert "Andy Weir again please" in book["description"]
    assert "Catalog" in book["description"]
    assert "lone astronaut" in book["description"].lower()


def test_pick_read_contrast_prefers_thematic_overlap_not_vague_perspective():
    """PHM-like sci-fi pick should prefer tech/problem-solving notes over literary 'perspective'."""
    pick = {
        "title": "Project Hail Mary",
        "author": "Andy Weir",
        "description": (
            "Sole survivor on a desperate space mission. Hard science, "
            "problem-solving, engineering puzzle against extinction of humanity."
        ),
        "genres": "science-fiction hard-sf",
    }
    reads = [
        {
            "title": "Demon Copperhead",
            "author": "Barbara Kingsolver",
            "read_note": (
                "really good perspective that isn’t really shared very often. "
                "Appalachian region struggles."
            ),
            "rating": 5,
        },
        {
            "title": "Chip War",
            "author": "Chris Miller",
            "read_note": "loved geopolitics, tech, semiconductor engineering history",
            "rating": 5,
        },
        {
            "title": "Crime and Punishment",
            "author": "Dostoyevsky",
            "read_note": "favorite philosophical psychological journey",
            "rating": 5,
        },
    ]
    chosen = pick_read_contrast_titles(pick, reads, limit=2)
    titles = [r["title"] for r in chosen]
    assert "Chip War" in titles
    assert "Demon Copperhead" not in titles


def test_pick_read_contrast_empty_when_no_strong_match():
    pick = {
        "title": "Project Hail Mary",
        "description": "astronaut solving physics puzzles in deep space",
        "genres": "science-fiction",
    }
    reads = [
        {
            "title": "Demon Copperhead",
            "author": "Kingsolver",
            "read_note": "really good perspective on Appalachian struggles",
            "rating": 5,
        }
    ]
    assert pick_read_contrast_titles(pick, reads) == []


def test_format_contrast_titles_section_empty_guidance():
    text = format_contrast_titles_section([])
    assert "Preferred fit anchors" in text
    assert "do NOT force" in text


def test_classify_justify_and_compare_for_phase_c_goldens():
    assert (
        classify_discuss_intent(
            "Given my previous read books why do you think I'll like #1?"
        )
        == "justify_prior"
    )
    assert (
        classify_discuss_intent("Compare East of Eden to Material World")
        == "compare_backlog"
    )


@pytest.mark.asyncio
async def test_build_read_context_includes_contrast_section_for_last_rec(test_store):
    phone = "+15550001007"
    await test_store.add_to_read_list(
        phone,
        1,
        rating=5,
        read_note="Loved the problem-solving tone and engineering improvisation",
    )
    pick = {
        "id": 3,
        "title": "Project Hail Mary",
        "author": "Andy Weir",
        "description": "Space mission problem-solving survival science",
        "genres": "science-fiction",
    }
    section = await build_read_context_section_for_discuss(
        test_store,
        phone,
        pick=pick,
        discuss_intent="last_rec",
    )
    assert "Preferred fit anchors" in section
    assert "Martian" in section or "problem-solving" in section.lower()
