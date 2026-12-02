"""Batch add titles to the want list."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field

from app.book_match import parse_title_author, pick_exact_title_match
from app.shelf_ingest import resolve_import_catalog_match
from app.intent_utils import looks_like_add_want_request
from app.provenance import (
    provenance_event_metadata,
    provenance_from_paste,
)
from app.reading_events import ReadSource, append_read_event, append_want_event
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
    recommender: str | None = None
    provenance_source: str | None = None


@dataclass
class BatchWantResult:
    added: list[str] = field(default_factory=list)
    logged_custom: list[str] = field(default_factory=list)
    already_on_list: list[str] = field(default_factory=list)
    already_read: list[str] = field(default_factory=list)
    # Subset of already_read where a user note was merged onto the read row.
    already_read_notes_kept: list[str] = field(default_factory=list)
    not_found: list[str] = field(default_factory=list)
    notes_saved: int = 0


def _want_entry_metadata(
    item: BatchWantEntry,
    *,
    source: ReadSource,
    import_batch_id: str | None,
) -> dict | None:
    """Structured provenance for paste import writers."""
    if source != "import":
        return None
    prov = provenance_from_paste(
        recommender=item.recommender,
        provenance_source=item.provenance_source,
        note=item.want_note,
    )
    return provenance_event_metadata(
        prov,
        extra={"import_batch_id": import_batch_id} if import_batch_id else None,
    )


async def _coalesce_and_split_fragments(
    store: Store,
    fragments: list[str],
) -> list[str]:
    """Rejoin accidental 'and' splits when the compound title is in the catalog.

    e.g. ``The Master`` + ``Margarita by Milhaud Bulgakov`` → one fragment when
    *The Master and Margarita* resolves locally.
    """
    if len(fragments) < 2:
        return fragments
    from app.book_match import pick_exact_title_match
    from app.shelf_ingest import resolve_import_catalog_match

    out: list[str] = []
    i = 0
    while i < len(fragments):
        if i + 1 < len(fragments) and " by " not in fragments[i].lower():
            combined = f"{fragments[i].strip()} and {fragments[i + 1].strip()}"
            title, author = parse_title_author(combined)
            book = await resolve_import_catalog_match(store, title, author)
            if book is not None and (
                pick_exact_title_match(title, [book]) is not None
                or pick_exact_title_match(title.split(":")[0].strip(), [book]) is not None
            ):
                out.append(combined)
                i += 2
                continue
        out.append(fragments[i])
        i += 1
    return out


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

    if len(work) >= 2:
        coalesced = await _coalesce_and_split_fragments(
            store, [item.fragment for item in work]
        )
        if len(coalesced) < len(work):
            # Preserve notes from the first fragment of each coalesced pair.
            by_frag = {item.fragment: item for item in work}
            rebuilt: list[BatchWantEntry] = []
            for frag in coalesced:
                base = by_frag.get(frag)
                if base is not None:
                    rebuilt.append(base)
                else:
                    # Combined fragment — keep provenance from the left piece when possible.
                    left = frag.split(" and ", 1)[0].strip()
                    seed = by_frag.get(left) or work[0]
                    rebuilt.append(
                        BatchWantEntry(
                            fragment=frag,
                            want_note=seed.want_note,
                            recommender=seed.recommender,
                            provenance_source=seed.provenance_source,
                        )
                    )
            work = rebuilt

    result = BatchWantResult()
    read_books = await store.get_read_list(phone)
    read_titles = [b["title"] for b in read_books]

    for item in work:
        fragment = item.fragment
        want_note = item.want_note
        title, author = parse_title_author(fragment)
        search_title = title or fragment
        meta = _want_entry_metadata(
            item, source=source, import_batch_id=import_batch_id
        )
        book = await resolve_import_catalog_match(store, search_title, author)
        if book is None and prefer_exact_title:
            # Rare: exact-title preference after shelf matcher miss.
            matches = await store.search_books_by_title_author(
                search_title, author, limit=8
            )
            book = pick_exact_title_match(search_title, matches) if matches else None
        if book is None:
            matched_want = await store.find_want_list_row(
                phone, search_title, author
            )
            if matched_want is not None:
                display = (matched_want.get("title") or search_title).strip()
                result.already_on_list.append(display)
                if meta or (want_note and want_note.strip()):
                    matched_id = matched_want.get("id")
                    if matched_id is not None:
                        await store.merge_want_note(
                            phone, want_note, book_id=int(matched_id)
                        )
                        await append_want_event(
                            store,
                            phone,
                            source=source,
                            book_id=int(matched_id),
                            want_note=want_note,
                            import_batch_id=import_batch_id,
                            metadata=meta,
                        )
                    else:
                        matched_title = display
                        matched_author = matched_want.get("author")
                        if matched_author == "Unknown":
                            matched_author = author
                        await store.merge_want_note(
                            phone,
                            want_note,
                            custom_title=matched_title,
                            custom_author=matched_author,
                        )
                        await append_want_event(
                            store,
                            phone,
                            source=source,
                            custom_title=matched_title,
                            custom_author=matched_author,
                            want_note=want_note,
                            import_batch_id=import_batch_id,
                            metadata=meta,
                        )
                    if want_note and want_note.strip():
                        result.notes_saved += 1
                continue
            if any(title_matches_query(search_title, rt) for rt in read_titles):
                result.already_read.append(search_title)
                # Want paste with a note on an already-read title: keep the note on read.
                if want_note and want_note.strip():
                    matched_read = next(
                        (
                            b
                            for b in read_books
                            if title_matches_query(search_title, b.get("title") or "")
                        ),
                        None,
                    )
                    if matched_read and matched_read.get("id") is not None:
                        await store.merge_read_note(
                            phone, want_note, book_id=int(matched_read["id"])
                        )
                        await append_read_event(
                            store,
                            phone,
                            source=source,
                            book_id=int(matched_read["id"]),
                            read_note=want_note,
                            import_batch_id=import_batch_id,
                            metadata=meta,
                        )
                    else:
                        matched_title = (
                            (matched_read.get("title") if matched_read else None)
                            or search_title
                        ).strip()
                        await store.merge_read_note(
                            phone, want_note, custom_title=matched_title
                        )
                        await append_read_event(
                            store,
                            phone,
                            source=source,
                            custom_title=matched_title,
                            custom_author=author,
                            read_note=want_note,
                            import_batch_id=import_batch_id,
                            metadata=meta,
                        )
                    kept_title = (
                        (matched_read.get("title") if matched_read else None)
                        or search_title
                    ).strip()
                    result.notes_saved += 1
                    result.already_read_notes_kept.append(kept_title)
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
                metadata=meta,
            )
            continue
        status = await store.add_to_want_list(phone, book["id"], want_note=want_note)
        if status == "on_read_list":
            result.already_read.append(book["title"])
            if want_note and want_note.strip():
                await store.merge_read_note(
                    phone, want_note, book_id=int(book["id"])
                )
                await append_read_event(
                    store,
                    phone,
                    source=source,
                    book_id=int(book["id"]),
                    read_note=want_note,
                    import_batch_id=import_batch_id,
                    metadata=meta,
                )
                result.notes_saved += 1
                result.already_read_notes_kept.append(book["title"])
            continue
        if status == "already_want":
            result.already_on_list.append(book["title"])
            if meta or (want_note and want_note.strip()):
                await store.merge_want_note(
                    phone, want_note, book_id=int(book["id"])
                )
                await append_want_event(
                    store,
                    phone,
                    source=source,
                    book_id=int(book["id"]),
                    want_note=want_note,
                    import_batch_id=import_batch_id,
                    metadata=meta,
                )
                if want_note and want_note.strip():
                    result.notes_saved += 1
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
            metadata=meta,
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


def format_already_read_on_want_line(
    title: str,
    *,
    note_kept: bool = False,
) -> str:
    """User-facing line when a want add hits an already-read title."""
    if note_kept:
        return (
            f"You've already read *{title}* — can't add it to your want list, "
            "but I kept your note on your read list."
        )
    return (
        f"You've already read *{title}* — can't add it to your want list."
    )


def format_already_read_on_want_lines(
    titles: list[str],
    *,
    notes_kept: list[str] | None = None,
) -> list[str]:
    kept = {t.casefold() for t in (notes_kept or []) if t}
    return [
        format_already_read_on_want_line(
            title,
            note_kept=title.casefold() in kept,
        )
        for title in titles
        if title
    ]


def format_batch_want_reply(result: BatchWantResult, *, input_count: int) -> str:
    if (
        not result.added
        and not result.already_on_list
        and not result.already_read
    ):
        if result.not_found:
            return (
                f"I couldn't find {', '.join(result.not_found)} in my catalog — "
                "try shorter titles or *Title by Author*."
            )
        return "Which books should I save? Say e.g. *add first* after a recommendation."

    lines: list[str] = []
    if result.added:
        if len(result.added) == input_count and not result.already_on_list and not result.already_read:
            lines.append(f"All {len(result.added)} books were added to your want list.")
        else:
            lines.append(f"Added {len(result.added)} book(s) to your want list:")
            for t in result.added:
                lines.append(f"- *{t}*")
    if result.already_read:
        lines.extend(
            format_already_read_on_want_lines(
                result.already_read,
                notes_kept=result.already_read_notes_kept,
            )
        )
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
    # Notes already called out in already-read lines when kept there.
    want_only_notes = result.notes_saved - len(result.already_read_notes_kept)
    if want_only_notes > 0:
        noun = "book" if want_only_notes == 1 else "books"
        lines.append(f"Saved personal notes on {want_only_notes} {noun}.")
    if result.added or result.already_on_list:
        lines.append("Say *list my want list* to see everything saved.")
    return "\n".join(lines)
