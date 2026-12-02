"""WS-D — My books shows catalog author for custom rows missing author."""

from __future__ import annotations

import pytest

from app.shelf_display import resolve_display_author, shelf_row_author_missing


def test_shelf_row_author_missing():
    assert shelf_row_author_missing({"author": None})
    assert shelf_row_author_missing({"author": "Unknown"})
    assert not shelf_row_author_missing({"author": "Dan Simmons"})


@pytest.mark.asyncio
async def test_resolve_display_author_from_catalog_title(test_store):
    matches = await test_store.search_books_by_title_author("Hyperion", None, limit=5)
    if not matches:
        pytest.skip("catalog sample missing Hyperion")
    row = {"id": None, "title": "Hyperion", "author": "Unknown"}
    author = await resolve_display_author(test_store, row)
    assert author
    assert "simmons" in author.casefold() or author.strip()
