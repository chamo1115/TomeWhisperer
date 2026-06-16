"""Parse and batch-log multiple books from one user message."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.book_match import parse_title_author, pick_best_match
from app.intent_utils import looks_like_add_want_request
from app.read_log import (
    READ_SIGNALS,
    _message_mentions_finished_book,
    infer_finished_title,
    rating_from_sentiment,
    truncate_read_clause_preference_tail,
)
from app.list_sync import BatchReadOutcome
from app.store import Store
from app.title_list_parse import clean_title_fragment, split_title_segments

MAX_BATCH_LOG = 8

# Strip leading read/finished preamble before splitting titles.
_PREAMBLE_PATTERNS = (
    r"^(?:please\s+)?(?:log|add|record)\s+(?:these|the following|all)?\s*",
    r"^(?:i(?:'ve| have)?\s+)?(?:also\s+)?read\s+",
    r"^(?:recently|just)\s+read(?:ing)?\s+",
    r"^(?:i\s+)?(?:just\s+)?finished\s+reading\s+",
    r"^(?:i\s+)?finished\s+reading\s+",
    r"^(?:i\s+)?finished\s+",
    r"^(?:books?\s+)?(?:i(?:'ve| have)?\s+)?read\s+",
)


def _clean_title(fragment: str) -> str | None:
    return clean_title_fragment(fragment)


def extract_book_titles_from_message(user_msg: str) -> list[str]:
    """Heuristic split of multi-title read lists (comma / and / semicolon)."""
    from app.compound_actions import split_log_clause

    clause = split_log_clause(user_msg)
    if clause != user_msg.strip():
        titles = extract_book_titles_from_clause(clause)
        if titles:
            return titles
    return extract_book_titles_from_clause(user_msg)


def extract_book_titles_from_clause(clause: str) -> list[str]:
    """Parse titles from a log clause (no rec-question guard)."""
    if not clause.strip():
        return []

    if looks_like_add_want_request(clause):
        return []

    clause = truncate_read_clause_preference_tail(clause.strip())
    segment = clause
    lower = segment.lower()

    list_triggers = ("books i've read", "books i read", "have read:", "read:")
    if not any(signal in lower for signal in READ_SIGNALS) and not any(
        t in lower for t in list_triggers
    ):
        return []

    for pat in _PREAMBLE_PATTERNS:
        segment = re.sub(pat, "", segment, count=1, flags=re.IGNORECASE).strip()

    parts = split_title_segments(segment)
    multi_and_list = (
        not re.search(r",|;", segment)
        and len(parts) >= 2
        and all(_clean_title(p) for p in parts)
    )

    # One finished book + preference prose (already stripped) — don't split on "and".
    if not re.search(r",|;", segment) and not multi_and_list:
        inferred = infer_finished_title(clause)
        if inferred:
            cleaned = _clean_title(inferred)
            if cleaned:
                return [cleaned]

    titles: list[str] = []
    seen: set[str] = set()
    for part in parts:
        raw = _clean_title(part)
        if not raw:
            continue
        title, _author = parse_title_author(raw)
        title = _clean_title(title) or title
        if not title:
            continue
        key = title.lower()
        if key in seen:
            continue
        seen.add(key)
        titles.append(raw if " by " in raw.lower() else title)
        if len(titles) >= MAX_BATCH_LOG:
            break
    return titles


def looks_like_multi_book_log(user_msg: str, entities: dict[str, Any] | None = None) -> bool:
    from app.read_list_utils import looks_like_remove_read_request
    from app.want_list_utils import looks_like_remove_want_request

    if looks_like_remove_read_request(user_msg) or looks_like_remove_want_request(user_msg):
        return False

    if looks_like_add_want_request(user_msg):
        return False

    entities = entities or {}
    if entities.get("multiple_books"):
        titles = resolve_book_titles(user_msg, entities)
        return len(titles) >= 2
    raw = entities.get("book_titles")
    if isinstance(raw, list) and len(raw) >= 2:
        return True
    return len(extract_book_titles_from_message(user_msg)) >= 2


def resolve_book_titles(user_msg: str, entities: dict[str, Any]) -> list[str]:
    raw = entities.get("book_titles")
    if isinstance(raw, list):
        titles = [_clean_title(str(t)) for t in raw]
        titles = [t for t in titles if t]
        if len(titles) >= 2:
            return titles[:MAX_BATCH_LOG]
    return extract_book_titles_from_message(user_msg)


@dataclass
class BatchLogResult:
    logged_catalog: list[str] = field(default_factory=list)
    logged_custom: list[str] = field(default_factory=list)
    already_on_list: list[str] = field(default_factory=list)
    removed_from_want: list[str] = field(default_factory=list)
    unmatched: list[str] = field(default_factory=list)
    ambiguous: list[str] = field(default_factory=list)

    def to_sync_outcome(self) -> BatchReadOutcome:
        return BatchReadOutcome(
            logged=self.logged_catalog + self.logged_custom,
            removed_from_want=self.removed_from_want,
            already_on_read=self.already_on_list,
        )


async def batch_log_reads(
    store: Store,
    phone: str,
    titles: list[str],
    *,
    sentiment: str | None = None,
) -> BatchLogResult:
    rating = rating_from_sentiment(sentiment)
    result = BatchLogResult()
    for fragment in titles[:MAX_BATCH_LOG]:
        title, author = parse_title_author(fragment)
        search_title = title or fragment
        matches = await store.search_books_by_title_author(
            search_title,
            author,
            limit=8,
        )
        if not matches:
            if await store.has_custom_read_title(phone, search_title):
                result.already_on_list.append(search_title)
                continue
            await store.add_custom_read(phone, search_title, author)
            result.logged_custom.append(search_title)
            continue

        book = pick_best_match(search_title, matches, author)
        if book is None:
            if author or len(matches) == 1:
                if await store.has_custom_read_title(phone, search_title):
                    result.already_on_list.append(search_title)
                    continue
                await store.add_custom_read(phone, search_title, author)
                result.logged_custom.append(search_title)
                continue
            result.ambiguous.append(search_title)
            await store.add_custom_read(phone, search_title, author)
            result.logged_custom.append(f"{search_title} (custom — tell me author to link catalog)")
            continue

        if await store.is_on_read_list(phone, book["id"]):
            result.already_on_list.append(book["title"])
            continue
        _added, removed_want = await store.add_to_read_list(phone, book["id"], rating=rating)
        if removed_want:
            result.removed_from_want.append(book["title"])
        result.logged_catalog.append(book["title"])
    return result


def format_batch_log_reply(result: BatchLogResult, *, input_count: int) -> str:
    from app.list_sync import format_batch_read_reply

    return format_batch_read_reply(result.to_sync_outcome(), input_count=input_count)
