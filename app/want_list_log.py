"""Batch add titles to the want list."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field

from app.book_match import parse_title_author, pick_best_match, pick_exact_title_match
from app.intent_utils import looks_like_add_want_request
from app.reading_events import ReadSource, append_want_event
from app.store import Store
from app.title_list_parse import (
    split_title_segments,
    strip_add_preamble,
    strip_list_tail,
)

MAX_BATCH_WANT = 8

_ORDINAL_WORDS = {
    "first": 1,
    "1st": 1,
    "second": 2,
    "2nd": 2,
    "third": 3,
    "3rd": 3,
    "fourth": 4,
    "4th": 4,
}


def _fragment_to_ordinal(fragment: str) -> int | None:
    s = fragment.strip().lower().strip("'\"")
    s = re.sub(r"^the\s+", "", s)
    s = re.sub(r"^#", "", s)
    m = re.match(
        r"^(first|second|third|fourth|1st|2nd|3rd|4th|\d+)\s*(?:one|pick|book)?\s*$",
        s,
    )
    if not m:
        return None
    token = m.group(1)
    if token.isdigit():
        n = int(token)
        return n if 1 <= n <= 10 else None
    return _ORDINAL_WORDS.get(token)


def parse_add_want_ordinals(user_msg: str) -> list[int]:
    """
    Parse recommendation ordinals from add-to-want messages.
    e.g. 'add third and second' → [3, 2]; 'add first' → [1].
    Returns [] when the message names real titles instead.
    """
    if not looks_like_add_want_request(user_msg):
        return []
    segment = strip_add_preamble(user_msg)
    segment = strip_list_tail(segment)
    if not segment:
        return []

    parts = split_title_segments(segment)
    if not parts:
        return []

    ordinals: list[int] = []
    for part in parts:
        value = _fragment_to_ordinal(part)
        if value is None:
            return []
        ordinals.append(value)
    return ordinals


def extract_want_titles_from_message(user_msg: str) -> list[str]:
    """Parse titles from add-to-want messages (any conversational wrapper)."""
    if not looks_like_add_want_request(user_msg):
        return []
    if parse_add_want_ordinals(user_msg):
        return []
    from app.title_list_parse import parse_title_list_from_add_message

    return parse_title_list_from_add_message(user_msg)


def looks_like_batch_add_want(user_msg: str, entities: dict | None = None) -> bool:
    entities = entities or {}
    if not looks_like_add_want_request(user_msg):
        return False
    ordinals = parse_add_want_ordinals(user_msg)
    if len(ordinals) >= 2:
        return True
    raw = entities.get("book_titles")
    if isinstance(raw, list) and len(raw) >= 2:
        return True
    return len(extract_want_titles_from_message(user_msg)) >= 2


@dataclass
class BatchWantEntry:
    fragment: str
    want_note: str | None = None


@dataclass
class BatchWantResult:
    added: list[str] = field(default_factory=list)
    logged_custom: list[str] = field(default_factory=list)
    already_on_list: list[str] = field(default_factory=list)
    already_read: list[str] = field(default_factory=list)
    not_found: list[str] = field(default_factory=list)
    notes_saved: int = 0


async def batch_add_wants(
    store: Store,
    phone: str,
    titles: list[str] | None = None,
    *,
    entries: list[BatchWantEntry] | None = None,
    max_entries: int | None = None,
    prefer_exact_title: bool = False,
    source: ReadSource = "chat",
) -> BatchWantResult:
    from app.list_match_utils import title_matches_query

    cap = max_entries if max_entries is not None else MAX_BATCH_WANT
    import_batch_id = str(uuid.uuid4()) if source == "import" else None
    if entries is not None:
        work = entries[:cap]
    elif titles is not None:
        work = [BatchWantEntry(fragment=t) for t in titles[:cap]]
    else:
        work = []

    result = BatchWantResult()
    read_books = await store.get_read_list(phone)
    read_titles = [b["title"] for b in read_books]

    for item in work:
        fragment = item.fragment
        want_note = item.want_note
        title, author = parse_title_author(fragment)
        search_title = title or fragment
        matches = await store.search_books_by_title_author(
            search_title,
            author,
            limit=8,
        )
        if not matches:
            if await store.has_want_title(phone, search_title, author):
                result.already_on_list.append(search_title)
                continue
            if any(title_matches_query(search_title, rt) for rt in read_titles):
                result.already_read.append(search_title)
                continue
            await store.add_custom_want(phone, search_title, author, want_note=want_note)
            result.logged_custom.append(search_title)
            result.added.append(search_title)
            if want_note and want_note.strip():
                result.notes_saved += 1
            await append_want_event(
                store,
                phone,
                source=source,
                custom_title=search_title,
                custom_author=author,
                want_note=want_note,
                import_batch_id=import_batch_id,
            )
            continue
        book = None
        if prefer_exact_title:
            book = pick_exact_title_match(search_title, matches)
        if book is None:
            book = pick_best_match(search_title, matches, author)
        if book is None:
            if await store.has_want_title(phone, search_title, author):
                result.already_on_list.append(search_title)
                continue
            if any(title_matches_query(search_title, rt) for rt in read_titles):
                result.already_read.append(search_title)
                continue
            await store.add_custom_want(phone, search_title, author, want_note=want_note)
            result.logged_custom.append(search_title)
            result.added.append(search_title)
            if want_note and want_note.strip():
                result.notes_saved += 1
            await append_want_event(
                store,
                phone,
                source=source,
                custom_title=search_title,
                custom_author=author,
                want_note=want_note,
                import_batch_id=import_batch_id,
            )
            continue
        status = await store.add_to_want_list(phone, book["id"], want_note=want_note)
        if status == "on_read_list":
            result.already_read.append(book["title"])
            continue
        if status == "already_want":
            result.already_on_list.append(book["title"])
            continue
        result.added.append(book["title"])
        if want_note and want_note.strip():
            result.notes_saved += 1
        await append_want_event(
            store,
            phone,
            source=source,
            book_id=int(book["id"]),
            want_note=want_note,
            import_batch_id=import_batch_id,
        )
    return result


async def batch_add_wants_by_ordinals(
    store: Store,
    phone: str,
    ordinals: list[int],
) -> BatchWantResult:
    """Add picks from the user's last recommendation list by position."""
    result = BatchWantResult()
    last_recs = await store.get_last_recommendations(phone)
    if not last_recs:
        result.not_found.extend(f"#{n}" for n in ordinals[:MAX_BATCH_WANT])
        return result

    seen_ids: set[int] = set()
    for ord_num in ordinals[:MAX_BATCH_WANT]:
        idx = int(ord_num) - 1
        if idx < 0 or idx >= len(last_recs):
            result.not_found.append(f"#{ord_num}")
            continue
        book_id = int(last_recs[idx])
        if book_id in seen_ids:
            continue
        seen_ids.add(book_id)
        book = await store.get_book_by_id(book_id)
        if not book:
            result.not_found.append(f"#{ord_num}")
            continue
        status = await store.add_to_want_list(phone, book_id)
        if status == "on_read_list":
            result.already_read.append(book["title"])
            continue
        if status == "already_want":
            result.already_on_list.append(book["title"])
            continue
        result.added.append(book["title"])
        await append_want_event(
            store,
            phone,
            source="chat",
            book_id=book_id,
        )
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
        missing = ", ".join(result.not_found)
        lines.append(
            f"No recent recommendation at position {missing}."
            if all(item.startswith("#") for item in result.not_found)
            else f"Not in catalog: {missing}."
        )
    if result.notes_saved > 0:
        noun = "book" if result.notes_saved == 1 else "books"
        lines.append(f"Saved personal notes on {result.notes_saved} {noun}.")
    lines.append("Say *list my want list* to see everything saved.")
    return "\n".join(lines)
