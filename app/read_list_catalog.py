"""Link custom read-list rows to catalog books for taste / retrieval."""

from __future__ import annotations

from typing import Any

from app.shelf_ingest import resolve_import_catalog_match
from app.store import Store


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
        best = await resolve_import_catalog_match(store, title, entry.get("author"))
        if not best or not best.get("id"):
            continue
        bid = int(best["id"])
        if bid in by_id:
            continue
        full = await store.get_book_by_id(bid) or best
        by_id[bid] = full
        ordered_ids.append(bid)

    return [by_id[bid] for bid in ordered_ids]
