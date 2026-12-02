"""Pending optional note after Add-books → Title & author ingest."""

from __future__ import annotations

import re
from typing import Any, Literal

from app.store import Store

PENDING_TITLE_NOTE_KEY = "pending_title_note"
# After title-add note + Yes/No finished-mention offer: send the Want/Read card
# only once the user has answered the offer.
PENDING_DEFERRED_SHELF_CARD_KEY = "pending_deferred_shelf_card"

CaptureDestination = Literal["want", "read"]

_SKIP_RE = re.compile(
    r"^\s*(?:skip|no|nope|nah|pass|none|n\/a|without(?:\s+a)?\s+note)\s*[.!?]?\s*$",
    re.I,
)


def looks_like_title_note_skip(text: str) -> bool:
    return bool(_SKIP_RE.match((text or "").strip()))


def format_title_note_prompt(title: str, *, destination: CaptureDestination = "want") -> str:
    """Single post-ingest message: confirmation + optional note ask."""
    label = "want list" if destination == "want" else "finished list"
    return (
        f"Saved *{title}* to your {label}.\n\n"
        "**Add a short note?** (why you saved it, who recommended it, mood…)\n"
        "Reply with the note, or *skip*."
    )


def format_title_add_failed_message(*, destination: CaptureDestination = "want") -> str:
    label = "want list" if destination == "want" else "read list"
    return (
        f"I couldn't save that to your {label}. "
        "Try **Add books** → **Title & author**, "
        "e.g. *The Martian by Andy Weir*."
    )


def format_orphan_title_note_message() -> str:
    return (
        "I don't have that save on file anymore — your note wasn't added. "
        "Tap **Add books** to try again."
    )


async def find_row_after_title_capture(
    store: Store,
    phone: str,
    *,
    display_title: str,
    author: str | None,
    destination: CaptureDestination,
) -> dict[str, Any] | None:
    """Shelf row after a title-capture agent add, or None if the write did not land."""
    title = (display_title or "").strip()
    if not title:
        return None
    if destination == "want":
        return await store.find_want_list_row(phone, title, author)
    from app.list_match_utils import title_matches_query

    for row in await store.get_read_list(phone):
        if title_matches_query(title, row.get("title") or ""):
            return row
    return None


async def get_pending_title_note(store: Store, phone: str) -> dict[str, Any] | None:
    user = await store.get_or_create_user(phone)
    raw = (user.get("profile_json") or {}).get(PENDING_TITLE_NOTE_KEY)
    if not isinstance(raw, dict):
        return None
    title = str(raw.get("title") or "").strip()
    if not title:
        return None
    dest = raw.get("destination")
    if dest not in {"want", "read"}:
        dest = "want"
    book_id = raw.get("book_id")
    try:
        book_id_int = int(book_id) if book_id is not None else None
    except (TypeError, ValueError):
        book_id_int = None
    return {
        "destination": dest,
        "title": title,
        "author": (str(raw.get("author") or "").strip() or None),
        "book_id": book_id_int,
    }


async def set_pending_title_note(
    store: Store,
    phone: str,
    *,
    title: str,
    destination: CaptureDestination = "want",
    author: str | None = None,
    book_id: int | None = None,
) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    payload: dict[str, Any] = {
        "destination": destination,
        "title": title.strip(),
        "author": (author or "").strip() or None,
    }
    if book_id is not None:
        payload["book_id"] = int(book_id)
    profile[PENDING_TITLE_NOTE_KEY] = payload
    await store.update_profile(phone, profile)


async def clear_pending_title_note(store: Store, phone: str) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    if PENDING_TITLE_NOTE_KEY in profile:
        del profile[PENDING_TITLE_NOTE_KEY]
        await store.update_profile(phone, profile)


async def resolve_row_for_pending_note(
    store: Store,
    phone: str,
    pending: dict[str, Any],
) -> dict[str, Any] | None:
    """Find the shelf row that was just saved for note attachment."""
    title = str(pending.get("title") or "").strip()
    author = pending.get("author")
    book_id = pending.get("book_id")
    dest = pending.get("destination") or "want"
    if dest == "want":
        if book_id is not None:
            row = await store.find_want_list_row(phone, title, author)
            if row and row.get("id") is not None and int(row["id"]) == int(book_id):
                return row
        return await store.find_want_list_row(phone, title, author)
    # read
    if book_id is not None and await store.is_on_read_list(phone, int(book_id)):
        for row in await store.get_read_list(phone):
            if row.get("id") is not None and int(row["id"]) == int(book_id):
                return row
    from app.list_match_utils import title_matches_query

    for row in await store.get_read_list(phone):
        if title_matches_query(title, row.get("title") or ""):
            return row
    return None


async def set_deferred_shelf_card(
    store: Store,
    phone: str,
    *,
    title: str,
    destination: CaptureDestination = "want",
    author: str | None = None,
    book_id: int | None = None,
) -> None:
    """Remember which shelf card to send after a note-mention Yes/No."""
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    payload: dict[str, Any] = {
        "destination": destination,
        "title": title.strip(),
        "author": (author or "").strip() or None,
    }
    if book_id is not None:
        payload["book_id"] = int(book_id)
    profile[PENDING_DEFERRED_SHELF_CARD_KEY] = payload
    await store.update_profile(phone, profile)


async def pop_deferred_shelf_card(
    store: Store,
    phone: str,
) -> dict[str, Any] | None:
    """Return and clear a deferred shelf card payload, if any."""
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    raw = profile.pop(PENDING_DEFERRED_SHELF_CARD_KEY, None)
    if raw is not None:
        await store.update_profile(phone, profile)
    if not isinstance(raw, dict):
        return None
    title = str(raw.get("title") or "").strip()
    if not title:
        return None
    dest = raw.get("destination")
    if dest not in {"want", "read"}:
        dest = "want"
    book_id = raw.get("book_id")
    try:
        book_id_int = int(book_id) if book_id is not None else None
    except (TypeError, ValueError):
        book_id_int = None
    return {
        "destination": dest,
        "title": title,
        "author": (str(raw.get("author") or "").strip() or None),
        "book_id": book_id_int,
    }


async def clear_deferred_shelf_card(store: Store, phone: str) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    if PENDING_DEFERRED_SHELF_CARD_KEY in profile:
        del profile[PENDING_DEFERRED_SHELF_CARD_KEY]
        await store.update_profile(phone, profile)
