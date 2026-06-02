"""Recommendation candidate filters."""

from app.rec_constraints import filter_candidates_for_request


def test_filter_drops_dune_when_avoided():
    candidates = [
        {"id": 1, "title": "Dune Messiah", "author": "Frank Herbert", "genres": "sci-fi"},
        {"id": 2, "title": "Sapiens", "author": "Harari", "genres": "non-fiction,history"},
    ]
    entities = {"rec_avoid": "Dune series"}
    out = filter_candidates_for_request(candidates, entities, "stay away from Dune")
    assert all("dune" not in c["title"].lower() for c in out)
    assert any(c["id"] == 2 for c in out)
