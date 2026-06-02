"""Routing: refined rec requests → recommend + fresh retrieve, not discuss."""

from app.discuss_utils import (
    apply_discuss_override,
    extract_refined_rec_want,
    looks_like_discuss_followup,
    looks_like_refined_rec_request,
)
from app.rec_constraints import finalize_rec_entities


ALCHEMIST_MSG = (
    "Can you recommend something closer to The Alchemist's and Siddhartha's "
    "narrative approach — philosophical depth without being preachy?"
)


def test_refined_rec_detected():
    assert looks_like_refined_rec_request(ALCHEMIST_MSG)


def test_refined_rec_not_discuss_followup():
    ctx = "Last recommendations: 1. Demian 2. The Stranger 3. Notes from Underground"
    assert not looks_like_discuss_followup(ALCHEMIST_MSG, ctx)


def test_apply_discuss_override_forces_recommend():
    actions = apply_discuss_override(ALCHEMIST_MSG, ctx := "Last recommendations: Demian", ["discuss"])
    assert "recommend" in actions
    assert "discuss" not in actions


def test_finalize_rec_entities_sets_want_and_exclude():
    entities = finalize_rec_entities(
        ALCHEMIST_MSG,
        {},
        has_recommend=True,
    )
    assert entities.get("exclude_prior_recommendations") is True
    assert entities.get("rec_want")
    assert "closer" in entities["rec_want"].lower() or "alchemist" in entities["rec_want"].lower()
    assert entities.get("rec_query")


def test_why_pick_still_discuss():
    msg = "Why did you pick #2?"
    ctx = "Last recommendations: 1. Demian 2. The Stranger"
    assert not looks_like_refined_rec_request(msg)
    assert looks_like_discuss_followup(msg, ctx)
    actions = apply_discuss_override(msg, ctx, ["discuss", "recommend"])
    assert actions == ["discuss"]


def test_similar_genre_rec_not_refined():
    msg = "I finished The Martian, recommend similar sci-fi"
    assert not looks_like_refined_rec_request(msg)

