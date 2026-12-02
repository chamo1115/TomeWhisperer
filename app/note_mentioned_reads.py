"""Detect finished-read mentions inside want/read notes.

Ingest: offer to log catalog-matched titles the note implies they already finished.
Discuss: use those titles' catalog as referenced taste (not invented finished reads)
and offer the same confirm CTA as a fallback.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from app.store import Store
from app.telegram_keyboards import inline_button, inline_keyboard

logger = logging.getLogger(__name__)

PENDING_NOTE_MENTION_KEY = "pending_note_mention_log"
# Book ids the user declined to log from a note mention (Don't ask again).
NOTE_MENTION_DECLINED_KEY = "note_mention_declined_ids"

# "I loved The Da Vinci Code" / "because I enjoyed Sophie's World"
_FINISHED_MENTION_RES = (
    re.compile(
        r"\b(?:because\s+)?i\s+(?:loved|enjoyed|adore(?:d)?|finished|read)\s+"
        r"(.+?)(?=\s+so\b|\s+and\b|\s+because\b|\s+by\b|[.!,?;:\n]|$)",
        re.I,
    ),
    re.compile(
        r"\b(?:loved|enjoyed|adore(?:d)?|finished)\s+"
        r"(.+?)(?=\s+so\b|\s+and\b|\s+because\b|\s+by\b|[.!,?;:\n]|$)",
        re.I,
    ),
    re.compile(
        r"\bafter\s+(?:reading|finishing)\s+"
        r"(.+?)(?=\s+so\b|\s+and\b|\s+because\b|[.!,?;:\n]|$)",
        re.I,
    ),
)

_NOISE_TAILS = re.compile(
    r"\s+(?:so\s+i\s+hope.*|and\s+hope.*|to\s+replicate.*)$",
    re.I,
)


def extract_finished_title_mentions(note: str) -> list[str]:
    """Pull candidate finished titles from free-text notes (deduped, order preserved)."""
    text = (note or "").strip()
    if not text:
        return []
    found: list[str] = []
    seen: set[str] = set()
    for cre in _FINISHED_MENTION_RES:
        for m in cre.finditer(text):
            raw = (m.group(1) or "").strip(" \"'`*_")
            raw = _NOISE_TAILS.sub("", raw).strip(" \"'`*_")
            raw = re.sub(r"^(?:the\s+book\s+)", "", raw, flags=re.I).strip()
            # Common glued forms
            raw = re.sub(r"\bdavinci\b", "Da Vinci", raw, flags=re.I)
            if len(raw) < 3 or len(raw) > 80:
                continue
            # Drop pronoun / non-title fragments
            if re.match(r"^(?:it|this|that|them|one|books?)\b", raw, re.I):
                continue
            key = re.sub(r"[^a-z0-9]+", "", raw.lower())
            if not key or key in seen:
                continue
            seen.add(key)
            found.append(raw)
    return found


def format_note_mention_offer(book: dict[str, Any]) -> str:
    title = (book.get("title") or "").strip() or "that book"
    author = (book.get("author") or "").strip()
    by = f" by {author}" if author and author != "Unknown" else ""
    return (
        f"I noticed a book in your note isn't on your finished list yet. "
        f"Would you like me to add *{title}*{by}?"
    )


def note_mention_confirm_keyboard(book_id: int) -> dict[str, Any]:
    bid = int(book_id)
    return inline_keyboard(
        [
            [
                inline_button("Yes, log it", callback_data=f"nmr:y:{bid}"),
                inline_button("No", callback_data=f"nmr:n:{bid}"),
            ]
        ]
    )


def parse_note_mention_callback(data: str) -> tuple[str, int] | None:
    raw = (data or "").strip()
    m = re.match(r"^nmr:([yn]):(\d+)$", raw)
    if not m:
        return None
    return m.group(1), int(m.group(2))


async def set_pending_note_mention(
    store: Store,
    phone: str,
    book: dict[str, Any],
) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    profile[PENDING_NOTE_MENTION_KEY] = {
        "book_id": int(book["id"]),
        "title": book.get("title"),
        "author": book.get("author"),
    }
    await store.update_profile(phone, profile)


async def clear_pending_note_mention(store: Store, phone: str) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    if PENDING_NOTE_MENTION_KEY in profile:
        del profile[PENDING_NOTE_MENTION_KEY]
        await store.update_profile(phone, profile)


async def get_declined_note_mention_ids(store: Store, phone: str) -> set[int]:
    user = await store.get_or_create_user(phone)
    raw = (user.get("profile_json") or {}).get(NOTE_MENTION_DECLINED_KEY)
    if not isinstance(raw, list):
        return set()
    out: set[int] = set()
    for item in raw:
        try:
            out.add(int(item))
        except (TypeError, ValueError):
            continue
    return out


async def remember_declined_note_mention(
    store: Store,
    phone: str,
    book_id: int,
) -> None:
    """Persist a No on note→finished so we don't re-offer that catalog id."""
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    existing = profile.get(NOTE_MENTION_DECLINED_KEY)
    ids: list[int] = []
    if isinstance(existing, list):
        for item in existing:
            try:
                ids.append(int(item))
            except (TypeError, ValueError):
                continue
    bid = int(book_id)
    if bid not in ids:
        ids.append(bid)
    # Cap growth — keep most recent declines.
    profile[NOTE_MENTION_DECLINED_KEY] = ids[-100:]
    await store.update_profile(phone, profile)


