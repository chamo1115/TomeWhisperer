"""M1.73b Phase 3 — Synthesis post-process + PP19 fallbacks (no N-friends filler)."""

from __future__ import annotations

import re

from app.memory_retrieve import (
    _default_synthesis,
    _looks_like_n_friends_filler,
    ensure_memory_raw_section,
)


def _anathem_desc(*, with_note: bool = True) -> str:
    note = (
        'Your note (the user wrote this): "my own denseness reason"\n'
        if with_note
        else ""
    )
    return (
        "## Raw memory\n"
        f"{note}"
        "Friend recommendations (attribute each to the named friend — NOT the user):\n"
        '- *Maya* (whisper): "world-building for weeks"\n'
        '- *Jordan* (whisper): "long flight"\n'
        '- *Priya* (whisper): "loved last year"\n\n'
        "## Catalog (About this book)\n"
        "A dense philosophical SF novel about monks and parallel worlds."
    )


def test_default_why_weaves_note_and_friend_angles():
    syn = _default_synthesis(
        discuss_submode="why_saved",
        friends=[
            ("Maya", "world-building for weeks"),
            ("Jordan", "long flight"),
            ("Priya", "loved last year"),
        ],
        user_notes=["my own denseness reason"],
    )
    lower = syn.lower()
    assert "denseness" in lower
    assert "maya" in lower and "jordan" in lower and "priya" in lower
    assert "3 friends" not in lower
    assert "pointed you here" not in lower
    assert "friends on file:" not in lower
    assert "(" not in syn or "world-building for…" not in syn


def test_default_who_names_all_friends():
    syn = _default_synthesis(
        discuss_submode="who_recommended",
        friends=[
            ("Maya", "world-building for weeks"),
            ("Jordan", "long flight"),
            ("Priya", "loved last year"),
        ],
        user_notes=[],
    )
    assert "Maya" in syn and "Jordan" in syn and "Priya" in syn
    assert "3 friends" not in syn.lower()
    assert not syn.lower().startswith("you saved")


def test_why_never_attributes_friend_note_as_user():
    desc = (
        "## Raw memory\n"
        "Friend recommendations (attribute each to the named friend — NOT the user):\n"
        '- *Elena* (whisper): "Quiet and devastating — pairs perfectly with Ishiguro"\n\n'
        "## Catalog (About this book)\n"
        "A novel about an artificial friend."
    )
    books = [{"title": "Klara and the Sun", "description": desc}]
    llm = (
        "**Synthesis**\n"
        "You saved this because it felt quiet and devastating.\n\n"
        "**About this book**\nAn artificial friend."
    )
    fixed = ensure_memory_raw_section(llm, books, discuss_submode="why_saved")
    syn = fixed.split("**Synthesis**")[1].split("**About")[0]
    assert "Elena" in syn
    assert not re.search(r"(?i)you saved this because.{0,40}quiet and devastating", syn)


def test_why_friend_named_keeps_preferred_rich_prose():
    """Preferred Klara shape: rich 'you were drawn' prose that names Elena — leave it alone."""
    desc = (
        "## Raw memory\n"
        "Friend recommendations (attribute each to the named friend — NOT the user):\n"
        '- *Elena* (whisper): "Quiet and devastating — pairs perfectly with the Ishiguro '
        'already on your want list."\n\n'
        "## Catalog (About this book)\n"
        "Klara is an Artificial Friend who observes humans."
    )
    books = [{"title": "Klara and the Sun", "description": desc}]
    llm = (
        "**Synthesis**\n"
        "You saved *Klara and the Sun* because you were drawn to its quiet yet profound "
        "narrative, which aligns with your appreciation for thought-provoking fiction that "
        "explores deep questions about humanity. Elena’s recommendation highlighted how it "
        "pairs perfectly with other Ishiguro novels on your want list, emphasizing its "
        "introspective quality and emotional depth.\n\n"
        "**About this book**\nKlara observes humans."
    )
    fixed = ensure_memory_raw_section(llm, books, discuss_submode="why_saved")
    syn = fixed.split("**Synthesis**")[1].split("**About")[0]
    assert "you were drawn" in syn.lower()
    assert "Elena" in syn
    assert "that's the reason on file" not in syn.lower()
    assert "quiet yet profound" in syn.lower()


