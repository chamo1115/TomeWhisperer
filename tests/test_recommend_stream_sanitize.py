"""Tests for streamed recommendation sanitization and pick counts."""

from app.rec_constraints import infer_requested_pick_count
from app.recommend_stream_parse import parse_streamed_pick_ids
from app.recommend_stream_sanitize import (
    sanitize_recommend_stream_leakage,
    stream_recommend_needs_rerender,
    streamed_output_recommends_reads,
)


def test_infer_requested_pick_count_three():
    assert infer_requested_pick_count("Can you recommend 3 new books?", {}) == (3, 3)


def test_infer_requested_pick_count_default():
    assert infer_requested_pick_count("suggest my next read", {}) == (2, 3)


def test_sanitize_recommend_stream_leakage():
    text = (
        "Here are picks.\n\n1. *Dune* by Frank Herbert\n   Great read.\n\n"
        "Last recommendations (user may say 'add first'):\n1. id=4771: Foo"
    )
    cleaned = sanitize_recommend_stream_leakage(text)
    assert "Last recommendations" not in cleaned
    assert "*Dune*" in cleaned


def test_streamed_output_recommends_reads():
    read_list = [{"id": 10, "title": "The Martian", "author": "Andy Weir"}]
    candidates = [
        {"id": 10, "title": "The Martian", "author": "Andy Weir"},
        {"id": 11, "title": "Project Hail Mary", "author": "Andy Weir"},
    ]
    text = "1. *The Martian* by Andy Weir\n   Survival sci-fi.\n"
    assert streamed_output_recommends_reads(text, read_list, candidates)


def test_parse_streamed_pick_ids_skips_read_list():
    read_list = [{"id": 10, "title": "The Martian", "author": "Andy Weir"}]
    candidates = [
        {"id": 10, "title": "The Martian", "author": "Andy Weir"},
        {"id": 11, "title": "Project Hail Mary", "author": "Andy Weir"},
    ]
    text = "1. *The Martian* by Andy Weir\n2. *Project Hail Mary* by Andy Weir\n"
    assert parse_streamed_pick_ids(text, candidates, read_list=read_list) == [11]


def test_stream_recommend_needs_rerender_on_martian_pick():
    read_list = [{"id": 10, "title": "The Martian", "author": "Andy Weir"}]
    candidates = [
        {"id": 10, "title": "The Martian", "author": "Andy Weir"},
        {"id": 11, "title": "Project Hail Mary", "author": "Andy Weir"},
        {"id": 12, "title": "Dune", "author": "Frank Herbert"},
    ]
    text = (
        "Two picks.\n\n1. *The Martian* by Andy Weir\n   You read this.\n\n"
        "2. *Dune* by Frank Herbert\n   Epic.\n"
    )
    assert stream_recommend_needs_rerender(
        text,
        [12],
        read_list,
        candidates,
        min_count=2,
    )
