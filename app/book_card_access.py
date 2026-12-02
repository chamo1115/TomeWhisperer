"""Load / resolve user books into M1.74 cards (covers + entry hooks)."""

from __future__ import annotations

import re
from typing import Any

from app.book_card import (
    BookCard,
    BookCardRef,
    build_book_card,
    open_card_offer_keyboard,
    ref_from_row,
)
from app.covers import (
    cover_url_reachable,
    lookup_openlibrary_cover_keys,
)
from app.memory_retrieve import get_friend_whispers_for_book
from app.store import Store

# show Anathem / open card for Klara / book card Circe
_OPEN_BOOK_RE = re.compile(
    r"^\s*(?:"
    r"(?:show|open)\s+(?:(?:the|my)\s+)?(?:book\s+)?(?:card\s+(?:for\s+)?)?"
    r"|book\s+card\s+(?:for\s+)?"
    r"|card\s+for\s+"
    r")"
    r"(.+?)\s*$",
    re.I,
)

# Avoid stealing list / help commands.
_BLOCKED_OPEN_TAILS = frozenset(
    {
        "my books",
        "my book",
        "want list",
        "read list",
        "my want list",
        "my read list",
        "my tbr",
        "help",
    }
)


def extract_open_book_title(user_msg: str) -> str | None:
    """Parse NL entry hooks like ``show Anathem`` / ``open card for Klara``."""
    text = (user_msg or "").strip()
    if not text or len(text) > 120:
        return None
    m = _OPEN_BOOK_RE.match(text)
    if not m:
        return None
    title = m.group(1).strip().strip("\"'«»")
    title = re.sub(r"[?.!]+$", "", title).strip()
    if not title or title.casefold() in _BLOCKED_OPEN_TAILS:
        return None
    # Don't treat "show my want list" etc. as a title open.
    if title.casefold().startswith("my "):
        return None
    return title


async def _persist_cover(
    store: Store,
    book: dict[str, Any],
    *,
    cover_url: str | None = None,
    cover_olid: str | None = None,
) -> None:
    book_id = book.get("id")
    if book_id is None:
        return
    try:
        await store.set_book_cover(
            int(book_id),
            cover_url=cover_url,
            cover_olid=cover_olid,
            prefer_title=str(book.get("title") or "") or None,
        )
        if cover_url:
            book["cover_url"] = cover_url
        if cover_olid:
            book["cover_olid"] = cover_olid
    except Exception:
        # Card still works with ephemeral URL.
        if cover_url:
            book["cover_url"] = cover_url


