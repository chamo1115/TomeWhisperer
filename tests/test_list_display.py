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


def test_format_paginated_list_try_next_footer():
    books = [{"title": "Klara and the Sun", "author": "Kazuo Ishiguro"}]
    for list_kind, heading in (
        ("want", "*Your Want List*"),
        ("read", "*Books You've Read*"),
    ):
        text, _ = format_paginated_list(
            books,
            heading=heading,
            page=1,
            list_kind=list_kind,
            show_try_next_footer=True,
        )
        assert "**Actions**" in text
        assert "**Browse Memory**" in text
        assert "*whisper [title] to a friend*" in text
        assert "*help me find #N*" in text
        assert "*recommend from my backlog*" in text
        assert "*tell me more about #N*" in text
        assert "*What did [name] recommend?*" in text
        assert "*why did I save #N?*" in text
        assert "*Compare [title A] to [title B]*" in text


def test_format_paginated_list_try_next_footer_same_for_want_and_read():
    books = [{"title": "The Martian", "author": "Andy Weir"}]
    want_text, _ = format_paginated_list(
        books,
        heading="*Your Want List*",
        page=1,
        list_kind="want",
        show_try_next_footer=True,
    )
    read_text, _ = format_paginated_list(
        books,
        heading="*Books You've Read*",
        page=1,
        list_kind="read",
        show_try_next_footer=True,
    )
    assert want_text.split("**Actions**", 1)[1] == read_text.split("**Actions**", 1)[1]


def test_format_paginated_list_empty_shows_footer():
    text, page = format_paginated_list(
        [],
        heading="*Your Want List*",
        page=1,
        list_kind="want",
        show_try_next_footer=True,
    )
    assert page == 1
    assert "(empty" in text
    assert "**Actions**" in text


def test_format_paginated_list_page_two_no_footer():
    books = [{"title": f"Book {i}", "author": "Author"} for i in range(150)]
    text, page = format_paginated_list(
        books,
        heading="*Books You've Read*",
        page=2,
        list_kind="read",
        show_try_next_footer=True,
    )
    assert page == 2
    assert "**Actions**" not in text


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
