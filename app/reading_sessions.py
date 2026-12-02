"""In-progress reading sessions (M1.71.2 / reader state Phase 4)."""

from __future__ import annotations

from typing import Any

from app.reading_events import (
    EVENT_ABANDONED,
    EVENT_FINISHED,
    EVENT_IMPORTED,
)
from app.store import Store

EVENT_STARTED_READING = "started_reading"
EVENT_CLEARED_STARTED = "cleared_started_reading"

_CLOSE_EVENT_TYPES = frozenset(
    {
        EVENT_FINISHED,
        EVENT_IMPORTED,
        EVENT_ABANDONED,
        EVENT_CLEARED_STARTED,
        "finished",
    }
)


def _session_key(event: dict[str, Any]) -> str | None:
    book_id = event.get("book_id")
    if book_id is not None:
        try:
            return f"book:{int(book_id)}"
        except (TypeError, ValueError):
            pass
    title = (event.get("custom_title") or "").strip().casefold()
    if title:
        return f"title:{title}"
    return None


def _row_session_key(row: dict[str, Any]) -> str | None:
    book_id = row.get("id")
    if book_id is not None:
        try:
            return f"book:{int(book_id)}"
        except (TypeError, ValueError):
            pass
    title = (row.get("title") or "").strip().casefold()
    if title:
        return f"title:{title}"
    return None


async def fetch_currently_reading(
    store: Store,
    phone: str,
    *,
    want_rows: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """
    Rows the user has marked in-progress via ``started_reading`` events
    that are still on the want list (not finished on read list).
    """
    from app.list_match_utils import normalize_title_key

    events = await store.get_reading_events(phone, limit=500)
    open_sessions: dict[str, dict[str, Any]] = {}

    for event in events:
        key = _session_key(event)
        if not key:
            continue
        etype = (event.get("event_type") or "").strip()
        if etype == EVENT_STARTED_READING:
            open_sessions[key] = {
                "book_id": event.get("book_id"),
                "title": (event.get("custom_title") or "").strip() or None,
                "author": (event.get("custom_author") or "").strip() or None,
                "started_at": event.get("created_at"),
                "session_key": key,
            }
        elif etype in _CLOSE_EVENT_TYPES:
            open_sessions.pop(key, None)

    if not open_sessions:
        return []

    wants = want_rows if want_rows is not None else await store.get_want_list(phone)
    read_list = await store.get_read_list(phone)
    read_keys = {
        _row_session_key(r) for r in read_list if _row_session_key(r)
    }

    matched: list[dict[str, Any]] = []
    for row in wants:
        key = _row_session_key(row)
        if not key or key not in open_sessions:
            continue
        if key in read_keys:
            continue
        session = dict(open_sessions[key])
        session["title"] = (row.get("title") or session.get("title") or "").strip()
        session["author"] = row.get("author") or session.get("author")
        session["want_note"] = (row.get("want_note") or "").strip() or None
        session["title_key"] = normalize_title_key(session["title"] or "")
        matched.append(session)
    return matched


def candidate_is_currently_reading(
    candidate: Any,
    currently_reading: list[dict[str, Any]],
) -> bool:
    """True when a backlog candidate matches an in-progress want row."""
    from app.list_match_utils import normalize_title_key, title_matches_query

    if not currently_reading:
        return False
    book_id = getattr(candidate, "book_id", None)
    if book_id is None and isinstance(candidate, dict):
        book_id = candidate.get("book_id")
    title = (
        getattr(candidate, "title", None)
        if not isinstance(candidate, dict)
        else candidate.get("title")
    )
    title = (title or "").strip()
    title_key = normalize_title_key(title)

    for row in currently_reading:
        rid = row.get("book_id")
        if book_id is not None and rid is not None and int(book_id) == int(rid):
            return True
        row_title = (row.get("title") or "").strip()
        if row_title and title and title_matches_query(title, row_title):
            return True
        if title_key and row.get("title_key") == title_key:
            return True
    return False


async def row_is_currently_reading(
    store: Store,
    phone: str,
    row: dict[str, Any],
) -> bool:
    """True when this shelf row has an open ``started_reading`` session."""
    key = _row_session_key(row)
    if not key:
        return False
    for open_row in await fetch_currently_reading(store, phone):
        if _row_session_key(open_row) == key:
            return True
        bid = row.get("id")
        oid = open_row.get("book_id")
        if bid is not None and oid is not None and int(bid) == int(oid):
            return True
        from app.list_match_utils import title_matches_query

        t1 = (row.get("title") or "").strip()
        t2 = (open_row.get("title") or "").strip()
        if t1 and t2 and title_matches_query(t1, t2):
            return True
    return False


async def record_cleared_started(
    store: Store,
    phone: str,
    *,
    book_id: int | None = None,
    title: str | None = None,
    author: str | None = None,
) -> int:
    """Close an in-progress session without finishing (back to TBR-only)."""
    from app.reader_state import mark_reader_state_stale

    event_id = await store.append_reading_event(
        phone,
        event_type=EVENT_CLEARED_STARTED,
        book_id=book_id,
        custom_title=title,
        custom_author=author,
    )
    await mark_reader_state_stale(store, phone)
    return event_id


async def record_started_reading(
    store: Store,
    phone: str,
    *,
    book_id: int | None = None,
    title: str | None = None,
    author: str | None = None,
    note: str | None = None,
    started_at: str | None = None,
) -> int:
    """Append ``started_reading`` and invalidate reader state cache."""
    from app.reader_state import mark_reader_state_stale

    event_id = await store.append_reading_event(
        phone,
        event_type=EVENT_STARTED_READING,
        book_id=book_id,
        custom_title=title,
        custom_author=author,
        event_text=note,
        created_at=(started_at or "").strip() or None,
    )
    await mark_reader_state_stale(store, phone)
    return event_id
