"""Format bot replies for chat."""

from __future__ import annotations

from typing import Any

from app.llm import RecommendOut
from app.purchase_links import append_purchase_links_block, recommendation_footer_lines
from app.recommend_notes import align_intro_with_pick_count, blurb_from_catalog, sanitize_blurb
from app.streaming import ReplyStream


def format_recommendations(
    llm_out: RecommendOut,
    books: list[dict[str, Any]],
    *,
    include_links: bool = False,
    link_by_id: dict[int, str] | None = None,
    read_titles: list[str] | None = None,
) -> str:
    intro = align_intro_with_pick_count(
        (llm_out.intro or llm_out.reasoning or "").strip(),
        len(books),
    )
    notes_by_id = {n.book_id: n.blurb.strip() for n in llm_out.book_notes}

    lines = [intro, ""] if intro else []
    for i, book in enumerate(books, 1):
        lines.append(f"{i}. *{book['title']}* by {book['author']}")
        blurb = notes_by_id.get(book["id"]) or blurb_from_catalog(
            book, read_titles=read_titles
        )
        lines.append(f"   {sanitize_blurb(blurb, book)}")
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


def stream_recommendations(
    stream: ReplyStream,
    llm_out: RecommendOut,
    books: list[dict[str, Any]],
    *,
    include_links: bool = False,
    link_by_id: dict[int, str] | None = None,
    read_titles: list[str] | None = None,
) -> str:
    """Incrementally stream a formatted recommendation reply."""
    if hasattr(stream, "reset_reply"):
        stream.reset_reply()
    stream.start_reply()

    intro = align_intro_with_pick_count(
        (llm_out.intro or llm_out.reasoning or "").strip(),
        len(books),
    )
    notes_by_id = {n.book_id: n.blurb.strip() for n in llm_out.book_notes}

    if intro:
        stream.write(intro + "\n\n")

    for i, book in enumerate(books, 1):
        stream.write(f"{i}. *{book['title']}* by {book['author']}\n")
        blurb = notes_by_id.get(book["id"]) or blurb_from_catalog(
            book, read_titles=read_titles
        )
        stream.write(f"   {sanitize_blurb(blurb, book)}\n\n")

    stream.write("\n" + llm_out.follow_up.strip() + "\n\n")
    for line in recommendation_footer_lines():
        stream.write(line + "\n")

    body = format_recommendations(
        llm_out,
        books,
        include_links=include_links,
        link_by_id=link_by_id,
        read_titles=read_titles,
    )
    if include_links and link_by_id:
        extra = append_purchase_links_block(books, link_by_id)
        if extra:
            stream.write(extra)
            body += extra

    stream.end_reply()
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
            snippet = desc[:400] + ("…" if len(desc) > 400 else "")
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
