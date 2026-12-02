"""M1.74 Phase 4 — My books chooser, chips, compact list."""

from __future__ import annotations

import pytest

from app.book_card import parse_book_card_callback
from app.my_books import (
    PAGE_SIZE,
    active_sort_from_list_message_text,
    build_list_message_html,
    build_my_books_list_keyboard,
    filter_rows_by_query,
    load_sorted_rows,
    my_books_chooser_keyboard,
    my_books_chooser_message,
    page_slice,
    parse_my_books_dest_callback,
    parse_my_books_page_callback,
    parse_my_books_sort_callback,
)


def test_chooser_asks_want_vs_read():
    assert "which list" in my_books_chooser_message().lower()
    assert "Already Read" in my_books_chooser_message()
    kb = my_books_chooser_keyboard()
    data = [btn["callback_data"] for row in kb["inline_keyboard"] for btn in row]
    assert data == ["mb:dest:want", "mb:dest:read"]
    assert parse_my_books_dest_callback("mb:dest:want") == "want"
    labels = [btn["text"] for row in kb["inline_keyboard"] for btn in row]
    assert labels == ["▾ Want (TBR)", "▾ Already Read"]
    assert all(btn.get("style") == "success" for row in kb["inline_keyboard"] for btn in row)


def test_sort_and_page_callbacks():
    assert parse_my_books_sort_callback("mb:s:w:n") == ("want", "newest")
    assert parse_my_books_sort_callback("mb:s:r:r") == ("read", "rec")
    assert parse_my_books_sort_callback("mb:s:w:q") == ("want", "search")
    assert parse_my_books_page_callback("mb:p:w:n:1") == ("want", "newest", 1)


def test_compact_list_keyboard_layout_and_styles():
    rows = [
        {"id": i, "title": f"Book {i}", "author": "A", "added_at": "2026"}
        for i in range(1, PAGE_SIZE + 3)
    ]
    kb = build_my_books_list_keyboard("want", rows, sort="newest", page=0)
    grid = kb["inline_keyboard"]
    assert [b["text"] for b in grid[0]] == ["▾ Newest", "▾ Most Recs", "▾ Search"]
    assert all(b.get("style") == "success" for b in grid[0])
    book_row = grid[1]
    assert "style" not in book_row[0]
    assert not book_row[0]["text"].startswith("▾ ")
    assert parse_book_card_callback(book_row[0]["callback_data"])[0] == "open"
    nav = grid[-1]
    assert any(b["text"] == "More »" for b in nav)
    assert all(b.get("style") == "success" for b in nav)


def test_list_message_banner_layout():
    want = build_list_message_html("want", total=PAGE_SIZE + 2, page=1, sort="newest")
    assert "<b>Want (TBR) List</b>" in want
    assert "Total:" in want and "Tap a title to open" in want
    assert "Showing" in want
    assert "Sorted:" in want and "Newest" in want
    assert "<pre>" not in want
    assert "─" not in want and "━" not in want
    assert "\u2800" not in want  # no width-pad hacks (they wrap on mobile)
    read = build_list_message_html("read", total=3, page=0, sort="rec")
    assert "Read List" in read
    assert "Most Recs" in read
    assert len(page_slice([{"id": i} for i in range(PAGE_SIZE + 2)], 0)) == PAGE_SIZE
    assert active_sort_from_list_message_text(want) == "newest"
    assert active_sort_from_list_message_text(read) == "rec"


def test_filter_rows_by_query():
    rows = [
        {"title": "Atomic Habits", "author": "James Clear"},
        {"title": "Anathem", "author": "Neal Stephenson"},
    ]
    assert len(filter_rows_by_query(rows, "atomic")) == 1


@pytest.mark.asyncio
async def test_load_sorted_rows_newest_and_rec(test_store):
    phone = "tg:mybooks_sort"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(phone, "Older Want", "A")
    await test_store.add_custom_want(phone, "Newer Want", "B")
    newest = await load_sorted_rows(test_store, phone, "want", "newest")
    assert newest[0]["title"] == "Newer Want"

    await test_store.insert_friend_recommendation(
        sender_phone="tg:friend",
        receiver_phone=phone,
        book_id=None,
        custom_title="Older Want",
        custom_author="A",
        message="try this",
    )
    rec = await load_sorted_rows(test_store, phone, "want", "rec")
    assert rec[0]["title"] == "Older Want"
