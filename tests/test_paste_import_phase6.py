"""M1.68 Phase 6 — universal messy paste import (human behavior categories)."""

from __future__ import annotations

import pytest

from app.paste_import import (
    CombinedImportResult,
    parse_combined_import,
    looks_like_paste_import,
    rating_from_note_text,
)

pytestmark = pytest.mark.usefixtures("bind_stores")


def _titles(entries) -> list[str]:
    return [e.fragment for e in entries]


def _read(msg: str) -> CombinedImportResult:
    return parse_combined_import(msg)


# --- Category 1: Perfect lists ---


@pytest.mark.parametrize(
    "msg,expected",
    [
        ("Dune\nHyperion\nProject Hail Mary", ["Dune", "Hyperion", "Project Hail Mary"]),
        ("Dune\nThe Martian\nChildren of Time", ["Dune", "The Martian", "Children of Time"]),
        ("Dune, Hyperion, Foundation", ["Dune", "Hyperion", "Foundation"]),
    ],
)
def test_category1_perfect_lists(msg, expected):
    result = _read(msg)
    assert _titles(result.read_entries) == expected


# --- Category 2: Human introductions ---


def test_category2_prose_intro_read_section():
    msg = (
        "Books I've read recently:\n"
        "Dune\n"
        "Hyperion\n"
        "Foundation"
    )
    result = _read(msg)
    assert _titles(result.read_entries) == ["Dune", "Hyperion", "Foundation"]


def test_category2_here_are_finished():
    msg = (
        "Here are some books I've finished this year:\n"
        "Dune\n"
        "The Martian\n"
        "Project Hail Mary"
    )
    result = _read(msg)
    assert len(result.read_entries) == 3


def test_category2_books_i_loved_intro():
    msg = "These are some books I loved.\nDune\nHyperion"
    result = _read(msg)
    assert _titles(result.read_entries) == ["Dune", "Hyperion"]


def test_category2_intro_only_line_skipped():
    msg = (
        "Here's everything I can remember reading over the past year:\n"
        "Dune\n"
        "Hyperion"
    )
    result = _read(msg)
    assert _titles(result.read_entries) == ["Dune", "Hyperion"]


# --- Category 3: Numbered lists ---


@pytest.mark.parametrize(
    "line,expected_fragment",
    [
        ("1. Dune", "Dune"),
        ("2) Hyperion", "Hyperion"),
        ("01 Dune", "Dune"),
        ("02 Hyperion", "Hyperion"),
    ],
)
def test_category3_numbered_single_lines(line, expected_fragment):
    result = _read(f"{line}\nFoundation")
    titles = _titles(result.read_entries)
    assert expected_fragment in titles
    assert "Foundation" in titles


def test_category3_numbered_block():
    msg = "1. Dune\n2. Hyperion\n3. Foundation"
    result = _read(msg)
    assert _titles(result.read_entries) == ["Dune", "Hyperion", "Foundation"]


# --- Category 4: Bullet lists ---


@pytest.mark.parametrize(
    "bullet",
    ["- Dune", "• Dune", "* Dune"],
)
def test_category4_bullet_prefix(bullet):
    msg = f"{bullet}\n- Hyperion\n- Foundation"
    result = _read(msg)
    assert _titles(result.read_entries) == ["Dune", "Hyperion", "Foundation"]


# --- Category 5: Notes app chaos ---


def test_category5_books_to_read_header_with_maybe():
    msg = (
        "Books to read\n"
        "Dune\n"
        "Project Hail Mary\n"
        "River of Doubt\n"
        "Thinking Fast and Slow\n"
        "Maybe Hyperion?"
    )
    result = _read(msg)
    want = _titles(result.want_entries)
    assert "Dune" in want
    assert "Project Hail Mary" in want
    assert "River of Doubt" in want
    assert "Thinking Fast and Slow" in want
    assert any("Hyperion" in t for t in _titles(result.uncertain_entries))


# --- Category 6: Mixed thoughts ---


def test_category6_mixed_thoughts_status_split():
    msg = (
        "Loved Dune.\n"
        "Didn't really enjoy Foundation.\n"
        "Need to read Hyperion.\n"
        "Project Hail Mary was amazing."
    )
    result = _read(msg)
    read = {e.fragment: e for e in result.read_entries}
    want = _titles(result.want_entries)
    assert "Dune" in read
    assert read["Dune"].rating == 5
    assert read["Dune"].read_note == "loved it"
    assert "Foundation" in read
    assert read["Foundation"].rating == 2
    assert read["Foundation"].read_note == "didn't enjoy"
    assert "Project Hail Mary" in read
    assert read["Project Hail Mary"].rating == 5
    assert read["Project Hail Mary"].read_note == "amazing"
    assert any("Hyperion" in t for t in want)


# --- Category 7: Comma chaos ---


