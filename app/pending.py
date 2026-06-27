"""Multi-turn pending state (e.g. author disambiguation while logging a read)."""

from __future__ import annotations

from typing import Any

from app.store import Store

PENDING_LOG_READ_KEY = "pending_log_read"

# If the user says these, they are starting a new request — drop pending state.
NEW_TURN_SIGNALS = (
    "recommend",
    "list my",
    "want list",
    "help",
    "finished ",
    "i read",
    "i have read",
    "also read",
    "add first",
    "add second",
)


async def get_pending_log_read(store: Store, phone: str) -> dict[str, Any] | None:
    user = await store.get_or_create_user(phone)
    pending = user.get("profile_json", {}).get(PENDING_LOG_READ_KEY)
    return pending if isinstance(pending, dict) and pending.get("title") else None


async def set_pending_log_read(
    store: Store,
    phone: str,
    title: str,
    matches: list[dict[str, Any]],
) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    seen: set[tuple[str, str]] = set()
    candidates: list[dict[str, Any]] = []
    for book in matches:
        key = (book["title"], book["author"])
        if key in seen:
            continue
        seen.add(key)
        candidates.append(
            {"id": book["id"], "title": book["title"], "author": book["author"]}
        )
    profile[PENDING_LOG_READ_KEY] = {"title": title, "candidates": candidates}
    await store.update_profile(phone, profile)


async def clear_pending_log_read(store: Store, phone: str) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    if PENDING_LOG_READ_KEY in profile:
        del profile[PENDING_LOG_READ_KEY]
        await store.update_profile(phone, profile)


def _looks_like_new_topic(user_msg: str) -> bool:
    lower = user_msg.lower()
    return any(s in lower for s in NEW_TURN_SIGNALS)


def resolve_pending_author_reply(
    user_msg: str,
    pending: dict[str, Any],
) -> dict[str, Any] | None:
    """
    User is answering “Which author?” after we asked to disambiguate a title.
    Returns entities for log_read, or None if this message isn't the answer.
    """
    text = user_msg.strip()
    if not text or _looks_like_new_topic(text):
        return None

    title = pending.get("title")
    if not title:
        return None

    candidates: list[dict[str, Any]] = list(pending.get("candidates") or [])
    lower = text.lower()

    for candidate in candidates:
        author = candidate.get("author") or ""
        author_lower = author.lower()
        if author_lower and (author_lower in lower or lower in author_lower):
            out: dict[str, Any] = {"title": title, "author": author}
            if candidate.get("id") is not None:
                out["book_id"] = int(candidate["id"])
            return out

    # Short reply that is plausibly just an author name (e.g. "Yuval Noah Harari")
    if len(text) <= 80 and len(text.split()) <= 8:
        return {"title": title, "author": text}

    return None


PENDING_UNCERTAIN_WANTS_KEY = "pending_uncertain_wants"


async def get_pending_uncertain_wants(store: Store, phone: str) -> list[dict[str, Any]]:
    user = await store.get_or_create_user(phone)
    raw = user.get("profile_json", {}).get(PENDING_UNCERTAIN_WANTS_KEY)
    if not isinstance(raw, list):
        return []
    return [row for row in raw if isinstance(row, dict) and row.get("fragment")]


async def merge_pending_uncertain_wants(
    store: Store,
    phone: str,
    entries: list[dict[str, Any]],
) -> None:
    if not entries:
        return
    existing = await get_pending_uncertain_wants(store, phone)
    seen = {str(row.get("fragment", "")).lower() for row in existing}
    merged = list(existing)
    for row in entries:
        fragment = str(row.get("fragment") or "").strip()
        if not fragment:
            continue
        key = fragment.lower()
        if key in seen:
            continue
        seen.add(key)
        merged.append(
            {
                "fragment": fragment,
                "want_note": row.get("want_note") or row.get("read_note"),
            }
        )
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    profile[PENDING_UNCERTAIN_WANTS_KEY] = merged
    await store.update_profile(phone, profile)


async def remove_pending_uncertain_wants(
    store: Store,
    phone: str,
    fragments: list[str],
) -> None:
    if not fragments:
        return
    pending = await get_pending_uncertain_wants(store, phone)
    if not pending:
        return
    remove_keys = {f.lower() for f in fragments if f}
    kept = [
        row
        for row in pending
        if str(row.get("fragment", "")).lower() not in remove_keys
    ]
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    if kept:
        profile[PENDING_UNCERTAIN_WANTS_KEY] = kept
    else:
        profile.pop(PENDING_UNCERTAIN_WANTS_KEY, None)
    await store.update_profile(phone, profile)


def resolve_pending_uncertain_want_reply(
    user_msg: str,
    pending: list[dict[str, Any]],
) -> list[dict[str, Any]] | None:
    """
    User confirms a title we skipped during import (e.g. reply *add Hyperion*).
    Returns matched pending rows to add, or None.
    """
    from app.intent_utils import looks_like_add_want_request
    from app.list_match_utils import normalize_title_key, title_matches_query
    from app.want_list_log import extract_want_titles_from_message

    text = (user_msg or "").strip()
    if not text or not pending:
        return None
    if _looks_like_new_topic(text):
        return None
    from app.onboarding import looks_like_paste_import

    if looks_like_paste_import(text):
        return None

    lower = text.lower()
    confirm_all = lower in {"yes", "yeah", "yep", "yes please", "add it", "add them"}
    titles = extract_want_titles_from_message(text) if looks_like_add_want_request(text) else []

    if not titles and confirm_all and len(pending) == 1:
        return [pending[0]]

    if not titles:
        msg_key = normalize_title_key(text)
        if msg_key:
            matched = [
                row
                for row in pending
                if title_matches_query(text, str(row.get("fragment") or ""))
            ]
            if matched:
                return matched
        return None

    matched_rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for title in titles:
        for row in pending:
            fragment = str(row.get("fragment") or "")
            if not fragment:
                continue
            key = fragment.lower()
            if key in seen:
                continue
            if title_matches_query(title, fragment):
                matched_rows.append(row)
                seen.add(key)
                break
    return matched_rows or None
