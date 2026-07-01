"""CLI input helpers — multiline paste must not corrupt import titles."""

from io import StringIO

from app.onboarding import parse_plain_import_titles
from scripts.chat_cli import collect_message_from_lines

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


def test_collect_message_single_line():
    msg = collect_message_from_lines(
        "list my want list\n",
        has_pending=lambda: False,
        read_line=lambda: "",
    )
    assert msg == "list my want list"


def test_collect_message_drains_paste_burst():
    buffer = StringIO(
        "- [ ] Dune\n"
        "- [ ] The Martian\n"
        "- [ ] Hyperion\n"
    )
    lines = buffer.readlines()
    idx = {"i": 0}

    def read_line() -> str:
        i = idx["i"]
        idx["i"] += 1
        return lines[i] if i < len(lines) else ""

    idx["i"] = 1  # lines[0] is the first line passed into collect_message_from_lines
    msg = collect_message_from_lines(
        lines[0],
        has_pending=lambda: idx["i"] < len(lines),
        read_line=read_line,
    )
    assert msg.count("\n") == 2
    assert "Dune" in msg and "Hyperion" in msg
