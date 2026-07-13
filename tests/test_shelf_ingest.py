"""Shelf ingest helpers for playtest catalog prep."""

from app.openlibrary_client import doc_to_shelf_seed_row
from app.shelf_ingest import collect_shelf_entries


def test_doc_to_shelf_seed_row_allows_nonfiction():
    doc = {
        "key": "/works/OL123456W",
        "title": "The Code of Capital",
        "author_name": ["Katharina Pistor"],
        "subject": ["Law", "Economics"],
        "first_publish_year": 2019,
    }
    row = doc_to_shelf_seed_row(doc)
    assert row is not None
    assert row["title"] == "The Code of Capital"
    assert "Law" in row["subjects"]


def test_collect_shelf_entries_dedupes():
    read_rows = [
        {"id": 1, "title": "Dune", "author": "Frank Herbert"},
        {"id": None, "title": "Hyperion", "author": "Dan Simmons"},
    ]
    want_rows = [
        {"id": None, "title": "Hyperion", "author": "Dan Simmons"},
        {"id": 2, "title": "Project Hail Mary", "author": "Andy Weir"},
    ]
    entries = collect_shelf_entries(read_rows, want_rows)
    titles = {e.title for e in entries}
    assert titles == {"Dune", "Hyperion", "Project Hail Mary"}
    hyperion = next(e for e in entries if e.title == "Hyperion")
    assert "read_custom" in hyperion.sources
    assert "want_custom" in hyperion.sources