def test_why_friend_only_thin_upgraded_to_rich_klara_shape():
    """One-liner / dry stubs must become the preferred 2-sentence Klara Synthesis."""
    desc = (
        "## Raw memory\n"
        "Friend recommendations (attribute each to the named friend — NOT the user):\n"
        '- *Elena* (whisper): "Quiet and devastating — pairs perfectly with the Ishiguro '
        'already on your want list."\n\n'
        "## Catalog (About this book)\n"
        "Klara is an Artificial Friend."
    )
    books = [{"title": "Klara and the Sun", "description": desc}]
    for stub in (
        "You noted its profound impact on your reading list after hearing about it from Elena.",
        "*Elena* recommended this — quiet and devastating. That's the reason on file for why it's here.",
    ):
        llm = f"**Synthesis**\n{stub}\n\n**About this book**\nKlara."
        fixed = ensure_memory_raw_section(llm, books, discuss_submode="why_saved")
        syn = fixed.split("**Synthesis**")[1].split("**About")[0]
        assert "you were drawn" in syn.lower()
        assert "Elena" in syn
        assert "pairs perfectly" in syn.lower()
        assert "that's the reason on file" not in syn.lower()
        assert len(syn) > 160


def test_who_always_appends_user_note_when_missing():
    desc = (
        "## Raw memory\n"
        'Your note (the user wrote this): "I want the slow philosophical SF denseness '
        'for a long weekend — my own reason"\n'
        "Friend recommendations (attribute each to the named friend — NOT the user):\n"
        '- *Maya* (whisper): "The world-building will stick with you for weeks"\n'
        '- *Jordan* (whisper): "Start it on a long flight — trust me"\n'
        '- *Priya* (whisper): "Reminds me of the books you loved last year"\n\n'
        "## Catalog (About this book)\n"
        "Anathem is a work of great scope."
    )
    books = [{"title": "Anathem", "description": desc}]
    llm = (
        "**Synthesis**\n"
        "*Maya*, *Jordan*, and *Priya* all pointed you towards *Anathem*. Maya emphasized "
        "its world-building, Jordan suggested starting it on a long flight, and Priya noted "
        "how it reminded her of books you loved last year.\n\n"
        "**About this book**\nScope."
    )
    fixed = ensure_memory_raw_section(llm, books, discuss_submode="who_recommended")
    syn = fixed.split("**Synthesis**")[1].split("**About")[0]
    assert "Maya" in syn and "Priya" in syn
    assert "your own note" in syn.lower()
    assert "denseness" in syn.lower() or "long weekend" in syn.lower()
    assert "its the " not in syn.lower()


def test_why_underattributed_anathem_gets_all_three_friends():
    """When LLM omits Priya, weave preferred friends-like beat with all three names."""
    desc = (
        "## Raw memory\n"
        'Your note (the user wrote this): "I want the slow philosophical SF denseness '
        'for a long weekend — my own reason"\n'
        "Friend recommendations (attribute each to the named friend — NOT the user):\n"
        '- *Maya* (whisper): "The world-building will stick with you for weeks"\n'
        '- *Jordan* (whisper): "Start it on a long flight — trust me"\n'
        '- *Priya* (whisper): "Reminds me of the books you loved last year"\n\n'
        "## Catalog (About this book)\n"
        "Anathem is a work of great scope."
    )
    books = [{"title": "Anathem", "description": desc}]
    llm = (
        "**Synthesis**\n"
        "Maya highlighted the intricate world-building, while Jordan suggested starting "
        "it on a long flight.\n\n"
        "**About this book**\nAnathem is a work of great scope."
    )
    fixed = ensure_memory_raw_section(llm, books, discuss_submode="why_saved")
    syn = fixed.split("**Synthesis**")[1].split("**About")[0]
    assert "Maya" in syn and "Jordan" in syn and "Priya" in syn
    assert "friends like" in syn.lower() or "further solidified" in syn.lower()
    assert "highlighted reminds me" not in syn.lower()


