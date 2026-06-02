"""Ensure every recommended pick has a reader-facing blurb."""

from __future__ import annotations

from typing import Any

from app.llm import BookNote, RecommendOut


def blurb_from_catalog(book: dict[str, Any]) -> str:
    """Grounded fallback when the LLM omits book_notes for a pick."""
    title = book.get("title") or "This book"
    desc = (book.get("description") or "").strip()
    if len(desc) >= 40:
        snippet = desc[:300].rstrip()
        if len(desc) > 300:
            snippet += "…"
        return f"{snippet}"
    genres = (book.get("genres") or "").split(",")[0].strip() or "fiction"
    return (
        f"{title} is tagged as {genres} in the catalog. "
        "I don't have a long description on file, but it scored well for your request."
    )


def ensure_recommendation_notes(
    llm_out: RecommendOut,
    candidates: list[dict[str, Any]],
    book_ids: list[int] | None = None,
) -> RecommendOut:
    """One book_note per final book_id, in display order."""
    ids = book_ids if book_ids is not None else llm_out.book_ids
    by_id = {c["id"]: c for c in candidates}
    existing = {n.book_id: n for n in llm_out.book_notes}
    notes: list[BookNote] = []
    for bid in ids:
        if bid in existing and existing[bid].blurb.strip():
            notes.append(existing[bid])
        elif bid in by_id:
            notes.append(BookNote(book_id=bid, blurb=blurb_from_catalog(by_id[bid])))
    llm_out.book_notes = notes
    return llm_out
