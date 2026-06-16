"""Unit tests for Open Library ingest helpers (no network)."""

from __future__ import annotations

from app.openlibrary_client import (
    doc_to_seed_row,
    extract_ol_description,
    is_english_doc,
    is_valid_work_key,
    looks_like_fiction,
    normalize_work_key,
)


def test_normalize_work_key():
    assert normalize_work_key("/works/OL123W") == "/works/OL123W"
    assert normalize_work_key("OL123W") == "/works/OL123W"
    # Edition id mis-tagged under /works/ → /books/
    assert normalize_work_key("/works/OL8315317M") == "/books/OL8315317M"


def test_is_valid_work_key():
    assert is_valid_work_key("/works/OL123W")
    assert not is_valid_work_key("/works/OL8315317M")
    assert not is_valid_work_key("/books/OL8315317M")


def test_doc_to_seed_row_rejects_misplaced_edition_key():
    doc = {
        "key": "/works/OL8315317M",
        "title": "Some Book",
        "author_name": ["Author"],
        "language": ["eng"],
        "subject": ["Fiction"],
        "edition_count": 1,
    }
    row = doc_to_seed_row(doc)
    assert row is not None
    assert row["ol_work_key"] == "/books/OL8315317M"


def test_extract_ol_description():
    assert extract_ol_description("plain") == "plain"
    assert extract_ol_description({"type": "/type/text", "value": "Hello"}) == "Hello"


def test_doc_to_seed_row_fiction_english():
    doc = {
        "key": "/works/OL82563W",
        "title": "The Martian",
        "author_name": ["Andy Weir"],
        "language": ["eng"],
        "subject": ["Science fiction", "Mars"],
        "first_publish_year": 2011,
        "isbn": ["9780553418026"],
        "ratings_average": 4.4,
        "edition_count": 42,
    }
    row = doc_to_seed_row(doc)
    assert row is not None
    assert row["ol_work_key"] == "/works/OL82563W"
    assert row["title"] == "The Martian"
    assert "Weir" in row["author"]


def test_doc_to_seed_row_skips_non_fiction():
    doc = {
        "key": "/works/OL1W",
        "title": "Accounting 101",
        "author_name": ["Someone"],
        "language": ["eng"],
        "subject": ["Textbooks"],
        "edition_count": 0,
    }
    assert doc_to_seed_row(doc) is None


def test_is_english_doc():
    assert is_english_doc({"language": ["eng"]})
    assert is_english_doc({"language": []})


def test_looks_like_fiction():
    assert looks_like_fiction({"subject": ["Fiction novels"]})
    assert looks_like_fiction({"edition_count": 3, "subject": []})