async def ensure_catalog_cover(
    store: Store,
    book: dict[str, Any] | None,
    *,
    persist: bool = True,
    verify: bool = True,
) -> str | None:
    """Resolve a reachable OL cover (cover_i / edition OLID / ISBN); persist when ok.

    Prefer title-matched English covers from OL search. ISBN covers are a
    last resort and skipped for likely non-English ISBNs (German/French/…).

    ``verify=False`` skips HTTP probes (unit tests / offline).
    """
    import asyncio

    from app.covers import (
        is_isbn_cover_url,
        isbn_likely_english,
        normalize_isbn13,
        openlibrary_cover_url,
    )

    if not book:
        return None

    async def _ok(url: str | None) -> bool:
        if not url:
            return False
        if not verify:
            return True
        return await asyncio.to_thread(cover_url_reachable, url)

    title = str(book.get("title") or "").strip() or None
    author = str(book.get("author") or "").strip() or None
    raw_isbn = str(book.get("isbn13") or book.get("isbn") or "").strip() or None
    isbn = normalize_isbn13(raw_isbn)

    existing = (book.get("cover_url") or "").strip()
    if existing.startswith("http://") or existing.startswith("https://"):
        stale_non_english_isbn = (
            is_isbn_cover_url(existing) and isbn_likely_english(raw_isbn) is False
        )
        stale_bad_isbn = is_isbn_cover_url(existing) and isbn is None and bool(raw_isbn)
        # Catalog subjects sometimes flag translated editions even when cover_url
        # is a cover_i (not ISBN) — e.g. Italian Broker art with Spanish subjects.
        genres_l = str(book.get("genres") or book.get("subjects") or "").casefold()
        stale_translated_subjects = any(
            marker in genres_l
            for marker in (
                "spanish language materials",
                "italian language",
                "german language",
                "french language",
                "estadounidenses",
                "novela",
            )
        )
        if stale_non_english_isbn or stale_bad_isbn or stale_translated_subjects:
            book["cover_url"] = None
        elif await _ok(existing):
            return existing
        else:
            # Stale / 404 URL — clear and look up a real cover.
            book["cover_url"] = None

    if not verify:
        # Offline: derive from trusted keys only (no search / no non-English ISBN).
        derived = openlibrary_cover_url(
            cover_id=book.get("cover_id") or book.get("cover_i"),
            olid=book.get("cover_olid") or book.get("olid") or book.get("edition_olid")
            or book.get("cover_edition_key"),
            isbn13=isbn if isbn_likely_english(isbn) is True else None,
        )
        if derived:
            if persist:
                await _persist_cover(store, book, cover_url=derived)
            else:
                book["cover_url"] = derived
        return derived

    # 1) Title/author search with English preference + wrong-title rejection.
    looked = await asyncio.to_thread(
        lookup_openlibrary_cover_keys,
        title=title,
        author=author,
        isbn13=isbn,
    )
    url = (looked.get("cover_url") or "").strip() or None
    if url and await _ok(url):
        if persist:
            await _persist_cover(
                store,
                book,
                cover_url=url,
                cover_olid=looked.get("cover_olid"),
            )
        else:
            book["cover_url"] = url
        return url

    # 2) Local cover_id / edition OLID (not ISBN).
    derived = openlibrary_cover_url(
        cover_id=book.get("cover_id") or book.get("cover_i"),
        olid=book.get("cover_olid") or book.get("olid") or book.get("edition_olid")
        or book.get("cover_edition_key"),
    )
    if derived and await _ok(derived):
        if persist:
            await _persist_cover(store, book, cover_url=derived)
        else:
            book["cover_url"] = derived
        return derived

    # 3) English-registration ISBN only — never pin German/etc. covers.
    if isbn and isbn_likely_english(isbn) is True:
        isbn_url = openlibrary_cover_url(isbn13=isbn)
        if isbn_url and await _ok(isbn_url):
            if persist:
                await _persist_cover(store, book, cover_url=isbn_url)
            else:
                book["cover_url"] = isbn_url
            return isbn_url

    return None


async def resolve_user_book_row(
    store: Store,
    phone: str,
    title: str,
) -> dict[str, Any] | None:
    """Match a want row first, then read — for opening a card by title."""
    from app.list_match_utils import title_matches_query

    q = (title or "").strip()
    if not q:
        return None
    want = await store.find_want_list_row(phone, q)
    if want:
        return want
    for row in await store.get_read_list(phone):
        if title_matches_query(q, row.get("title") or ""):
            return row
    return None


# Cover enrichment budgets for Telegram cards.
# Give OL enough time for a good English cover; show a progress ping if slow.
_COVER_PROGRESS_AFTER_S = 1.5
_COVER_ENRICH_BUDGET_S = 22.0
_COVER_STATUS_COPY = "Looking for the right match in our catalog…"


def shelf_row_needs_cover_enrich(row: dict[str, Any]) -> bool:
    """True when reopen should try catalog cover lookup (My books open, etc.)."""
    url = (row.get("cover_url") or "").strip()
    if url.startswith("http://") or url.startswith("https://"):
        return False
    # Custom-only rows have no stable catalog id; ingest path handles those.
    book_id = row.get("id")
    if book_id is None:
        return False
    try:
        return int(book_id) > 0
    except (TypeError, ValueError):
        return False


