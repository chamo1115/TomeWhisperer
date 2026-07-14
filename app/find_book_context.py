"""Session memory for find_book — ordinal hints after recommendations."""

from __future__ import annotations

from typing import Any

from app.acquisition_links import BookAcquisitionTarget

SESSION_KEY = "find_book_session"


def _empty_session() -> dict[str, Any]:
    return {
        "rec_book_ids": [],
        "rec_pick_books": [],
        "found_ordinals": [],
        "last_title": None,
        "focus_book_id": None,
        "focus_title": None,
        "discuss_thread_active": False,
    }


async def load_find_book_session(store: Any, phone: str) -> dict[str, Any]:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    session = profile.get(SESSION_KEY)
    if not isinstance(session, dict):
        return _empty_session()
    return {
        "rec_book_ids": list(session.get("rec_book_ids") or []),
        "rec_pick_books": list(session.get("rec_pick_books") or []),
        "found_ordinals": list(session.get("found_ordinals") or []),
        "last_title": session.get("last_title"),
        "focus_book_id": session.get("focus_book_id"),
        "focus_title": session.get("focus_title"),
        "discuss_thread_active": bool(session.get("discuss_thread_active")),
    }


async def _save_session(store: Any, phone: str, session: dict[str, Any]) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    profile[SESSION_KEY] = session
    await store.update_profile(phone, profile)


async def record_recommendation_session(store: Any, phone: str, book_ids: list[int]) -> None:
    """Track the active rec pick list; reset link lookups only when picks change."""
    ids = [int(b) for b in book_ids if b is not None and int(b) > 0]
    if not ids:
        return
    session = await load_find_book_session(store, phone)
    if session.get("rec_book_ids") == ids:
        return
    await _save_session(
        store,
        phone,
        {
            "rec_book_ids": ids,
            "rec_pick_books": [],
            "found_ordinals": [],
            "last_title": None,
            "focus_book_id": None,
            "focus_title": None,
            "discuss_thread_active": False,
        },
    )


def extract_numbered_backlog_picks_from_text(cleaned: str) -> list[dict[str, Any]]:
    """Parse `1. *Title* by Author` lines from a streamed backlog reply."""
    import re

    picks: list[dict[str, Any]] = []
    pat = re.compile(
        r"^\s*(\d+)\.\s+\*{1,2}([^*\n]+?)\*{1,2}(?:\s+by\s+([^\n]+))?",
        re.M,
    )
    for m in pat.finditer(cleaned):
        title = m.group(2).strip()
        if not title:
            continue
        author = (m.group(3) or "").strip() or None
        picks.append(
            {
                "key": f"numbered:{m.group(1)}",
                "title": title,
                "author": author,
                "book_id": None,
            }
        )
    return picks


