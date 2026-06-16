"""Tests for streamed recommendation parsing."""

from app.recommend_stream_parse import parse_streamed_pick_ids


def _cand(book_id: int, title: str, author: str) -> dict:
    return {"id": book_id, "title": title, "author": author}


def test_parse_streamed_pick_ids():
    text = """
Here are three picks from your reads.

1. *The Martian* by Andy Weir
   Like your sci-fi picks, this survival story…

2. *Project Hail Mary* by Andy Weir
   Same author voice…
"""
    ids = parse_streamed_pick_ids(
        text,
        [
            _cand(10, "The Martian", "Andy Weir"),
            _cand(11, "Project Hail Mary", "Andy Weir"),
            _cand(12, "Dune", "Frank Herbert"),
        ],
        read_list=[],
    )
    assert ids == [10, 11]
