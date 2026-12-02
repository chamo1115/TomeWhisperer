"""Format bot replies for chat."""

from __future__ import annotations

import re
from typing import Any

from app.llm import BacklogRecommendOut, RecommendOut
from app.purchase_links import append_purchase_links_block, recommendation_footer_lines
from app.recommend_notes import (
    align_intro_with_pick_count,
    blurb_from_catalog,
    collapse_sectioned_blurb,
    default_recommendation_intro,
    normalize_title_markup,
    sanitize_blurb,
    sanitize_recommendation_intro,
)
from app.streaming import ReplyStream


def _indented_blurb(blurb: str, book: dict[str, Any], *, indent: str = "   ") -> str:
    """Indent a synthesized (or legacy multi-line) blurb under the title line."""
    text = sanitize_blurb(blurb.strip(), book)
    text = collapse_sectioned_blurb(text)
    text = normalize_title_markup(text, book)
    return "\n".join(f"{indent}{line}" if line else "" for line in text.split("\n"))


def format_recommendations(
    llm_out: RecommendOut,
    books: list[dict[str, Any]],
    *,
    include_links: bool = False,
    link_by_id: dict[int, str] | None = None,
    read_titles: list[str] | None = None,
    footer_lines: list[str] | None = None,
) -> str:
    fallback_intro = default_recommendation_intro(len(books), read_titles=read_titles)
    intro = align_intro_with_pick_count(
        sanitize_recommendation_intro(
            (llm_out.intro or llm_out.reasoning or "").strip(),
            fallback=fallback_intro,
        ),
        len(books),
    )
    if not intro and books:
        intro = fallback_intro
    notes_by_id = {n.book_id: n.blurb.strip() for n in llm_out.book_notes}

    lines = [intro, ""] if intro else []
    for i, book in enumerate(books, 1):
        lines.append(f"{i}. *{book['title']}* by {book['author']}")
        blurb = notes_by_id.get(book["id"]) or blurb_from_catalog(
            book, read_titles=read_titles
        )
        lines.append(_indented_blurb(blurb, book))
        lines.append("")

    if lines and lines[-1] == "":
        lines.pop()

    lines.append("")
    lines.append(llm_out.follow_up.strip())
    lines.append("")
    lines.extend(footer_lines if footer_lines is not None else recommendation_footer_lines())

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
    footer_lines: list[str] | None = None,
) -> str:
    """Incrementally stream a formatted recommendation reply."""
    if hasattr(stream, "reset_reply"):
        stream.reset_reply()
    stream.start_reply()

    body = format_recommendations(
        llm_out,
        books,
        include_links=include_links,
        link_by_id=link_by_id,
        read_titles=read_titles,
        footer_lines=footer_lines,
    )
    stream.write(body)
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


def _sanitize_backlog_follow_up(follow_up: str, *, pick_count: int = 2) -> str:
    """Backlog picks are already on the want list — strip add-to-want phrasing."""
    from app.backlog_postprocess import default_backlog_follow_up

    text = (follow_up or "").strip()
    default = default_backlog_follow_up(pick_count)
    if not text:
        return default
    lower = text.lower()
    if "want list" in lower or "want to read" in lower or re.search(
        r"\badd\b.*\blist\b", lower
    ):
        return default
    if pick_count >= 3 and "compare two" in lower and "which number" not in lower:
        return default_backlog_follow_up(3)
    return text


def default_backlog_recommendation_intro(pick_count: int, *, backlog_size: int) -> str:
    if backlog_size <= 0:
        return "Here are picks from your want list:"
    if pick_count == 1:
        return (
            f"You have {backlog_size} unread saved — here's what fits best "
            f"based on your notes and recent reads:"
        )
    return (
        f"You have {backlog_size} unread saved — here are {pick_count} that fit "
        f"based on your notes and recent reads:"
    )


def format_backlog_recommendations(
    llm_out: BacklogRecommendOut,
    candidates: list[dict[str, Any]],
    *,
    backlog_size: int | None = None,
    footer_lines: list[str] | None = None,
) -> str:
    by_key = {c["key"]: c for c in candidates}
    size = backlog_size if backlog_size is not None else len(candidates)
    fallback_intro = default_backlog_recommendation_intro(
        len(llm_out.pick_keys), backlog_size=size
    )
    intro = sanitize_recommendation_intro(
        (llm_out.intro or "").strip(), fallback=fallback_intro
    ) or fallback_intro
    notes_by_key = {n.candidate_key: n.blurb.strip() for n in llm_out.pick_notes}

    lines = [intro, ""] if intro else []
    for i, key in enumerate(llm_out.pick_keys, 1):
        candidate = by_key.get(key)
        if not candidate:
            continue
        lines.append(f"{i}. *{candidate['title']}* by {candidate.get('author') or 'Unknown'}")
        blurb = notes_by_key.get(key, "")
        if blurb:
            fake_book = {"title": candidate["title"], "author": candidate.get("author") or "Unknown"}
            lines.append(_indented_blurb(blurb, fake_book))
        lines.append("")

    if lines and lines[-1] == "":
        lines.pop()

    lines.append("")
    lines.append(
        _sanitize_backlog_follow_up(
            llm_out.follow_up.strip(),
            pick_count=len(llm_out.pick_keys),
        )
    )
    lines.append("")
    lines.extend(
        footer_lines
        if footer_lines is not None
        else recommendation_footer_lines(from_want_list=True)
    )
    return "\n".join(lines)


def stream_backlog_recommendations(
    stream: ReplyStream,
    llm_out: BacklogRecommendOut,
    candidates: list[dict[str, Any]],
    *,
    backlog_size: int | None = None,
    footer_lines: list[str] | None = None,
) -> str:
    body = format_backlog_recommendations(
        llm_out,
        candidates,
        backlog_size=backlog_size,
        footer_lines=footer_lines,
    )
    if hasattr(stream, "reset_reply"):
        stream.reset_reply()
    stream.start_reply()
    stream.write(body)
    stream.end_reply()
    return body
