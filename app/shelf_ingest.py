"""Shelf catalog ingest helpers (playtest / personal list enrichment)."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ShelfEntry:
    title: str
    author: str | None
    book_id: int | None = None
    sources: set[str] = field(default_factory=set)


def author_or_none(raw: str | None) -> str | None:
    text = (raw or "").strip()
    if not text or text.lower() == "unknown":
        return None
    return text


def catalog_is_enriched(book: dict) -> bool:
    blob = str(book.get("search_text_blob") or "").strip()
    pitch = str(book.get("llm_pitch_snippet") or "").strip()
    return bool(blob or pitch)


def _normalize_author_for_key(author: str | None) -> str:
    return (author or "").strip().lower()


def entry_key(title: str, author: str | None) -> tuple[str, str]:
    from app.list_match_utils import normalize_title_key

    return normalize_title_key(title), _normalize_author_for_key(author)


def collect_shelf_entries(read_rows: list[dict], want_rows: list[dict]) -> list[ShelfEntry]:
    merged: dict[tuple[str, str], ShelfEntry] = {}

    def add(row: dict, source: str) -> None:
        title = str(row.get("title") or "").strip()
        if not title:
            return
        author = author_or_none(row.get("author"))
        key = entry_key(title, author)
        book_id = row.get("id")
        bid = int(book_id) if book_id is not None else None
        if key not in merged:
            merged[key] = ShelfEntry(title=title, author=author, book_id=bid, sources={source})
            return
        entry = merged[key]
        entry.sources.add(source)
        if bid is not None:
            entry.book_id = bid

    for row in read_rows:
        add(row, "read_catalog" if row.get("id") is not None else "read_custom")
    for row in want_rows:
        add(row, "want_catalog" if row.get("id") is not None else "want_custom")

    return sorted(merged.values(), key=lambda e: e.title.lower())
