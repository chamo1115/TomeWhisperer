"""WS-C — Catalog shelf rows without cover_url should enrich on My books open."""

from __future__ import annotations

from app.book_card_access import shelf_row_needs_cover_enrich


def test_shelf_row_needs_cover_enrich_with_catalog_id():
    assert shelf_row_needs_cover_enrich({"id": 42, "title": "Dune"})
    assert not shelf_row_needs_cover_enrich(
        {"id": 42, "title": "Dune", "cover_url": "https://covers.example/x.jpg"}
    )


def test_shelf_row_needs_cover_enrich_custom_without_id():
    assert not shelf_row_needs_cover_enrich({"title": "Hyperion", "author": None})
    assert not shelf_row_needs_cover_enrich({"id": -1, "title": "custom"})
