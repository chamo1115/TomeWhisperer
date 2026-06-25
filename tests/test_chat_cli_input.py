"""CLI input helpers — multiline paste must not corrupt import titles."""

from app.onboarding import parse_plain_import_titles

FIVE_BOOK_PASTE = """Dune
The Martian
Project Hail Mary
The Hitchhiker's Guide to the Galaxy
Neuromancer"""


def test_parse_five_line_paste_intact():
    titles, truncated = parse_plain_import_titles(FIVE_BOOK_PASTE)
    assert truncated is False
    assert len(titles) == 5
    assert titles[0] == "Dune"
    assert titles[1] == "The Martian"
    assert titles[-1] == "Neuromancer"
    assert "DuneThe Martian" not in titles


def test_concat_bug_pattern_is_not_valid_import():
    """Regression: first+tail without newline produced DuneThe Martian."""
    corrupted = "DuneThe Martian\nProject Hail Mary\nThe Hitchhiker's Guide to the Galaxy"
    titles, _ = parse_plain_import_titles(corrupted)
    assert any("DuneThe Martian" in t for t in titles)
    assert len(titles) == 3
