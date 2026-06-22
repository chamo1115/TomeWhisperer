"""Tests for M1.75e rules enrichment and catalog hygiene."""

from __future__ import annotations

from app.catalog_hygiene_ol import dedupe_rows, fix_title, hygiene_pass, is_picture_board_book
from app.catalog_rules_enrich import infer_tropes_from_text, needs_rules_reenrich, rules_enrich_row


def test_fix_dune_house_atreides_title():
    row = {
        "ol_work_key": "/works/OL19618275W",
        "title": "Dune",
        "author": "Brian Herbert, Kevin J. Anderson",
        "description": "House Atreides and the Bene Gesserit Sisterhood are targeted.",
    }
    fixed = fix_title(row)
    assert fixed["title"] == "Dune: House Atreides"


def test_rules_enrich_altered_carbon():
    row = {
        "title": "Altered Carbon",
        "author": "Richard K. Morgan",
        "description": "In the twenty-fifth century, human personalities can be stored digitally and downloaded into new bodies.",
        "subjects": "science fiction, cyberpunk, mystery",
        "enrichment_tier": "C",
    }
    out = rules_enrich_row(row)
    assert out["enrichment_version"] == "m1.75f-rules-1"
    assert "soft-sci-fi" in out["tropes"] or "murder-mystery" in out["tropes"]
    assert len(out["search_text_blob"]) > 20
    assert len(out["llm_pitch_snippet"]) >= 20


def test_infer_tropes_historical_thriller():
    tropes = infer_tropes_from_text("historical fiction thriller set in latin america")
    assert "historical-fiction" in tropes
    assert "psychological-thriller" in tropes


def test_picture_book_detection():
    row = {"title": "Llama Llama Red Pajama", "author": "Anna Dewdney", "subjects": "Picture books"}
    assert is_picture_board_book(row)


def test_dedupe_keeps_enriched_row():
    a = {
        "title": "Example",
        "author": "Author",
        "first_publish_year": 2000,
        "enrichment_tier": "C",
        "tropes": [],
        "description": "",
        "avg_rating": 5.0,
        "ol_work_key": "/works/OL1",
    }
    b = {
        "title": "Example",
        "author": "Author",
        "first_publish_year": 2000,
        "enrichment_tier": "A",
        "tropes": ["murder-mystery", "literary-fiction"],
        "description": "A long enough description for tier A quality matching in the catalog.",
        "avg_rating": 4.0,
        "ol_work_key": "/works/OL2",
    }
    out, removed = dedupe_rows([a, b])
    assert removed == 1
    assert len(out) == 1
    assert out[0]["ol_work_key"] == "/works/OL2"


def test_hygiene_adds_canonical_dune():
    result = hygiene_pass([])
    titles = {r["title"] for r in result["rows"]}
    assert "Dune" in titles
    assert "Crime and Punishment" in titles
    assert result["stats"]["canonical_added"] == 2


def test_needs_rules_reenrich_tier_c():
    assert needs_rules_reenrich({"enrichment_tier": "C", "enrichment_version": "m1.75c-poc-1"})
    assert not needs_rules_reenrich(
        {
            "enrichment_tier": "A",
            "enrichment_version": "m1.75f-rules-1",
            "tropes": ["survival"],
            "work_origin": "standalone",
        }
    )
