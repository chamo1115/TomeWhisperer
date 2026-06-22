"""Tests for author string normalization."""

from __future__ import annotations

from app.author_normalize import normalize_author_field, normalize_catalog_row_authors


def test_dedupe_repeated_author():
    assert normalize_author_field("Charles Osborne, Charles Osborne, Charles Osborne") == "Charles Osborne"


def test_dedupe_case_insensitive():
    assert normalize_author_field("Jane Austen, jane austen") == "Jane Austen"


def test_list_input():
    assert normalize_author_field(["A", "B", "A"]) == "A, B"


def test_catalog_row_normalize():
    row = {"title": "X", "author": "One, One, Two"}
    out = normalize_catalog_row_authors(row)
    assert out["author"] == "One, Two"
