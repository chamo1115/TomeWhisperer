"""M1.8 Phase 3 — backlog postprocess (pool, intro, anchors, footer)."""

from __future__ import annotations

from app.backlog_postprocess import (
    constrain_backlog_pick_keys,
    dedupe_read_anchors_in_out,
    filter_backlog_stream_to_picks,
    pinned_backlog_intro,
    postprocess_backlog_recommend_out,
)
from app.llm import BacklogPickNote, BacklogRecommendOut
from app.moment_nav import what_next_agent_message
from app.purchase_links import recommendation_footer_lines


def _candidates():
    return [
        {"key": "book:1", "title": "Alpha", "author": "A"},
        {"key": "book:2", "title": "Beta", "author": "B"},
        {"key": "book:3", "title": "Gamma", "author": "C"},
        {"key": "book:4", "title": "Delta", "author": "D"},
    ]


def test_constrain_backlog_pick_keys_replaces_out_of_pool():
    keys = ["book:99", "book:2", "book:3"]
    out = constrain_backlog_pick_keys(
        keys, _candidates(), pick_min=3, pick_max=3
    )
    assert out == ["book:2", "book:3", "book:1"]


def test_pinned_intro_neutral_no_mood_invention():
    intro = pinned_backlog_intro(
        pick_count=3,
        backlog_size=42,
        reader_state={
            "persona": {
                "top_genres": [
                    {"genre": "fiction", "weight": 1.0},
                    {"genre": "suspense", "weight": 0.8},
                ]
            },
            "trajectory": {},
        },
    )
    assert "42" in intro
    assert "weighted" not in intro.lower()
    assert "Grisham" not in intro
    assert "fiction" in intro.lower() or "suspense" in intro.lower()


def test_postprocess_pinned_replaces_intro():
    out = BacklogRecommendOut(
        intro="A mix of suspense and philosophical depth for your mood today.",
        pick_keys=["book:99", "book:1", "book:2"],
        pick_notes=[
            BacklogPickNote(candidate_key="book:99", blurb="Note missing."),
            BacklogPickNote(candidate_key="book:1", blurb="Note on Alpha."),
            BacklogPickNote(candidate_key="book:2", blurb="Note on Beta."),
        ],
        follow_up="Want me to compare these two picks?",
    )
    processed = postprocess_backlog_recommend_out(
        out,
        _candidates(),
        [],
        user_msg=what_next_agent_message(),
        reader_state={"persona": {}},
        backlog_size=50,
        pick_min=3,
        pick_max=3,
    )
    assert "suspense" not in processed.intro.lower()
    assert "50" in processed.intro
    assert processed.pick_keys == ["book:1", "book:2", "book:3"]
    assert "compare two" in processed.follow_up.lower()


def test_dedupe_read_anchors_strips_second_mention():
    reads = [
        {"title": "The Martian", "author": "Weir", "read_note": "sci-fi survival"},
        {"title": "Dune", "author": "Herbert", "read_note": "epic desert"},
    ]
    out = BacklogRecommendOut(
        intro="Picks:",
        pick_keys=["book:1", "book:2"],
        pick_notes=[
            BacklogPickNote(
                candidate_key="book:1",
                blurb="Like The Martian, this is problem-solving sci-fi.",
            ),
            BacklogPickNote(
                candidate_key="book:2",
                blurb="After The Martian, this legal thriller shifts tone.",
            ),
        ],
        follow_up="Which number?",
    )
    fixed = dedupe_read_anchors_in_out(out, _candidates()[:2], reads)
    assert "Martian" in fixed.pick_notes[0].blurb
    assert "Martian" not in fixed.pick_notes[1].blurb


def test_filter_backlog_stream_drops_out_of_pool_sections():
    cleaned = (
        "Invented mood intro.\n\n"
        "1. *Alpha* by A\n   Alpha blurb.\n\n"
        "2. *Offlist* by X\n   Should drop.\n\n"
        "3. *Beta* by B\n   Beta blurb.\n"
    )
    picks = [{"title": "Alpha", "key": "book:1"}, {"title": "Beta", "key": "book:2"}]
    text = filter_backlog_stream_to_picks(cleaned, picks)
    assert "Offlist" not in text
    assert "Alpha" in text
    assert "Beta" in text
    import re

    assert re.search(r"^1\.\s+\*Alpha\*", text, re.M)


def test_want_list_footer_three_picks():
    lines = recommendation_footer_lines(from_want_list=True, pick_count=3)
    assert "compare two picks" in lines[0].lower()
    assert "which number" in lines[0].lower()