async def build_user_book_card(
    store: Store,
    phone: str,
    row: dict[str, Any],
    *,
    enrich_cover: bool = False,
    progress_chat_id: int | str | None = None,
) -> BookCard:
    """Merge catalog fields + friend whispers into a sendable card.

    Cover policy:
    - **My books / reopen** (``enrich_cover=False``): use a *stored* ``cover_url``
      only. No Open Library call. Missing cover → text placeholder.
    - **Ingest / first card** (``enrich_cover=True``): look up + persist a cover.
      If slow, optionally ping ``progress_chat_id`` with status copy; if still
      missing after the budget, send the text card with placeholder.
    """
    import asyncio

    from app.telegram_client import send_message

    merged = dict(row)
    book_id = merged.get("id")
    trusted_cover: str | None = None
    if book_id is not None:
        full = await store.get_book_by_id(
            int(book_id),
            phone=phone,
            prefer_title=str(merged.get("title") or "") or None,
        )
        if full:
            for key in (
                "author",
                "isbn13",
                "description",
                "genres",
                "subjects",
                "llm_pitch_snippet",
                "cover_url",
                "cover_olid",
                "ol_work_key",
            ):
                if full.get(key) and not merged.get(key):
                    merged[key] = full[key]
            if full.get("title"):
                merged["title"] = full["title"]

            stored = (full.get("cover_url") or merged.get("cover_url") or "").strip()
            if stored.startswith("http://") or stored.startswith("https://"):
                trusted_cover = stored

            if enrich_cover:
                cover_task = asyncio.create_task(
                    ensure_catalog_cover(store, full, persist=True)
                )
                cover: str | None = None
                try:
                    done, _pending = await asyncio.wait(
                        {cover_task}, timeout=_COVER_PROGRESS_AFTER_S
                    )
                    if done:
                        cover = cover_task.result()
                    else:
                        if progress_chat_id is not None:
                            try:
                                await send_message(
                                    int(progress_chat_id),
                                    _COVER_STATUS_COPY,
                                )
                            except Exception:
                                pass
                        remaining = max(
                            0.5, _COVER_ENRICH_BUDGET_S - _COVER_PROGRESS_AFTER_S
                        )
                        done2, _ = await asyncio.wait(
                            {cover_task}, timeout=remaining
                        )
                        if done2:
                            cover = cover_task.result()
                        else:
                            cover_task.cancel()
                            try:
                                await cover_task
                            except (asyncio.CancelledError, Exception):
                                pass
                            cover = trusted_cover
                except Exception:
                    cover_task.cancel()
                    cover = trusted_cover
                if cover:
                    trusted_cover = cover
                    merged["cover_url"] = cover
    friends = await get_friend_whispers_for_book(
        store,
        phone,
        book_id=int(book_id) if book_id is not None else None,
        title=str(merged.get("title") or "").strip() or None,
    )
    from app.book_card_actions import resolve_card_list_status

    display_status = await resolve_card_list_status(store, phone, merged)
    return build_book_card(
        merged,
        friends=friends,
        cover_url=trusted_cover,
        derive_cover=False,
        status=display_status,
    )


async def open_card_for_title(
    store: Store,
    phone: str,
    title: str,
    *,
    progress_chat_id: int | str | None = None,
    enrich_cover: bool = False,
) -> BookCard | None:
    row = await resolve_user_book_row(store, phone, title)
    if not row:
        return None
    return await build_user_book_card(
        store,
        phone,
        row,
        enrich_cover=enrich_cover,
        progress_chat_id=progress_chat_id if enrich_cover else None,
    )


def open_card_keyboard_for_row(row: dict[str, Any]) -> dict[str, Any]:
    return open_card_offer_keyboard(ref_from_row(row))


def open_card_keyboard_for_book_id(book_id: int) -> dict[str, Any]:
    return open_card_offer_keyboard(BookCardRef(kind="id", book_id=int(book_id)))


async def resolve_card_ref(
    store: Store,
    phone: str,
    ref: BookCardRef,
) -> dict[str, Any] | None:
    """Resolve a callback ref back to a list row (catalog id or custom hash)."""
    if ref.kind == "id" and ref.book_id is not None:
        if await store.is_on_want_list(phone, ref.book_id):
            for row in await store.get_want_list(phone):
                if row.get("id") == ref.book_id:
                    return row
        if await store.is_on_read_list(phone, ref.book_id):
            for row in await store.get_read_list(phone):
                if row.get("id") == ref.book_id:
                    return row
        # Not on a list yet — still allow catalog identity card.
        book = await store.get_book_by_id(ref.book_id)
        if book:
            book = dict(book)
            book.setdefault("want_note", None)
            book["added_at"] = book.get("added_at")  # unknown status
            return book
        return None

    if ref.kind == "custom" and ref.custom_key:
        from app.book_card import custom_card_key

        for row in await store.get_want_list(phone):
            if row.get("id") is not None:
                continue
            if custom_card_key(str(row.get("title") or ""), row.get("author")) == ref.custom_key:
                return row
        for row in await store.get_read_list(phone):
            if row.get("id") is not None:
                continue
            if custom_card_key(str(row.get("title") or ""), row.get("author")) == ref.custom_key:
                return row
    return None
