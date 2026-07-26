"""Shelf ingest helpers for playtest catalog prep."""

from app.openlibrary_client import doc_to_shelf_seed_row
from app.shelf_ingest import (
    ShelfEntry,
    collect_shelf_entries,
    filter_shelf_entries_by_titles,
    goodreads_row_to_ol_seed,
    pick_goodreads_for_shelf,
    search_title_author_for_entry,
)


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


def test_filter_shelf_entries_by_titles():
    entries = [
        ShelfEntry("Crime and Punishment", "Fyodor Dostoyevsky"),
        ShelfEntry("Animal Farm", "George Orwell"),
        ShelfEntry("Frankenstein", "Mary Shelley"),
    ]
    filtered = filter_shelf_entries_by_titles(
        entries, "crime,franken"
    )
    assert [e.title for e in filtered] == [
        "Crime and Punishment",
        "Frankenstein",
    ]


def test_search_title_author_alias_and_spelling():
    title, author = search_title_author_for_entry(
        ShelfEntry("DaVincii Code", "Dan Brown")
    )
    assert title == "The Da Vinci Code"
    assert author == "Dan Brown"

    title, author = search_title_author_for_entry(
        ShelfEntry("Crime and Punishment", "Fyodor Dostoyevsky")
    )
    assert title == "Crime and Punishment"
    assert author == "Fyodor Dostoevsky"


def test_goodreads_row_to_ol_seed_fields():
    row = goodreads_row_to_ol_seed(
        {
            "goodreads_id": 7613,
            "title": "Animal Farm",
            "author": "George Orwell",
            "isbn13": "9780451526342",
            "genres": "fiction,classics",
            "avg_rating": "4.0",
            "page_count": "128",
            "description": "A farm.",
        }
    )
    assert row["ol_work_key"] == "/works/GR7613W"
    assert row["source"] == "goodreads_local"
    assert row["subjects"] == "fiction,classics"
    assert row["avg_rating"] == 4.0


def test_pick_goodreads_subtitle_and_duplicate_editions():
    matches = [
        {
            "id": 1,
            "title": "Why We Sleep: Unlocking the Power of Sleep and Dreams",
            "author": "Matthew Walker",
            "avg_rating": 4.4,
            "description": "Sleep science.",
        },
        {
            "id": 2,
            "title": "Why We Sleep Alone",
            "author": "Someone Else",
            "avg_rating": 3.0,
            "description": "",
        },
    ]
    best = pick_goodreads_for_shelf("Why We Sleep", matches, "Matthew Walker")
    assert best is not None
    assert best["id"] == 1

    farms = [
        {
            "id": 10,
            "title": "Animal Farm",
            "author": "George Orwell",
            "avg_rating": 4.0,
            "description": "Satire.",
        },
        {
            "id": 11,
            "title": "Animal Farm",
            "author": "George Orwell, Ralph Steadman",
            "avg_rating": 4.1,
            "description": "",
        },
        {
            "id": 12,
            "title": "Animal Farm / 1984",
            "author": "George Orwell",
            "avg_rating": 4.5,
            "description": "Combo.",
        },
    ]
    farm = pick_goodreads_for_shelf("Animal Farm", farms, "George Orwell")
    assert farm is not None
    assert farm["id"] == 10
