"""Display helpers for shelf rows (My books labels, cards)."""

from __future__ import annotations

from typing import Any

from app.store import Store


def shelf_row_author_missing(row: dict[str, Any]) -> bool:
    author = (row.get("author") or "").strip()
    return not author or author.casefold() == "unknown"


async def resolve_display_author(store: Store, row: dict[str, Any]) -> str | None:
    """Catalog or title-search author when the shelf row has none."""
    if not shelf_row_author_missing(row):
        return (row.get("author") or "").strip()

    book_id = row.get("id")
    if book_id is not None:
        try:
            bid = int(book_id)
            if bid > 0:
                book = await store.get_book_by_id(bid)
                if book and (book.get("author") or "").strip():
                    return str(book["author"]).strip()
        except (TypeError, ValueError):
            pass

    title = (row.get("title") or "").strip()
    if not title:
        return None

    from app.book_match import pick_best_match, pick_exact_title_match

    matches = await store.search_books_by_title_author(title, None, limit=8)
    book = pick_exact_title_match(title, matches) if matches else None
    if book is None and matches:
        book = pick_best_match(title, matches, None)
    if book and (book.get("author") or "").strip():
        return str(book["author"]).strip()
    return None


async def enrich_shelf_row_authors_for_page(
    store: Store,
    phone: str,
    rows: list[dict[str, Any]],
    *,
    section: str,
    page: int,
    page_size: int,
) -> list[dict[str, Any]]:
    """Return a copy of rows with display authors filled for one list page."""
    if not rows:
        return []
    max_page = max(0, (len(rows) - 1) // page_size)
    page = max(0, min(page, max_page))
    start = page * page_size
    end = min(len(rows), start + page_size)

    out = [dict(r) for r in rows]
    for idx in range(start, end):
        row = out[idx]
        if not shelf_row_author_missing(row):
            continue
        author = await resolve_display_author(store, row)
        if not author:
            continue
        row["author"] = author
        if row.get("id") is None:
            title = str(row.get("title") or "").strip()
            if title:
                if section == "want":
                    await store.patch_custom_want_author(phone, title, author)
                elif section == "read":
                    await store.patch_custom_read_author(phone, title, author)
    return out