@pytest.mark.parametrize(
    "msg,expected",
    [
        (
            "Dune, Hyperion, Foundation and The Left Hand of Darkness",
            ["Dune", "Hyperion", "Foundation", "The Left Hand of Darkness"],
        ),
        (
            "Dune, Hyperion, Foundation, Project Hail Mary, Endurance",
            ["Dune", "Hyperion", "Foundation", "Project Hail Mary", "Endurance"],
        ),
    ],
)
def test_category7_comma_lists(msg, expected):
    result = _read(msg)
    assert _titles(result.read_entries) == expected


# --- Category 8: Ratings ---


def test_category8_loved_dune_rating():
    result = _read("Loved Dune.")
    assert result.read_entries[0].rating == 5
    assert result.read_entries[0].read_note == "loved it"


def test_category8_dnf_paren_note():
    result = _read("The Elegant Universe (DNF around halfway)")
    entry = result.read_entries[0]
    assert entry.rating == 2
    assert entry.read_note == "DNF around halfway"


def test_category8_amazing_prefix_rating():
    result = _read("Absolutely amazing.\nProject Hail Mary")
    assert result.read_entries[0].rating == 5
    assert result.read_entries[0].fragment == "Project Hail Mary"


def test_category8_pretty_good_rating():
    result = _read("Pretty good overall.\nHyperion")
    assert result.read_entries[0].rating == 4


def test_category8_dnf_rating():
    result = _read("Didn't finish Dune Messiah.")
    assert result.read_entries[0].rating == 2


def test_category8_dnf_keyword():
    result = _read("DNF The Elegant Universe")
    assert result.read_entries[0].rating == 2


def test_category8_hated_rating():
    result = _read("Hated Atlas Shrugged.")
    assert result.read_entries[0].rating == 2


def test_rating_from_note_text_matrix():
    assert rating_from_note_text("loved it") == 5
    assert rating_from_note_text("pretty good") == 4
    assert rating_from_note_text("dnf chapter 3") == 2
    assert rating_from_note_text("meh") == 2


# --- Category 9: Parentheses ---


def test_category9_parentheses_sentiment():
    msg = "Dune (loved)\nFoundation (meh)\nHyperion (need to read)"
    result = _read(msg)
    read = {e.fragment: e for e in result.read_entries}
    want = _titles(result.want_entries)
    assert read["Dune"].rating == 5
    assert read["Foundation"].rating == 2
    assert any("Hyperion" in t for t in want)


# --- Category 10: Authors ---


def test_category10_by_author():
    msg = (
        "Dune by Frank Herbert\n"
        "Hyperion by Dan Simmons\n"
        "Endurance by Alfred Lansing"
    )
    result = _read(msg)
    titles = _titles(result.read_entries)
    assert "Dune by Frank Herbert" in titles
    assert "Hyperion by Dan Simmons" in titles


# --- Category 11: Quotes ---


def test_category11_quoted_titles():
    msg = '"Dune"\n"Hyperion"\n"The Left Hand of Darkness"'
    result = _read(msg)
    assert _titles(result.read_entries) == [
        "Dune",
        "Hyperion",
        "The Left Hand of Darkness",
    ]


# --- Category 12: Real notes dump ---


def test_category12_read_want_maybe_sections():
    msg = (
        "Books\n"
        "Read\n"
        "Dune\n"
        "The Martian\n"
        "Hyperion\n"
        "Want\n"
        "River of Doubt\n"
        "Code of Capital\n"
        "Maybe:\n"
        "Blood Meridian"
    )
    result = _read(msg)
    read = _titles(result.read_entries)
    want = _titles(result.want_entries)
    uncertain = _titles(result.uncertain_entries)
    assert "Dune" in read
    assert "The Martian" in read
    assert "Hyperion" in read
    assert "River of Doubt" in want
    assert "Code of Capital" in want
    assert any("Blood Meridian" in t for t in uncertain)


# --- Category 13: Reddit style ---


def test_category13_reddit_status_sections():
    msg = (
        "Recently finished:\n"
        "- Dune (5/5)\n"
        "- Hyperion (4/5)\n"
        "Currently reading:\n"
        "River of Doubt\n"
        "Next:\n"
        "Lonesome Dove"
    )
    result = _read(msg)
    read = {e.fragment: e for e in result.read_entries}
    want = _titles(result.want_entries)
    assert "Dune" in read
    assert read["Dune"].rating == 5
    assert "Hyperion" in read
    assert read["Hyperion"].rating == 4
    assert any("River of Doubt" in t for t in want)
    assert any("Lonesome Dove" in t for t in want)


# --- Category 14: Goodreads copy/paste ---


def test_category14_star_line_attaches_to_previous():
    msg = (
        "Read\n"
        "Dune\n"
        "★★★★☆\n"
        "Hyperion\n"
        "★★★★★\n"
        "Want to Read\n"
        "Project Hail Mary"
    )
    result = _read(msg)
    read = {e.fragment: e for e in result.read_entries}
    want = _titles(result.want_entries)
    assert read["Dune"].rating == 4
    assert read["Hyperion"].rating == 5
    assert any("Project Hail Mary" in t for t in want)