def test_who_underattributed_uses_preferred_complete_shape():
    desc = (
        "## Raw memory\n"
        'Your note (the user wrote this): "I want the slow philosophical SF denseness '
        'for a long weekend — my own reason"\n'
        "Friend recommendations (attribute each to the named friend — NOT the user):\n"
        '- *Maya* (whisper): "The world-building will stick with you for weeks"\n'
        '- *Jordan* (whisper): "Start it on a long flight — trust me"\n'
        '- *Priya* (whisper): "Reminds me of the books you loved last year"\n\n'
        "## Catalog (About this book)\n"
        "Anathem is a work of great scope."
    )
    books = [{"title": "Anathem", "description": desc}]
    llm = (
        "**Synthesis**\n"
        "Maya highlighted world-building while Jordan mentioned a long flight.\n\n"
        "**About this book**\nScope."
    )
    fixed = ensure_memory_raw_section(llm, books, discuss_submode="who_recommended")
    syn = fixed.split("**Synthesis**")[1].split("**About")[0]
    assert "Maya" in syn and "Jordan" in syn and "Priya" in syn
    assert "all recommended" in syn.lower()
    assert "your own note" in syn.lower() or "denseness" in syn.lower()


def test_empty_evidence_no_invented_diary():
    desc = (
        "## Raw memory\n"
        "No user note or friend recommendations on file for this title.\n\n"
        "## Catalog (About this book)\n"
        "A groundbreaking exploration of gender on an ice planet."
    )
    books = [{"title": "The Left Hand of Darkness", "description": desc}]
    llm = (
        "**Synthesis**\n"
        "You saved this because you were drawn to its groundbreaking exploration "
        "of gender on an ice planet.\n\n"
        "**About this book**\nGender on ice."
    )
    fixed = ensure_memory_raw_section(llm, books, discuss_submode="why_saved")
    syn = fixed.split("**Synthesis**")[1].split("**About")[0].lower()
    assert "groundbreaking exploration" not in syn
    assert "no note" in syn or "on your list" in syn
    assert "ice planet" not in syn


def test_who_does_not_open_with_you_saved():
    desc = (
        "## Raw memory\n"
        'Your note (the user wrote this): "denseness for a weekend"\n'
        "Friend recommendations (attribute each to the named friend — NOT the user):\n"
        '- *Maya* (whisper): "world-building for weeks"\n'
        '- *Jordan* (whisper): "long flight"\n'
        '- *Priya* (whisper): "loved last year"\n\n'
        "## Catalog (About this book)\n"
        "Philosophical SF."
    )
    books = [{"title": "Anathem", "description": desc}]
    llm = (
        "**Synthesis**\n"
        "You saved Anathem because denseness, and Priya linked it to last year.\n\n"
        "**About this book**\nSF."
    )
    fixed = ensure_memory_raw_section(llm, books, discuss_submode="who_recommended")
    syn = fixed.split("**Synthesis**")[1].split("**About")[0].strip()
    assert not syn.lower().startswith("you saved")
    assert "Maya" in syn and "Jordan" in syn and "Priya" in syn


def test_n_friends_filler_replaced_on_assemble():
    books = [{"title": "Anathem", "description": _anathem_desc()}]
    llm = (
        "**Synthesis**\n"
        "You have your own note on file, and 3 friends also pointed you here.\n\n"
        "**About this book**\nMonks."
    )
    fixed = ensure_memory_raw_section(llm, books, discuss_submode="why_saved")
    syn = fixed.split("**Synthesis**")[1].split("**About")[0]
    assert "pointed you here" not in syn.lower()
    assert "3 friends" not in syn.lower()
    assert "denseness" in syn.lower()
    assert "Maya" in syn


def test_s1_only_note_stays_honest():
    desc = (
        "## Raw memory\n"
        'Your note (the user wrote this): "bought after the bookstore talk"\n\n'
        "## Catalog (About this book)\n"
        "A quiet novel."
    )
    books = [{"title": "Only Note Book", "description": desc}]
    fixed = ensure_memory_raw_section(
        "**Synthesis**\nPlaceholder.\n\n**About this book**\nQuiet.",
        books,
        discuss_submode="why_saved",
    )
    syn = fixed.split("**Synthesis**")[1].split("**About")[0]
    assert "bookstore talk" in syn.lower() or "bought after" in syn.lower()
    assert "Maya" not in syn
    assert "friend" not in syn.lower() or "no friend" in syn.lower()


