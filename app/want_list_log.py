"""Batch add titles to the want list."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.book_match import parse_title_author, pick_best_match
from app.intent_utils import looks_like_add_want_request
from app.store import Store
from app.title_list_parse import parse_title_list_from_add_message

MAX_BATCH_WANT = 8


def extract_want_titles_from_message(user_msg: str) -> list[str]:
    """Parse titles from add-to-want messages (any conversational wrapper)."""
    if not looks_like_add_want_request(user_msg):
        return []
    return parse_title_list_from_add_message(user_msg)


def looks_like_batch_add_want(user_msg: str, entities: dict | None = None) -> bool:
    entities = entities or {}
    if not looks_like_add_want_request(user_msg):
        return False
    raw = entities.get("book_titles")
    if isinstance(raw, list) and len(raw) >= 2:
        return True
    return len(extract_want_titles_from_message(user_msg)) >= 2


@dataclass
class BatchWantResult:
    added: list[str] = field(default_factory=list)
    already_on_list: list[str] = field(default_factory=list)
    already_read: list[str] = field(default_factory=list)
    not_found: list[str] = field(default_factory=list)


async def batch_add_wants(
    store: Store,
    phone: str,
    titles: list[str],
) -> BatchWantResult:
    result = BatchWantResult()
    for fragment in titles[:MAX_BATCH_WANT]:
        title, author = parse_title_author(fragment)
        search_title = title or fragment
        matches = await store.search_books_by_title_author(
            search_title,
            author,
            limit=8,
        )
        if not matches:
            result.not_found.append(search_title)
            continue
        book = pick_best_match(search_title, matches, author) or matches[0]
        status = await store.add_to_want_list(phone, book["id"])
        if status == "on_read_list":
            result.already_read.append(book["title"])
            continue
        if status == "already_want":
            result.already_on_list.append(book["title"])
            continue
        result.added.append(book["title"])
    return result


def format_batch_want_reply(result: BatchWantResult, *, input_count: int) -> str:
    if not result.added and not result.already_on_list:
        if result.not_found:
            return (
                f"I couldn't find {', '.join(result.not_found)} in my catalog — "
                "try shorter titles or *Title by Author*."
            )
        return "Which books should I save? Say e.g. *add first* after a recommendation."

    lines: list[str] = []
    if result.added:
        if len(result.added) == input_count and not result.already_on_list:
            lines.append(f"All {len(result.added)} books were added to your want list.")
        else:
            lines.append(f"Added {len(result.added)} book(s) to your want list:")
            for t in result.added:
                lines.append(f"- *{t}*")
    if result.already_read:
        skipped = ", ".join(f"*{t}*" for t in result.already_read)
        lines.append(f"Already on your read list (not added to want): {skipped}.")
    if result.already_on_list:
        skipped = ", ".join(f"*{t}*" for t in result.already_on_list)
        lines.append(f"Already on your want list (skipped): {skipped}.")
    if result.not_found:
        lines.append(f"Not in catalog: {', '.join(result.not_found)}.")
    lines.append("Say *list my want list* to see everything saved.")
    return "\n".join(lines)