# --- Category 15: Extremely messy ---


def test_category15_messy_human_dump():
    msg = (
        "lol here's everything I can remember\n"
        "read:\n"
        "dune\n"
        "foundation (didn't love it)\n"
        "currently reading\n"
        "river of doubt\n"
        "need to read\n"
        "hyperion\n"
        "children of time\n"
        "also fabio keeps telling me to read a man called ove"
    )
    result = _read(msg)
    read = {e.fragment.lower(): e for e in result.read_entries}
    want = [t.lower() for t in _titles(result.want_entries)]
    assert "dune" in read
    assert read["dune"].fragment == "Dune"
    assert "foundation" in read
    assert read["foundation"].fragment == "Foundation"
    assert read["foundation"].rating == 2
    assert read["foundation"].read_note == "didn't love it"
    assert any("river of doubt" in t for t in want)
    assert any(t == "hyperion" for t in want)
    assert any("children of time" in t for t in want)
    fabio_wants = [e for e in result.want_entries if e.recommender == "Fabio"]
    assert fabio_wants
    assert any("ove" in e.fragment.lower() for e in fabio_wants)


# --- Category 16: Ambiguous ---


def test_category16_maybe_not_auto_imported():
    msg = "Dune\nHyperion\nMaybe Foundation\nNot sure"
    result = _read(msg)
    assert "Dune" in _titles(result.read_entries)
    assert "Hyperion" in _titles(result.read_entries)
    assert any("Foundation" in t for t in _titles(result.uncertain_entries))
    assert "Not sure" not in _titles(result.read_entries)


# --- Category 17: Empty noise ---


def test_category17_empty_noise_not_paste():
    assert not looks_like_paste_import("I don't really remember.")


# --- Category 18: Duplicate detection ---


def test_category18_deduplicates():
    msg = "Dune\nHyperion\nDune\nHyperion"
    result = _read(msg)
    assert _titles(result.read_entries) == ["Dune", "Hyperion"]


# --- Category 19: Typos preserved for catalog match ---


def test_category19_typos_preserved_as_fragments():
    msg = "Projct Hail Mary\nDunne\nHyprion"
    result = _read(msg)
    titles = _titles(result.read_entries)
    assert "Projct Hail Mary" in titles
    assert "Dunne" in titles
    assert "Hyprion" in titles


# --- Category 20: Gold standard ---


def test_category20_gold_standard_dump():
    msg = (
        "Books I've finished recently:\n"
        "Dune (absolutely loved it)\n"
        "Project Hail Mary (also incredible)\n"
        "The Elegant Universe (DNF around halfway)\n"
        "Need to get to:\n"
        "Hyperion\n"
        "River of Doubt\n"
        "Code of Capital because Martin recommended it"
    )
    result = _read(msg)
    read = {e.fragment: e for e in result.read_entries}
    want = {e.fragment: e for e in result.want_entries}
    assert "Dune" in read
    assert read["Dune"].rating == 5
    assert "Project Hail Mary" in read
    assert read["Project Hail Mary"].rating == 5
    assert "The Elegant Universe" in read
    assert read["The Elegant Universe"].rating == 2
    assert read["The Elegant Universe"].read_note == "DNF around halfway"
    assert "Hyperion" in want
    assert "River of Doubt" in want
    martin = want.get("Code of Capital")
    assert martin is not None
    assert martin.recommender == "Martin"
    assert martin.want_note and "recommended" in martin.want_note.lower()


def test_looks_like_paste_import_mixed_prose():
    msg = (
        "Loved Dune.\n"
        "Didn't really enjoy Foundation.\n"
        "Need to read Hyperion."
    )
    assert looks_like_paste_import(msg)


def test_title_dash_note_without_author():
    """'Series Title - note mentioning by Someone' must not treat note as author."""
    msg = (
        "- [ ] The Genius Biographies - a series of many biographies by Walter Isaacson. "
        "Includes Leonardo DaVincci\n"
        "- [ ] Hyperion"
    )
    result = _read(msg)
    by_title = {e.fragment: e for e in result.want_entries}
    entry = by_title["The Genius Biographies"]
    note = entry.want_note or entry.read_note or ""
    assert "Walter Isaacson" in note
    assert "Isaacson" not in entry.fragment


def test_title_dash_note_custom_no_author():
    msg = (
        "- [ ] Material Wor Conway - bought it and waiting for the right time.\n"
        "- [ ] Hyperion"
    )
    result = _read(msg)
    by_title = {e.fragment: e for e in result.want_entries}
    entry = by_title["Material Wor Conway"]
    note = entry.want_note or entry.read_note or ""
    assert "waiting for the right time" in note
