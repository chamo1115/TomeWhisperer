"""Routing: refined rec requests → recommend + fresh retrieve, not discuss."""

from app.discuss_utils import (
    apply_discuss_override,
    extract_named_book_for_search,
    extract_refined_rec_want,
    looks_like_discuss_followup,
    looks_like_rec_refinement_request,
    looks_like_refined_rec_request,
    redirect_discuss_to_recommend_topic,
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


PSYCH_REFINE_MSG = "Can you give me a recommendation that is more psychologically driven?"


def test_rec_refinement_detected():
    assert looks_like_rec_refinement_request(PSYCH_REFINE_MSG)


def test_rec_refinement_forces_recommend_not_discuss():
    ctx = "Last recommendations: 1. Demian 2. The Stranger 3. Notes from Underground"
    assert not looks_like_discuss_followup(PSYCH_REFINE_MSG, ctx)
    actions = apply_discuss_override(PSYCH_REFINE_MSG, ctx, ["discuss"])
    assert actions == ["recommend"]


def test_rec_refinement_finalize_entities():
    entities = finalize_rec_entities(PSYCH_REFINE_MSG, {}, has_recommend=True)
    assert entities.get("exclude_prior_recommendations") is True
    assert "psychologically" in (entities.get("rec_want") or "").lower()


def test_why_like_named_book_stays_discuss_without_context():
    msg = "Why do you think I'll like The Time Traveler's Wife?"
    assert apply_discuss_override(msg, "", ["recommend"]) == ["discuss"]


def test_why_like_named_book_no_redirect_topic():
    allowed = [{"title": "The Time Traveler's Wife", "author": "Audrey Niffenegger"}]
    assert extract_named_book_for_search(msg := "Why do you think I'll like The Time Traveler's Wife?") is None
    assert redirect_discuss_to_recommend_topic(msg, allowed) is None

