"""Backlog recommendation stream pick parsing."""

from app.nodes.recommend import _parse_backlog_stream_picks


def test_parse_bold_and_italic_backlog_titles():
    cleaned = """Here are three picks from your want list:

1. **East of Eden** — Steinbeck | *A family saga*
2. *The Master and Margarita* — Bulgakov | *Satirical fantasy*
3. *Why Fish Don't Exist* — Lulu Miller | *Science memoir*
"""
    candidates = [
        {"key": "custom:0", "title": "East of Eden", "author": "Steinbeck"},
        {"key": "custom:1", "title": "The Master and Margarita", "author": "Bulgakov"},
        {"key": "custom:2", "title": "Why Fish Don't Exist", "author": "Lulu Miller"},
    ]
    picks = _parse_backlog_stream_picks(cleaned, candidates)
    assert [p["title"] for p in picks] == [
        "East of Eden",
        "The Master and Margarita",
        "Why Fish Don't Exist",
    ]
