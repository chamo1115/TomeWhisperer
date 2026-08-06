"""Parse and batch-log multiple books from one user message."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from typing import Any

from app.book_match import parse_title_author
from app.shelf_ingest import resolve_import_catalog_match
from app.intent_utils import looks_like_add_want_request
from app.read_log import (
    READ_SIGNALS,
    _message_mentions_finished_book,
    infer_finished_title,
    rating_from_sentiment,
    strip_read_log_contrast_tail,
    strip_read_log_sentiment_tail,
    truncate_read_clause_preference_tail,
)
from app.list_sync import BatchReadOutcome
from app.list_match_utils import title_matches_query
from app.provenance import provenance_event_metadata, provenance_from_paste
from app.reading_events import ReadSource, append_read_event
from app.store import Store
from app.title_list_parse import clean_title_fragment, split_title_segments, looks_like_read_sentiment_fragment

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

    clause = strip_read_log_contrast_tail(
        strip_read_log_sentiment_tail(truncate_read_clause_preference_tail(clause.strip()))
    )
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
        if looks_like_read_sentiment_fragment(part):
            continue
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
        titles = [t for t in titles if t and not looks_like_read_sentiment_fragment(t)]
        if len(titles) >= 2:
            return titles[:MAX_BATCH_LOG]
    parsed = extract_book_titles_from_message(user_msg)
    parsed = [t for t in parsed if not looks_like_read_sentiment_fragment(t)]
    return parsed[:MAX_BATCH_LOG]


@dataclass
class BatchReadEntry:
    """One title to log, with optional per-book note and rating (M1.68 import)."""

    fragment: str
    read_note: str | None = None
    rating: int | None = None
    recommender: str | None = None
    provenance_source: str | None = None


@dataclass
class BatchLogResult:
    logged_catalog: list[str] = field(default_factory=list)
    logged_custom: list[str] = field(default_factory=list)
    already_on_list: list[str] = field(default_factory=list)
    removed_from_want: list[str] = field(default_factory=list)
    unmatched: list[str] = field(default_factory=list)
    ambiguous: list[str] = field(default_factory=list)
    notes_saved: int = 0

    def to_sync_outcome(self) -> BatchReadOutcome:
        return BatchReadOutcome(
            logged=self.logged_catalog + self.logged_custom,
            removed_from_want=self.removed_from_want,
            already_on_read=self.already_on_list,
        )


def _read_entry_metadata(
    item: BatchReadEntry,
    *,
    source: ReadSource,
    import_batch_id: str | None,
) -> dict[str, Any] | None:
    if source != "import":
        return None
    prov = provenance_from_paste(
        recommender=item.recommender,
        provenance_source=item.provenance_source,
        note=item.read_note,
    )
    return provenance_event_metadata(
        prov,
        extra={"import_batch_id": import_batch_id} if import_batch_id else None,
    )


async def batch_log_reads(
    store: Store,
    phone: str,
    titles: list[str] | None = None,
    *,
    entries: list[BatchReadEntry] | None = None,
    sentiment: str | None = None,
    max_entries: int | None = None,
    source: ReadSource = "chat",
) -> BatchLogResult:
    """Log multiple reads. Pass ``entries`` for per-book note/rating, or ``titles`` for legacy batch."""
    cap = max_entries if max_entries is not None else MAX_BATCH_LOG
    default_rating = rating_from_sentiment(sentiment)
    import_batch_id = str(uuid.uuid4()) if source == "import" else None
    if entries is not None:
        work: list[BatchReadEntry] = entries[:cap]
    elif titles is not None:
        work = [
            BatchReadEntry(fragment=t, rating=default_rating)
            for t in titles[:cap]
        ]
    else:
        work = []

    result = BatchLogResult()
    read_books = await store.get_read_list(phone)
    read_titles = [b["title"] for b in read_books]

    def _already_on_read(search_title: str) -> bool:
        if any(title_matches_query(search_title, rt) for rt in read_titles):
            return True
        return False

    def _mark_already(search_title: str) -> None:
        result.already_on_list.append(search_title)

    for item in work:
        fragment = item.fragment
        read_note = item.read_note
        rating = item.rating if item.rating is not None else default_rating
        title, author = parse_title_author(fragment)
        search_title = title or fragment
        meta = _read_entry_metadata(
            item, source=source, import_batch_id=import_batch_id
        )
        if _already_on_read(search_title):
            matched_read = next(
                (
                    b
                    for b in read_books
                    if title_matches_query(search_title, b.get("title") or "")
                ),
                None,
            )
            display = (
                (matched_read.get("title") if matched_read else None) or search_title
            ).strip()
            _mark_already(display)
            if meta or (read_note and read_note.strip()):
                # Prefer the matched list row so notes land on the real title.
                matched_id = matched_read.get("id") if matched_read else None
                if matched_id is not None:
                    await store.merge_read_note(
                        phone, read_note, book_id=int(matched_id)
                    )
                    await append_read_event(
                        store,
                        phone,
                        source=source,
                        book_id=int(matched_id),
                        read_note=read_note,
                        rating=rating,
                        import_batch_id=import_batch_id,
                        metadata=meta,
                    )
                else:
                    matched_title = display
                    await store.merge_read_note(
                        phone, read_note, custom_title=matched_title
                    )
                    await append_read_event(
                        store,
                        phone,
                        source=source,
                        custom_title=matched_title,
                        custom_author=author
                        or (matched_read.get("author") if matched_read else None),
                        read_note=read_note,
                        rating=rating,
                        import_batch_id=import_batch_id,
                        metadata=meta,
                    )
                if read_note and read_note.strip():
                    result.notes_saved += 1
            continue
        book = await resolve_import_catalog_match(store, search_title, author)
        if book is None:
            if await store.has_read_title(phone, search_title):
                matched_custom = await store.find_matching_custom_read(
                    phone, search_title
                )
                matched_title = (
                    (matched_custom.get("title") if matched_custom else None)
                    or search_title
                ).strip()
                _mark_already(matched_title)
                if meta or (read_note and read_note.strip()):
                    await store.merge_read_note(
                        phone, read_note, custom_title=matched_title
                    )
                    await append_read_event(
                        store,
                        phone,
                        source=source,
                        custom_title=matched_title,
                        custom_author=author
                        or (
                            matched_custom.get("author") if matched_custom else None
                        ),
                        read_note=read_note,
                        rating=rating,
                        import_batch_id=import_batch_id,
                        metadata=meta,
                    )
                    if read_note and read_note.strip():
                        result.notes_saved += 1
                continue
            added_new = await store.add_custom_read(
                phone, search_title, author, read_note=read_note, rating=rating
            )
            if not added_new:
                _mark_already(search_title)
                continue
            read_titles.append(search_title)
            result.logged_custom.append(search_title)
            if read_note and read_note.strip():
                result.notes_saved += 1
            await append_read_event(
                store,
                phone,
                source=source,
                custom_title=search_title,
                custom_author=author,
                read_note=read_note,
                rating=rating,
                import_batch_id=import_batch_id,
                metadata=meta,
            )
            continue

        if await store.is_on_read_list(phone, book["id"]):
            result.already_on_list.append(book["title"])
            if meta or (read_note and read_note.strip()):
                await store.merge_read_note(
                    phone, read_note, book_id=int(book["id"])
                )
                await append_read_event(
                    store,
                    phone,
                    source=source,
                    book_id=int(book["id"]),
                    read_note=read_note,
                    rating=rating,
                    import_batch_id=import_batch_id,
                    metadata=meta,
                )
                if read_note and read_note.strip():
                    result.notes_saved += 1
            continue
        _added, removed_want = await store.add_to_read_list(
            phone, book["id"], rating=rating, read_note=read_note
        )
        if removed_want:
            result.removed_from_want.append(book["title"])
        read_titles.append(book["title"])
        result.logged_catalog.append(book["title"])
        if read_note and read_note.strip():
            result.notes_saved += 1
        await append_read_event(
            store,
            phone,
            source=source,
            book_id=int(book["id"]),
            read_note=read_note,
            rating=rating,
            import_batch_id=import_batch_id,
            metadata=meta,
        )
    return result


def format_batch_log_reply(result: BatchLogResult, *, input_count: int) -> str:
    from app.list_sync import format_batch_read_reply

    return format_batch_read_reply(result.to_sync_outcome(), input_count=input_count)