async def resolve_unlogged_finished_mentions(
    store: Store,
    phone: str,
    note: str,
    *,
    exclude_titles: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Catalog-match finished-language titles in ``note`` that are not on the read list."""
    from app.list_match_utils import normalize_title_key, title_matches_query
    from app.shelf_ingest import resolve_import_catalog_match

    mentions = extract_finished_title_mentions(note)
    if not mentions:
        return []

    declined = await get_declined_note_mention_ids(store, phone)
    exclude_keys = {
        normalize_title_key(t) for t in (exclude_titles or []) if (t or "").strip()
    }
    out: list[dict[str, Any]] = []
    seen_ids: set[int] = set()

    for mention in mentions:
        if normalize_title_key(mention) in exclude_keys:
            continue
        if any(title_matches_query(mention, ex) for ex in (exclude_titles or []) if ex):
            continue
        if await store.has_read_title(phone, mention):
            continue
        book = await resolve_import_catalog_match(store, mention, None)
        if book is None:
            matches = await store.search_books_by_title_author(mention, None, limit=5)
            if matches:
                from app.book_match import pick_best_match

                book = pick_best_match(mention, matches, None) or matches[0]
        if not book or book.get("id") is None:
            continue
        bid = int(book["id"])
        if bid in seen_ids or bid in declined:
            continue
        if await store.is_on_read_list(phone, bid):
            continue
        # Title already finished under a different catalog id / custom row
        bt = str(book.get("title") or mention)
        ba = str(book.get("author") or "").strip() or None
        if await store.has_read_title(phone, bt, ba):
            continue
        seen_ids.add(bid)
        out.append(
            {
                "id": bid,
                "title": bt,
                "author": book.get("author") or "Unknown",
                "description": (book.get("description") or book.get("llm_pitch_snippet") or "")[
                    :650
                ],
                "genres": book.get("genres") or "",
                "mention_raw": mention,
            }
        )
    return out


async def offer_for_note(
    store: Store,
    phone: str,
    note: str | None,
    *,
    exclude_title: str | None = None,
) -> tuple[str | None, dict[str, Any] | None, dict[str, Any] | None]:
    """If note cites an unlogged finished title, return (footer, keyboard, book)."""
    if not (note or "").strip():
        return None, None, None
    books = await resolve_unlogged_finished_mentions(
        store,
        phone,
        note or "",
        exclude_titles=[exclude_title] if exclude_title else None,
    )
    if not books:
        return None, None, None
    book = books[0]
    await set_pending_note_mention(store, phone, book)
    footer = format_note_mention_offer(book)
    kb = note_mention_confirm_keyboard(int(book["id"]))
    return footer, kb, book


def format_note_reference_catalog_section(books: list[dict[str, Any]]) -> str:
    """Prompt section: catalog for titles named in the user's note (not logged finished)."""
    if not books:
        return ""
    lines = [
        "Referenced in the user's note (NOT on finished-read list unless they confirm later):",
        "Use genres / tropes / catalog blurbs as taste signals. Phrase as what their note said "
        "(e.g. \"your note said you loved X\"), never as a logged finished read.",
    ]
    for b in books:
        title = b.get("title") or "Unknown"
        author = b.get("author") or "Unknown"
        genres = (b.get("genres") or "").strip()
        desc = (b.get("description") or "").strip()[:400]
        lines.append(f"- *{title}* by {author}")
        if genres:
            lines.append(f"  Genres: {genres}")
        if desc:
            lines.append(f"  Catalog: {desc}")
    return "\n".join(lines)


def extract_want_note_from_add_message(user_msg: str, *, title: str | None = None) -> str | None:
    """Pull a trailing personal note from an add-to-want chat message."""
    from app.read_log import extract_read_note_from_message

    note = extract_read_note_from_message(user_msg, title=title)
    if note:
        return note
    # "… to my want list: I want to read it because…"
    m = re.search(
        r"\b(?:want\s+list|tbr)\b\s*[:\-—–]\s*(.+)$",
        user_msg or "",
        re.I | re.DOTALL,
    )
    if m:
        tail = m.group(1).strip()
        if len(tail) >= 8:
            return tail
    return None


async def confirm_log_note_mention(
    store: Store,
    phone: str,
    book_id: int,
) -> str:
    """User accepted the offer — add to finished list."""
    from app.reading_events import append_read_event

    book = await store.get_book_by_id(int(book_id))
    if not book:
        await clear_pending_note_mention(store, phone)
        return "I couldn't find that catalog title anymore — try logging it by name."

    title = str(book.get("title") or "")
    author = str(book.get("author") or "") or None
    if await store.is_on_read_list(phone, int(book_id)) or await store.has_read_title(
        phone, title, author
    ):
        await clear_pending_note_mention(store, phone)
        return f"*{title}* is already on your finished list."

    added, _ = await store.add_to_read_list(phone, int(book_id))
    if not added:
        # May already be there via title match
        await clear_pending_note_mention(store, phone)
        return f"*{title}* is already on your finished list."

    await append_read_event(
        store,
        phone,
        source="chat",
        book_id=int(book_id),
        read_note="Logged from a note mention (confirmed).",
    )
    await clear_pending_note_mention(store, phone)
    by = f" by {author}" if author and author != "Unknown" else ""
    return f"Logged *{title}*{by} as finished."
