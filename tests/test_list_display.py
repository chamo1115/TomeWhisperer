"""Tests for paginated list display."""

from app.list_display import (
    LIST_PAGE_SIZE,
    format_paginated_list,
    resolve_list_page,
)


def test_format_paginated_list_shows_all_under_page_size():
    books = [{"title": f"Book {i}", "author": "Author"} for i in range(13)]
    text, page = format_paginated_list(
        books,
        heading="*Books You've Read*",
        page=1,
        list_kind="read",
    )
    assert page == 1
    assert "1. *Book 0*" in text
    assert "Book 12" in text
    assert "13 books total" in text
    assert "whisper #N from my read list" in text


def test_format_paginated_list_paginates_over_100():
    books = [{"title": f"Book {i}", "author": "Author"} for i in range(150)]
    text, page = format_paginated_list(
        books,
        heading="*Books You've Read*",
        page=1,
        list_kind="read",
    )
    assert "Book 0" in text
    assert "Book 99" in text
    assert "Book 100" not in text
    assert "Showing 1–100 of 150 books" in text
    assert "next read books" in text


def test_format_paginated_list_page_two():
    books = [{"title": f"Book {i}", "author": "Author"} for i in range(150)]
    text, page = format_paginated_list(
        books,
        heading="*Books You've Read*",
        page=2,
        list_kind="read",
    )
    assert page == 2
    assert "Book 100" in text
    assert "Showing 101–150 of 150 books" in text
    assert "page 1" in text


def test_resolve_list_page_next():
    profile = {"list_page_read": 1}
    assert resolve_list_page("next read books", profile, "read") == 2


def test_resolve_list_page_explicit():
    assert resolve_list_page("read list page 3", {}, "read") == 3


def test_resolve_list_page_fresh_request():
    profile = {"list_page_read": 4}
    assert resolve_list_page("list my read books", profile, "read") == 1
