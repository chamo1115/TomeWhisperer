"""Detect and trim invalid streamed recommendation output."""

from __future__ import annotations

from typing import Any

from app.book_match import pick_best_match
from app.list_match_utils import title_matches_query
from app.rec_constraints import is_already_read, titles_refer_to_same_work
from app.recommend_stream_parse import _PICK_LINE, parse_streamed_pick_ids

_LEAK_MARKERS = (
    "\nLast recommendations (user may say",
    "\n---\nTheir latest message:",
    "\n---\nCurrent user message:",
    "\nConstraints:\nrec_want:",
    "\nCandidate books (pick",
    "\nid=",
)


def sanitize_recommend_stream_leakage(text: str) -> str:
    """Drop prompt/context echo that sometimes appears at the end of streamed replies."""
    if not text:
        return text
    cut = len(text)
    for marker in _LEAK_MARKERS:
        idx = text.find(marker)
        if idx >= 0:
            cut = min(cut, idx)
    return text[:cut].rstrip()


def stream_has_prompt_leakage(text: str) -> bool:
    return sanitize_recommend_stream_leakage(text) != text.rstrip()


def _title_in_read_list(
    title: str,
    author: str | None,
    read_list: list[dict[str, Any]],
) -> bool:
    for entry in read_list:
        read_title = entry.get("title") or ""
        if read_title and title and titles_refer_to_same_work(
            read_title,
            title,
            author_a=entry.get("author"),
            author_b=author,
        ):
            return True
    return False


def streamed_output_recommends_reads(
    text: str,
    read_list: list[dict[str, Any]],
    candidates: list[dict[str, Any]],
) -> bool:
    """True when numbered pick lines name a book already on the user's read list."""
    if not text.strip() or not read_list:
        return False
    for title_raw, author_raw in _PICK_LINE.findall(text):
        title = title_raw.strip()
        author = author_raw.strip() or None
        if _title_in_read_list(title, author, read_list):
            return True
        pool = [
            c
            for c in candidates
            if title_matches_query(c.get("title") or "", title)
            or title_matches_query(title, c.get("title") or "")
        ]
        if not pool:
            continue
        book = pick_best_match(title, pool, author)
        if book and is_already_read(book, read_list):
            return True
    return False


def stream_recommend_needs_rerender(
    text: str,
    book_ids: list[int],
    read_list: list[dict[str, Any]],
    candidates: list[dict[str, Any]],
    *,
    min_count: int,
) -> bool:
    """Whether streamed prose must be replaced with validated catalog formatting."""
    cleaned = sanitize_recommend_stream_leakage(text)
    if stream_has_prompt_leakage(text):
        return True
    if streamed_output_recommends_reads(cleaned, read_list, candidates):
        return True
    if len(book_ids) < min_count:
        return True
    parsed = parse_streamed_pick_ids(cleaned, candidates, read_list=read_list)
    if parsed and parsed != book_ids[: len(parsed)]:
        return True
    return False