def reconcile_backlog_stream_picks(
    cleaned: str,
    candidate_dicts: list[dict[str, Any]],
    parsed: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Keep streamed backlog picks aligned with numbered picks shown to the user.
    Falls back to numbered-line extraction when title matching is partial.
    """
    from app.list_match_utils import title_matches_query

    extracted = extract_numbered_backlog_picks_from_text(cleaned)
    if not extracted:
        return parsed or candidate_dicts

    if len(parsed) >= len(extracted):
        return parsed

    by_title = {(c.get("title") or "").strip().lower(): c for c in candidate_dicts}
    merged: list[dict[str, Any]] = []
    for row in extracted:
        title = (row.get("title") or "").strip()
        cand = by_title.get(title.lower())
        if cand is None:
            for c in candidate_dicts:
                if title_matches_query(title, c.get("title") or ""):
                    cand = c
                    break
        merged.append(dict(cand) if cand else row)
    return merged if merged else parsed


def _neutralize_cross_title_metaphors(note: str) -> str:
    """
    Friend whispers often say 'Martian energy' as a vibe — when that lands on the want
    note / last-rec description, discuss models treat it as a finished read. Neutralize.
    """
    import re

    text = note.strip()
    if not text:
        return text
    if re.search(r"(?i)\bmartian\s+energy\b", text):
        text = re.sub(
            r"(?i)\b(?:very\s+)?martian\s+energy\b",
            "hard-SF problem-solving energy",
            text,
        )
        text += (
            " [Vibe metaphor only — does NOT mean the user finished *The Martian* "
            "unless that title is in their finished-read list.]"
        )
    return text


def _backlog_pick_description(note: str, blurb: str) -> str:
    note = _neutralize_cross_title_metaphors(note.strip())
    blurb = blurb.strip()
    if note and blurb:
        return f"Your note: {note}\n\nCatalog: {blurb[:650]}"
    if note:
        return f"Your note: {note}"
    if blurb:
        return blurb[:650]
    return "Saved on your want list."


def backlog_picks_to_discuss_books(picks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize backlog picks (catalog or custom) for discuss prompts."""
    books: list[dict[str, Any]] = []
    for i, pick in enumerate(picks, 1):
        book_id = pick.get("book_id")
        synthetic_id = int(book_id) if book_id is not None else -i
        note = (pick.get("want_note") or "").strip()
        blurb = (pick.get("catalog_blurb") or "").strip()
        description = _backlog_pick_description(note, blurb)
        books.append(
            {
                "id": synthetic_id,
                "title": pick.get("title") or "Unknown",
                "author": pick.get("author") or "Unknown",
                "description": description,
                "genres": "",
            }
        )
    return books


async def record_backlog_recommendation_session(
    store: Any,
    phone: str,
    picks: list[dict[str, Any]],
) -> None:
    """Track backlog rec picks (including custom want-list titles) for discuss/find_book."""
    if not picks:
        return
    books = backlog_picks_to_discuss_books(picks)
    catalog_ids = [int(b["id"]) for b in books if b["id"] > 0]
    await _save_session(
        store,
        phone,
        {
            "rec_book_ids": catalog_ids,
            "rec_pick_books": books,
            "found_ordinals": [],
            "last_title": None,
            "focus_book_id": None,
            "focus_title": None,
            "discuss_thread_active": False,
        },
    )


async def get_last_recommendation_books(store: Any, phone: str) -> list[dict[str, Any]]:
    """Most recent recommendation picks — catalog or backlog session."""
    session = await load_find_book_session(store, phone)
    pick_books = session.get("rec_pick_books") or []
    if pick_books:
        return list(pick_books)
    last_ids = await store.get_last_recommendations(phone)
    if last_ids:
        return await store.get_books_by_ids(last_ids)
    return []


async def pause_discuss_thread(store: Any, phone: str) -> None:
    """User chose a non-discuss action — keep focus for pronouns, stop discuss hijacking."""
    session = await load_find_book_session(store, phone)
    if not session.get("discuss_thread_active"):
        return
    session["discuss_thread_active"] = False
    await _save_session(store, phone, session)


async def set_list_discuss_focus(
    store: Any,
    phone: str,
    *,
    title: str,
    book_id: int | None = None,
) -> None:
    """Remember a saved list title for follow-up memory discuss (it/this/that)."""
    session = await load_find_book_session(store, phone)
    clean_title = (title or "").strip()
    if not clean_title:
        return
    if book_id is not None and int(book_id) > 0:
        session["focus_book_id"] = int(book_id)
    else:
        session.pop("focus_book_id", None)
    session["focus_title"] = clean_title
    session["discuss_thread_active"] = True
    await _save_session(store, phone, session)


async def record_find_book(
    store: Any,
    phone: str,
    target: BookAcquisitionTarget,
    *,
    from_ordinal: int | None,
    rec_book_ids: list[int],
) -> None:
    session = await load_find_book_session(store, phone)
    current_rec = [int(b) for b in session.get("rec_book_ids") or []]
    incoming_rec = [int(b) for b in rec_book_ids if b is not None]
    pick_books = list(session.get("rec_pick_books") or [])

    if incoming_rec and incoming_rec != current_rec and not pick_books:
        session["rec_book_ids"] = incoming_rec
        session["found_ordinals"] = []
        session["last_title"] = None

    found = list(session.get("found_ordinals") or [])
    if from_ordinal is not None and from_ordinal not in found:
        found.append(from_ordinal)
        found.sort()

    session["found_ordinals"] = found
    session["last_title"] = target.title
    if target.book_id is not None:
        session["focus_book_id"] = int(target.book_id)
        session["focus_title"] = (target.title or "").strip() or None
    if incoming_rec and not pick_books:
        session["rec_book_ids"] = incoming_rec
    if pick_books:
        session["rec_pick_books"] = pick_books
    session["discuss_thread_active"] = False
    await _save_session(store, phone, session)


async def recommendation_find_book_footer_extras(
    store: Any,
    phone: str,
    *,
    pick_count: int,
) -> list[str]:
    """Suggest the next ordinal after the user already looked up links for a prior pick."""
    if pick_count < 2:
        return []
    session = await load_find_book_session(store, phone)
    found = session.get("found_ordinals") or []
    if not found:
        return []
    last_found = max(int(o) for o in found)
    next_ord = last_found + 1
    if next_ord > pick_count or next_ord in found:
        return []
    return [f"Got links for #{last_found}? Say help me find #{next_ord} for the next pick."]


def parse_discuss_pick_ordinal(user_msg: str) -> int | None:
    """Pick #N / book 3 / first pick — for discuss focus memory."""
    import re

    msg = user_msg.lower()
    for pat in (
        r"\bpick\s+#?\s*(\d)\b",
        r"\bbook\s+#?\s*(\d)\b",
        r"\brecommendation\s+#?\s*(\d)\b",
        r"\bnumber\s+(\d)\b",
        r"\babout\s+#(\d)\b",
        r"(?<!\w)#(\d)\b",
    ):
        m = re.search(pat, msg)
        if m:
            return int(m.group(1))

    if re.search(
        r"\b(?:tell me more about|more about|about|what about|discuss)\b",
        msg,
    ):
        for word, num in (("first", 1), ("second", 2), ("third", 3)):
            if re.search(rf"\b{word}\b", msg):
                return num

    m = re.search(r"\b(?:the )?(first|second|third)\s+(?:one|pick|book)\b", msg)
    if m:
        return {"first": 1, "second": 2, "third": 3}[m.group(1)]

    return None


async def _last_rec_book_ids(store: Any, phone: str) -> list[int]:
    last_ids = await store.get_last_recommendations(phone)
    if last_ids:
        return [int(b) for b in last_ids]
    session = await load_find_book_session(store, phone)
    return [int(b) for b in session.get("rec_book_ids") or []]


async def _set_focus_book(
    store: Any,
    phone: str,
    book: dict[str, Any],
) -> None:
    session = await load_find_book_session(store, phone)
    title = (book.get("title") or "").strip() or None
    book_id = book.get("id")
    if book_id is not None and int(book_id) > 0:
        session["focus_book_id"] = int(book_id)
        session["focus_title"] = title
    else:
        session.pop("focus_book_id", None)
        session["focus_title"] = title
    session["discuss_thread_active"] = True
    await _save_session(store, phone, session)


async def record_discuss_focus(
    store: Any,
    phone: str,
    books: list[dict[str, Any]],
    user_msg: str,
) -> None:
    """Remember which recommended title the user is discussing (for pronoun find_book)."""
    from app.book_match import pick_best_match
    from app.discuss_utils import extract_named_book_for_search

    ordinal = parse_discuss_pick_ordinal(user_msg)
    if ordinal is not None and books:
        if len(books) == 1:
            await _set_focus_book(store, phone, books[0])
            return
        idx = ordinal - 1
        if 0 <= idx < len(books):
            await _set_focus_book(store, phone, books[idx])
            return

    if not books:
        return

    matched: dict[str, Any] | None = None
    lower_msg = user_msg.lower()
    for book in books:
        title = (book.get("title") or "").strip()
        if title and title.lower() in lower_msg:
            matched = book
            break

    if matched is None:
        topic = extract_named_book_for_search(user_msg)
        if topic:
            matched = pick_best_match(topic, books)

    if matched is None:
        import re

        m = re.search(r"\bwhat about\s+(.+?)\s+makes?\b", user_msg, re.I)
        if m:
            topic = m.group(1).strip(" .,:;\"'*")
            if topic:
                matched = pick_best_match(topic, books)

    if matched is None:
        from app.list_match_utils import title_matches_query

        for book in books:
            title = (book.get("title") or "").strip()
            if title and title_matches_query(user_msg, title):
                matched = book
                break

    if matched is None:
        return

    await _set_focus_book(store, phone, matched)


async def resolve_conversation_focus_target(
    store: Any,
    phone: str,
) -> BookAcquisitionTarget | None:
    """Resolve find_book pronouns to the last discussed recommended title."""
    from app.acquisition_links import target_from_book_dict

    session = await load_find_book_session(store, phone)
    focus_id = session.get("focus_book_id")
    if focus_id is not None:
        book = await store.get_book_by_id(int(focus_id))
        if book:
            return target_from_book_dict(book, in_catalog=True)

    focus_title = (session.get("focus_title") or "").strip()
    if not focus_title:
        return None

    rec_ids = [int(b) for b in session.get("rec_book_ids") or []]
    if rec_ids:
        books = await store.get_books_by_ids(rec_ids)
        from app.list_match_utils import title_matches_query

        for book in books:
            if title_matches_query(focus_title, book.get("title") or ""):
                return target_from_book_dict(book, in_catalog=True)

    matches = await store.search_books_by_title_author(focus_title, None, limit=8)
    if matches:
        from app.book_match import pick_best_match

        best = pick_best_match(focus_title, matches)
        if best:
            return target_from_book_dict(best, in_catalog=True)

    return None
