"""Tests for M1.75f work_origin and franchise_key tagging."""

from __future__ import annotations

from app.catalog_ip_tags import (
    apply_ip_tags_to_row,
    infer_franchise_key,
    infer_work_origin,
    is_juvenile_title_row,
    refresh_search_blob_ip,
)
from app.catalog_rules_enrich import rules_enrich_row


def test_infer_star_wars_licensed_ip():
    title = "Star Wars: Heir to the Empire"
    text = f"{title} media tie-in novel by Timothy Zahn"
    key = infer_franchise_key(text, title)
    assert key == "star_wars"
    assert infer_work_origin(text, title, key) == "licensed_ip"


def test_infer_lotr_series():
    title = "The Fellowship of the Ring"
    text = f"{title} J.R.R. Tolkien fantasy series book 1"
    key = infer_franchise_key(text, title)
    assert key == "middle_earth"
    assert infer_work_origin(text, title, key) == "series"


def test_infer_standalone_literary():
    title = "Beloved"
    text = f"{title} Toni Morrison literary fiction"
    assert infer_franchise_key(text, title) is None
    assert infer_work_origin(text, title) == "standalone"


def test_rules_enrich_sets_ip_fields():
    row = {
        "title": "Harry Potter and the Sorcerer's Stone",
        "author": "J.K. Rowling",
        "description": "Young wizard attends magic school. Book 1 in the series.",
        "subjects": "fantasy, young adult",
        "enrichment_tier": "C",
    }
    out = rules_enrich_row(row)
    assert out["enrichment_version"] == "m1.75f-rules-1"
    assert out["franchise_key"] == "harry_potter"
    assert out["work_origin"] == "series"
    assert "harry potter" in out["search_text_blob"].lower()


def test_apply_ip_tags_preserves_llm_enrichment():
    row = {
        "title": "Dune",
        "author": "Frank Herbert",
        "enrichment_version": "m1.75c-poc-1",
        "enrichment_tier": "A",
        "search_text_blob": "Dune Frank Herbert survival",
        "tropes": ["survival", "political-intrigue"],
    }
    out = refresh_search_blob_ip(apply_ip_tags_to_row(row))
    assert out["franchise_key"] == "dune"
    assert out["work_origin"] in ("series", "standalone")
    assert out["enrichment_version"] == "m1.75c-poc-1"
    assert "dune" in out["search_text_blob"].lower()


def test_juvenile_title_detection():
    row = {"title": "Ms. Coco Is Loco!", "author": "Dan Gutman", "subjects": "fiction"}
    assert is_juvenile_title_row(row)
