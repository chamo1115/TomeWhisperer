"""Tests for recommendation constraint extraction."""

from app.rec_constraints import _extract_topic_rec_want, infer_rec_constraints


def test_extract_energy_evolution_topic():
    msg = (
        "Are there any books that talk about how energy sources "
        "shaped human evolution?"
    )
    assert _extract_topic_rec_want(msg) == (
        "Books about how energy sources shaped human evolution"
    )
    entities = infer_rec_constraints(msg, {})
    assert "energy sources" in entities["rec_want"].lower()