def test_s2_one_friend_exactly_in_synthesis():
    desc = (
        "## Raw memory\n"
        "Friend recommendations (attribute each to the named friend — NOT the user):\n"
        '- *Casey* (whisper): "perfect for a rainy weekend"\n\n'
        "## Catalog (About this book)\n"
        "A cozy read."
    )
    books = [{"title": "One Friend Smoke Book", "description": desc}]
    fixed = ensure_memory_raw_section(
        "**Synthesis**\n\n**About this book**\nCozy.",
        books,
        discuss_submode="why_saved",
    )
    syn = fixed.split("**Synthesis**")[1].split("**About")[0]
    assert "Casey" in syn
    assert "3 friends" not in syn.lower()
    assert syn.lower().count("casey") == 1


def test_catalog_bleed_stripped_from_synthesis():
    desc = _anathem_desc(with_note=False)
    books = [{"title": "Anathem", "description": desc}]
    llm = (
        "**Synthesis**\n"
        "A dense philosophical SF novel about monks and parallel worlds is why you saved this.\n\n"
        "**About this book**\nMonks."
    )
    fixed = ensure_memory_raw_section(llm, books, discuss_submode="why_saved")
    syn = fixed.split("**Synthesis**")[1].split("**About")[0]
    # Either stripped and replaced with friend weave, or catalog chunk removed
    assert "dense philosophical SF novel about monks" not in syn
    assert "Maya" in syn or "recommended" in syn.lower()


def test_genre_metadata_bleed_stripped_from_circe_shaped_synthesis():
    """Genres: Mythology / Historical Fiction must not appear as the save reason."""
    desc = (
        "## Raw memory\n"
        'Read note (the user wrote this): "slow then gorgeous via Lex Fridman — '
        'Heard Lex Fridman mention it"\n\n'
        "## Catalog (About this book)\n"
        "In the house of Helios, god of the sun and mightiest of the Titans, "
        "a daughter is born. But Circe is a strange child."
    )
    books = [
        {
            "title": "Circe",
            "description": desc,
            "genres": "Fantasy, Mythology, Historical Fiction, Retellings",
        }
    ]
    llm = (
        "**Synthesis**\n"
        "You finished Circe after hearing Lex Fridman mention it. "
        "The mythology and historical fiction angle likely drew you in.\n\n"
        "**About this book**\nIn the house of Helios..."
    )
    fixed = ensure_memory_raw_section(llm, books, discuss_submode="why_saved")
    syn = fixed.split("**Synthesis**")[1].split("**About")[0]
    assert "mythology" not in syn.lower()
    assert "historical fiction" not in syn.lower()
    assert "Lex Fridman" in syn or "lex fridman" in syn.lower()
    about = fixed.split("**About this book**")[1]
    # Mid-cut model About should be replaced by a complete catalog sentence.
    assert about.strip().endswith((".", "!", "?"))
    assert "Helios" in about


def test_catalog_blurb_does_not_mid_cut_sentence():
    from app.memory_retrieve import extract_catalog_blurb_from_description

    desc = (
        "## Catalog (About this book)\n"
        "Anathem, the latest invention by the New York Times bestselling author of "
        "Cryptonomicon and The Baroque Cycle, is a magnificent creation: a work of "
        "great scope, intelligence, and imagination that ushers readers into a "
        "recognizable — yet strangely inverted — world. "
        "Fraa Erasmas is a young avout living in the Concent of Saunt Edhar, a "
        "sanctuary for mathematicians, scientists, and philosophers, protected from "
        "the corrupt and powerful."
    )
    blurb = extract_catalog_blurb_from_description(desc)
    assert blurb.endswith((".", "!", "?"))
    assert "corrupt" in blurb.lower()
    assert not blurb.endswith("corrupt")  # old 420-cap mid-cut
