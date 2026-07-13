"""Whisper routing heuristics and multi-source book resolution (M1.696)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal

from app.book_match import pick_best_match
from app.book_whispers import WhisperSource
from app.store import Store

_WHISPER_TO_FRIEND_RE = re.compile(
    r"(?:^|\b)(?:whisper|send)\s+(.+?)\s+to\s+(?:a\s+)?friend\b",
    re.I | re.DOTALL,
)
_WHISPER_LIST_ORDINAL_RE = re.compile(
    r"(?:^|\b)(?:whisper|send)\s+(.+?)\s+from\s+(?:my\s+)?(?:want|to-?read|read)\s+list\b",
    re.I | re.DOTALL,
)
_WANT_LIST_ORDINAL_RE = re.compile(
    r"\bfrom\s+my\s+(?:want|to-?read)\s+list\b",
    re.I,
)
_READ_LIST_ORDINAL_RE = re.compile(
    r"\bfrom\s+(?:my\s+)?read\s+list\b",
    re.I,
)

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

_FOCUS_FRAGMENTS = frozenset({"this", "that", "it"})
_AMBIGUOUS_FRAGMENTS = frozenset(
    {"a book", "one", "something", "anything", "some book", "book"}
)

from app.list_display import LAST_LIST_KIND_KEY, LIST_PAGE_SIZE

_MAX_LIST_ORDINAL = LIST_PAGE_SIZE

ListOrdinalKind = Literal["want", "read"]


def _valid_list_ordinal(n: int) -> int | None:
    return n if 1 <= n <= _MAX_LIST_ORDINAL else None


@dataclass
class WhisperTarget:
    book_id: int | None
    custom_title: str | None
    custom_author: str | None
    source: WhisperSource
    display_title: str
    display_author: str | None = None

    def to_pending_payload(self) -> dict[str, Any]:
        return {
            "book_id": self.book_id,
            "custom_title": self.custom_title,
            "custom_author": self.custom_author,
            "source": self.source,
            "display_title": self.display_title,
            "display_author": self.display_author,
        }


def normalize_whisper_message(user_msg: str) -> str:
    """Fix common typos so whisper routing still works (e.g. freiend → friend)."""
    msg = user_msg.strip()
    msg = re.sub(
        r"\bto\s+(?:a\s+)?(?:freiend|freind|frend|firend|fried|frind)\b",
        "to a friend",
        msg,
        flags=re.I,
    )
    return msg


def looks_like_whisper_request(user_msg: str) -> bool:
    msg = normalize_whisper_message(user_msg)
    if not msg:
        return False
    if _WHISPER_TO_FRIEND_RE.search(msg):
        return True
    return _WHISPER_LIST_ORDINAL_RE.search(msg) is not None


def extract_whisper_target_fragment(user_msg: str) -> str | None:
    msg = normalize_whisper_message(user_msg)
    m = _WHISPER_TO_FRIEND_RE.search(msg)
    if m:
        return m.group(1).strip()
    m = _WHISPER_LIST_ORDINAL_RE.search(msg)
    if m:
        return m.group(1).strip()
    return None


def parse_whisper_ordinal(fragment: str) -> int | None:
    s = fragment.strip().lower().strip("'\"")
    s = re.sub(r"^the\s+", "", s)
    s = re.sub(r"^#", "", s)
    m = re.match(r"^number\s+(\d+)\s*$", s)
    if m:
        return _valid_list_ordinal(int(m.group(1)))
    m = re.match(
        r"^(first|second|third|fourth|1st|2nd|3rd|4th|\d+)\s*(?:one|pick|book)?\s*$",
        s,
    )
    if not m:
        m = re.match(r"^#\s*(\d+)\s*$", fragment.strip())
        if m:
            return _valid_list_ordinal(int(m.group(1)))
        return None
    token = m.group(1)
    if token.isdigit():
        return _valid_list_ordinal(int(token))
    return _ORDINAL_WORDS.get(token)


def _strip_list_ordinal_suffix(fragment: str) -> str:
    s = fragment.strip()
    s = re.sub(r"\s+from\s+my\s+(?:want|to-?read)\s+list\s*$", "", s, flags=re.I)
    s = re.sub(r"\s+from\s+(?:my\s+)?read\s+list\s*$", "", s, flags=re.I)
    return s.strip()


def parse_whisper_list_ordinal(user_msg: str) -> tuple[ListOrdinalKind, int] | None:
    """Parse `whisper #2 from my want list` / `… from read list …`."""
    msg = normalize_whisper_message(user_msg)
    list_kind: ListOrdinalKind | None = None
    if _WANT_LIST_ORDINAL_RE.search(msg):
        list_kind = "want"
    elif _READ_LIST_ORDINAL_RE.search(msg):
        list_kind = "read"
    if list_kind is None:
        return None

    fragment = _strip_list_ordinal_suffix(extract_whisper_target_fragment(msg) or "")
    ordinal = parse_whisper_ordinal(fragment)
    if ordinal is None:
        m = re.search(r"#\s*(\d+)", fragment)
        if m:
            ordinal = _valid_list_ordinal(int(m.group(1)))
    if ordinal is None:
        return None
    return list_kind, ordinal


def is_whisper_ambiguous_request(user_msg: str) -> bool:
    fragment = extract_whisper_target_fragment(user_msg)
    if not fragment:
        return False
    return fragment.lower().strip() in _AMBIGUOUS_FRAGMENTS


def whisper_clarifier_reply() -> str:
    return (
        "Which book? Name a title — e.g. *whisper Dune to a friend* — "
        "say *whisper second to a friend* from your last picks, "
        "or *whisper #2 from my read list* / *whisper #2 from my want list* "
        "after you've listed your books."
    )


def whisper_unresolved_reply() -> str:
    return (
        "I couldn't tell which book you mean — try *whisper Title by Author to a friend*, "
        "a title from your lists, *whisper #2 from my read list*, "
        "*whisper this to a friend* after discussing a book, "
        "or *whisper second to a friend* from your last picks."
    )


def whisper_sender_display_name(user: dict[str, Any], phone: str) -> str:
    profile = user.get("profile_json") or {}
    for key in ("telegram_first_name", "display_name", "name"):
        name = str(profile.get(key) or "").strip()
        if name:
            return name
    if phone.startswith("tg:"):
        return "A friend"
    return phone


def _truncate_whisper_note(note: str, *, max_words: int = 28) -> str:
    text = (note or "").strip()
    if not text:
        return text
    words = text.split()
    if len(words) <= max_words:
        return text
    return " ".join(words[:max_words]).rstrip() + "…"


def format_whisper_book_ref(title: str, author: str | None = None) -> str:
    """Bold book reference for sender-facing Telegram copy."""
    book = (title or "").strip() or "this book"
    author_name = (author or "").strip()
    if author_name and author_name != "Unknown":
        return f"*{book}* by *{author_name}*"
    return f"*{book}*"


def whisper_note_saved_reply(
    *,
    display_title: str,
    note: str,
    telegram: bool,
    display_author: str | None = None,
) -> str:
    book_ref = format_whisper_book_ref(display_title, display_author)
    snippet = _truncate_whisper_note(note)
    lines = [
        f"**Whisper saved** for {book_ref}",
        "",
        "Your note:",
        f"_{snippet}_",
    ]
    if telegram:
        lines.extend(
            [
                "",
                "Tap **Choose friend** below — they'll receive the book and your note.",
            ]
        )
    else:
        lines.extend(
            [
                "",
                "_(Telegram delivery UI skipped in CLI.)_",
            ]
        )
    return "\n".join(lines)


def whisper_sender_warm_confirmation(
    *,
    friend_label: str,
    title: str,
    author: str | None = None,
) -> str:
    label = (friend_label or "your friend").strip()
    book_ref = format_whisper_book_ref(title, author)
    return (
        f"Sent {book_ref} to *{label}* — they'll see your whisper in their "
        "TomeWhisperer chat."
    )


def whisper_sender_cold_dm_confirmation(
    *,
    friend_label: str,
    title: str,
    author: str | None = None,
) -> str:
    label = (friend_label or "your friend").strip()
    book_ref = format_whisper_book_ref(title, author)
    return (
        f"*{label}* isn't on TomeWhisperer yet.\n\n"
        f"Your whisper for {book_ref} is ready. "
        f"Tap **Send to {label}** below — their chat opens with your message "
        "pre-filled. Hit Send in that chat."
    )


def whisper_sender_cold_share_confirmation(
    *,
    friend_label: str,
    title: str,
    author: str | None = None,
) -> str:
    label = (friend_label or "your friend").strip()
    book_ref = format_whisper_book_ref(title, author)
    return (
        f"*{label}* isn't on TomeWhisperer yet.\n\n"
        f"Your whisper for {book_ref} is ready. "
        "Tap **Share whisper** below to send it through Telegram."
    )


def whisper_cold_handoff_reply(*, friend_label: str) -> str:
    label = (friend_label or "your friend").strip()
    return f"Ready when you are — tap below to send your whisper to *{label}*."


def whisper_cold_dm_button_text(friend_label: str) -> str:
    """
    Short inline button label — iOS truncates long URL button text (~13 visible chars).

    Full name stays in the confirmation message (**Send to {name}**).
    """
    label = (friend_label or "friend").strip()
    if len(label) > 18:
        label = label[:15].rstrip() + "…"
    return f"DM {label}"


def _row_to_whisper_target(
    row: dict[str, Any],
    *,
    source: WhisperSource,
) -> WhisperTarget:
    book_id = row.get("id")
    title = (row.get("title") or "").strip() or "Unknown title"
    author = (row.get("author") or "").strip() or None
    if author == "Unknown":
        author = None
    if book_id is not None:
        bid = int(book_id)
        if bid > 0:
            return WhisperTarget(
                book_id=bid,
                custom_title=None,
                custom_author=None,
                source=source,
                display_title=title,
                display_author=author,
            )
    return WhisperTarget(
        book_id=None,
        custom_title=title,
        custom_author=author,
        source=source,
        display_title=title,
        display_author=author,
    )


async def _ordinal_list_target(
    store: Store,
    phone: str,
    list_kind: ListOrdinalKind,
    ordinal: int,
) -> WhisperTarget | None:
    from app.list_display import LIST_PAGE_READ_KEY, LIST_PAGE_SIZE, LIST_PAGE_WANT_KEY

    user = await store.get_or_create_user(phone)
    profile = user.get("profile_json") or {}

    if list_kind == "want":
        rows = await store.get_want_list(phone)
        page = int(profile.get(LIST_PAGE_WANT_KEY) or 1)
        source: WhisperSource = "want_list"
    else:
        rows = await store.get_read_list(phone)
        page = int(profile.get(LIST_PAGE_READ_KEY) or 1)
        source = "read_list"

    if not rows:
        return None

    max_page = max(1, (len(rows) + LIST_PAGE_SIZE - 1) // LIST_PAGE_SIZE)
    effective_page = min(max(1, page), max_page)
    start = (effective_page - 1) * LIST_PAGE_SIZE
    idx = start + ordinal - 1
    if 0 <= idx < len(rows):
        return _row_to_whisper_target(rows[idx], source=source)
    return None


async def _ordinal_from_list_context(
    store: Store,
    phone: str,
    ordinal: int,
) -> WhisperTarget | None:
    """Resolve bare `#N` / `number N` using the last list the user viewed."""
    user = await store.get_or_create_user(phone)
    profile = user.get("profile_json") or {}
    last_kind = profile.get(LAST_LIST_KIND_KEY)

    kinds: list[ListOrdinalKind] = []
    if last_kind == "read":
        kinds = ["read", "want"]
    elif last_kind == "want":
        kinds = ["want", "read"]
    else:
        kinds = ["read", "want"]

    for kind in kinds:
        target = await _ordinal_list_target(store, phone, kind, ordinal)
        if target:
            return target
    return None


async def _ordinal_last_rec_target(
    store: Store,
    phone: str,
    ordinal: int,
) -> WhisperTarget | None:
    from app.find_book_context import get_last_recommendation_books

    rec_books = await get_last_recommendation_books(store, phone)
    if rec_books:
        idx = ordinal - 1
        if 0 <= idx < len(rec_books):
            return _row_to_whisper_target(rec_books[idx], source="last_rec")

    last_ids = await store.get_last_recommendations(phone)
    if last_ids:
        idx = ordinal - 1
        if 0 <= idx < len(last_ids):
            books = await store.get_books_by_ids([last_ids[idx]])
            if books:
                return _row_to_whisper_target(books[0], source="last_rec")
    return None


async def _conversation_focus_target(
    store: Store,
    phone: str,
) -> WhisperTarget | None:
    from app.find_book_context import load_find_book_session, resolve_conversation_focus_target

    focused = await resolve_conversation_focus_target(store, phone)
    if focused:
        if focused.book_id is not None and focused.in_catalog:
            return WhisperTarget(
                book_id=int(focused.book_id),
                custom_title=None,
                custom_author=None,
                source="conversation_focus",
                display_title=focused.title,
                display_author=focused.author,
            )
        return WhisperTarget(
            book_id=None,
            custom_title=focused.title,
            custom_author=focused.author,
            source="conversation_focus",
            display_title=focused.title,
            display_author=focused.author,
        )

    session = await load_find_book_session(store, phone)
    focus_title = (session.get("focus_title") or "").strip()
    if not focus_title:
        return None

    focus_id = session.get("focus_book_id")
    if focus_id is not None and int(focus_id) > 0:
        book = await store.get_book_by_id(int(focus_id))
        if book:
            return _row_to_whisper_target(book, source="conversation_focus")

    for row in await store.get_want_list(phone):
        from app.list_match_utils import title_matches_query

        if title_matches_query(focus_title, row.get("title") or ""):
            return _row_to_whisper_target(row, source="conversation_focus")

    for row in await store.get_read_list(phone):
        from app.list_match_utils import title_matches_query

        if title_matches_query(focus_title, row.get("title") or ""):
            return _row_to_whisper_target(row, source="conversation_focus")

    return WhisperTarget(
        book_id=None,
        custom_title=focus_title,
        custom_author=None,
        source="conversation_focus",
        display_title=focus_title,
        display_author=None,
    )


async def _match_want_list(store: Store, phone: str, title: str) -> WhisperTarget | None:
    from app.list_match_utils import title_matches_query

    for item in await store.get_want_list(phone):
        if title_matches_query(title, item.get("title") or ""):
            return _row_to_whisper_target(item, source="want_list")
    return None


async def _match_read_list(store: Store, phone: str, title: str) -> WhisperTarget | None:
    from app.list_match_utils import title_matches_query

    for item in await store.get_read_list(phone):
        if title_matches_query(title, item.get("title") or ""):
            return _row_to_whisper_target(item, source="read_list")
    return None


async def _match_last_rec_titles(
    store: Store,
    phone: str,
    title: str,
    author: str | None = None,
) -> WhisperTarget | None:
    from app.list_match_utils import title_matches_query

    last_ids = await store.get_last_recommendations(phone)
    if not last_ids:
        return None
    books = await store.get_books_by_ids(last_ids)
    if not books:
        return None
    for book in books:
        if title_matches_query(title, book.get("title") or ""):
            return _row_to_whisper_target(book, source="last_rec")
    best = pick_best_match(title, author, books)
    if best:
        return _row_to_whisper_target(best, source="last_rec")
    return None


async def _match_catalog(
    store: Store,
    title: str,
    author: str | None = None,
) -> WhisperTarget | None:
    matches = await store.search_books_by_title_author(title, author, limit=8)
    if not matches:
        return None
    best = pick_best_match(title, author, matches)
    if not best:
        return None
    return _row_to_whisper_target(best, source="catalog")


async def resolve_whisper_target(
    store: Store,
    phone: str,
    user_msg: str,
    entities: dict[str, Any] | None = None,
) -> WhisperTarget | None:
    """
    Full v0 resolution (Phase 2.1 + 2.2):
    list ordinal → conversation focus → last-rec ordinal → title paths.
    """
    _ = entities
    fragment = extract_whisper_target_fragment(user_msg)
    if not fragment:
        return None

    list_ord = parse_whisper_list_ordinal(user_msg)
    if list_ord:
        kind, ordinal = list_ord
        return await _ordinal_list_target(store, phone, kind, ordinal)

    if fragment.lower().strip() in _FOCUS_FRAGMENTS:
        return await _conversation_focus_target(store, phone)

    ordinal = parse_whisper_ordinal(fragment)
    if ordinal is not None:
        from_list = await _ordinal_from_list_context(store, phone, ordinal)
        if from_list:
            return from_list
        from_last = await _ordinal_last_rec_target(store, phone, ordinal)
        if from_last:
            return from_last
        # Ordinal-shaped fragment but out of range — never treat as a literal title.
        return None

    title = fragment.strip().strip("\"'")
    if not title or title.lower() in _AMBIGUOUS_FRAGMENTS:
        return None

    from_want = await _match_want_list(store, phone, title)
    if from_want:
        return from_want

    from_read = await _match_read_list(store, phone, title)
    if from_read:
        return from_read

    from_last_rec = await _match_last_rec_titles(store, phone, title)
    if from_last_rec:
        return from_last_rec

    from_catalog = await _match_catalog(store, title)
    if from_catalog:
        return from_catalog

    from app.book_match import parse_title_author

    explicit_title, explicit_author = parse_title_author(title)
    if explicit_title and len(explicit_title) >= 2:
        if explicit_title.lower() not in _AMBIGUOUS_FRAGMENTS:
            return WhisperTarget(
                book_id=None,
                custom_title=explicit_title,
                custom_author=explicit_author,
                source="catalog",
                display_title=explicit_title,
                display_author=explicit_author,
            )

    return None
