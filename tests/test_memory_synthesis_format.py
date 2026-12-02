"""Memory Synthesis assembly — no duplicate headers or About bleed."""

from __future__ import annotations

from app.memory_retrieve import ensure_memory_raw_section


def test_synthesis_strips_duplicate_header_and_embedded_about():
    catalog = (
        "Robert Langdon, Harvard professor, races through Florence "
        "decoding Dante-inspired puzzles in a plague thriller."
    )
    desc = (
        "## Raw memory\n"
        'Your note (the user wrote this): "I loved Origin"\n\n'
        f"## Catalog (About this book)\n{catalog}"
    )
    books = [{"title": "Inferno", "description": desc, "genres": "Thriller"}
    ]
    llm = (
        "**Synthesis**\n"
        "**Synthesis**: You saved *Inferno* because you loved *Origin*.\n"
        f"{catalog}\n\n"
        "**About this book**\n"
        f"{catalog}"
    )
    fixed = ensure_memory_raw_section(llm, books, discuss_submode="why_saved")
    assert fixed.count("**Synthesis**") == 1
    syn = fixed.split("**Synthesis**")[1].split("**About this book**")[0]
    assert not syn.strip().lower().startswith("synthesis")
    assert catalog not in syn
    about = fixed.split("**About this book**")[1].strip()
    assert catalog in about or "Langdon" in about


def test_echoing_synthesis_replaced_with_narrative_weave():
    desc = (
        "## Raw memory\n"
        'Your note (the user wrote this): "I loved Origin"\n\n'
        "## Catalog (About this book)\nA Dante thriller."
    )
    books = [{"title": "Inferno", "description": desc}]
    llm = '**Synthesis**\nYou wrote: "I loved Origin".\n\n**About this book**\nA Dante thriller.'
    fixed = ensure_memory_raw_section(llm, books, discuss_submode="why_saved")
    syn = fixed.split("**Synthesis**")[1].split("**About this book**")[0]
    assert 'You wrote: "I loved Origin"' not in syn
    assert "Inferno" in syn
    assert "Origin" in syn
    assert "saved" in syn.casefold() or "because" in syn.casefold()
