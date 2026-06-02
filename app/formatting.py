"""Format bot replies for chat."""

from __future__ import annotations

from typing import Any

from app.llm import RecommendOut
from app.purchase_links import append_purchase_links_block, recommendation_footer_lines
from app.recommend_notes import blurb_from_catalog


def format_recommendations(
    llm_out: RecommendOut,
    books: list[dict[str, Any]],
    *,
    include_links: bool = False,
    link_by_id: dict[int, str] | None = None,
) -> str:
    intro = (llm_out.intro or llm_out.reasoning or "").strip()
    notes_by_id = {n.book_id: n.blurb.strip() for n in llm_out.book_notes}

    lines = [intro, ""] if intro else []
    for i, book in enumerate(books, 1):
        lines.append(f"{i}. *{book['title']}* by {book['author']}")
        blurb = notes_by_id.get(book["id"]) or blurb_from_catalog(book)
        lines.append(f"   {blurb}")
        lines.append("")

    if lines and lines[-1] == "":
        lines.pop()

    lines.append("")
    lines.append(llm_out.follow_up.strip())
    lines.append("")
    lines.extend(recommendation_footer_lines())

    body = "\n".join(lines)
    if include_links and link_by_id:
        body += append_purchase_links_block(books, link_by_id)
    return body


def format_fallback_recommendations(books: list[dict[str, Any]]) -> str:
    """When the rec LLM fails, surface top vector-search matches instead."""
    lines = [
        "I had trouble finishing my full write-up, but these looked like the closest matches in my library:",
        "",
    ]
    for i, book in enumerate(books[:3], 1):
        lines.append(f"{i}. *{book['title']}* by {book['author']}")
        desc = (book.get("description") or "").strip()
        if desc:
            snippet = desc[:220] + ("…" if len(desc) > 220 else "")
            lines.append(f"   {snippet}")
        lines.append("")
    lines.extend(
        [
            "Want me to try again with a narrower ask — e.g. a specific author or era?",
            "",
            "Say *add first* (or second/third) if you'd like me to save one to your want list.",
        ]
    )
    return "\n".join(lines)
