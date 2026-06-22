"""Session memory for find_book — ordinal hints after recommendations."""

from __future__ import annotations

from typing import Any

from app.acquisition_links import BookAcquisitionTarget

SESSION_KEY = "find_book_session"


def _empty_session() -> dict[str, Any]:
    return {
        "rec_book_ids": [],
        "found_ordinals": [],
        "last_title": None,
        "focus_book_id": None,
        "focus_title": None,
    }


async def load_find_book_session(store: Any, phone: str) -> dict[str, Any]:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    session = profile.get(SESSION_KEY)
    if not isinstance(session, dict):
        return _empty_session()
    return {
        "rec_book_ids": list(session.get("rec_book_ids") or []),
        "found_ordinals": list(session.get("found_ordinals") or []),
        "last_title": session.get("last_title"),
        "focus_book_id": session.get("focus_book_id"),
        "focus_title": session.get("focus_title"),
    }


async def _save_session(store: Any, phone: str, session: dict[str, Any]) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    profile[SESSION_KEY] = session
    await store.update_profile(phone, profile)


async def record_recommendation_session(store: Any, phone: str, book_ids: list[int]) -> None:
    """Track the active rec pick list; reset link lookups only when picks change."""
    ids = [int(b) for b in book_ids if b is not None]
    session = await load_find_book_session(store, phone)
    if ids and session.get("rec_book_ids") == ids:
        return
    await _save_session(
        store,
        phone,
        {
            "rec_book_ids": ids,
            "found_ordinals": [],
            "last_title": None,
            "focus_book_id": None,
            "focus_title": None,
        },
    )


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

    if incoming_rec and incoming_rec != current_rec:
        session = {
            "rec_book_ids": incoming_rec,
            "found_ordinals": [],
            "last_title": None,
            "focus_book_id": session.get("focus_book_id"),
            "focus_title": session.get("focus_title"),
        }

    found = list(session.get("found_ordinals") or [])
    if from_ordinal is not None and from_ordinal not in found:
        found.append(from_ordinal)
        found.sort()

    session["found_ordinals"] = found
    session["last_title"] = target.title
    if target.book_id is not None:
        session["focus_book_id"] = int(target.book_id)
        session["focus_title"] = (target.title or "").strip() or None
    if incoming_rec:
        session["rec_book_ids"] = incoming_rec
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
    if book.get("id") is None:
        return
    session = await load_find_book_session(store, phone)
    session["focus_book_id"] = int(book["id"])
    session["focus_title"] = (book.get("title") or "").strip() or None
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
    if ordinal is not None:
        last_ids = await _last_rec_book_ids(store, phone)
        idx = ordinal - 1
        if last_ids and 0 <= idx < len(last_ids):
            book = await store.get_book_by_id(int(last_ids[idx]))
            if book:
                await _set_focus_book(store, phone, book)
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

    if matched is None or matched.get("id") is None:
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
