"""Link custom read-list rows to catalog books for taste / retrieval."""

from __future__ import annotations

from typing import Any

from app.book_match import pick_best_match
from app.store import Store

# Well-known works often logged without author before catalog match runs.
_TITLE_AUTHOR_HINTS: dict[str, str] = {
    "fahrenheit 451": "Ray Bradbury",
    "animal farm": "George Orwell",
    "1984": "George Orwell",
    "the midnight library": "Matt Haig",
    "demon copperhead": "Barbara Kingsolver",
    "ishmael": "Daniel Quinn",
    "inferno": "Dan Brown",
    "crime and punishment": "Fyodor Dostoevsky",
    "dune": "Frank Herbert",
}


def _hint_author(title: str, author: str | None) -> str | None:
    if author and author.strip() and author.strip().lower() != "unknown":
        return author.strip()
    key = (title or "").strip().lower()
    return _TITLE_AUTHOR_HINTS.get(key)


async def resolve_catalog_books_for_read_list(
    store: Store,
    read_list: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Catalog rows for taste blending: ids on list + title search for Unknown/custom rows.
    """
    by_id: dict[int, dict[str, Any]] = {}
    ordered_ids: list[int] = []

    catalog_ids = [int(b["id"]) for b in read_list if b.get("id")]
    if catalog_ids:
        for book in await store.get_books_by_ids(catalog_ids):
            bid = int(book["id"])
            by_id[bid] = book
            ordered_ids.append(bid)

    for entry in read_list:
        if entry.get("id"):
            continue
        title = (entry.get("title") or "").strip()
        if not title:
            continue
        author = _hint_author(title, entry.get("author"))
        matches = await store.search_books_by_title_author(
            title,
            author,
            limit=8,
        )
        best = pick_best_match(title, matches, author)
        if not best or not best.get("id"):
            continue
        bid = int(best["id"])
        if bid in by_id:
            continue
        full = await store.get_book_by_id(bid) or best
        by_id[bid] = full
        ordered_ids.append(bid)

    return [by_id[bid] for bid in ordered_ids]
