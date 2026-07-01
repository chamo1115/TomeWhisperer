"""Heuristics and title resolution for the find_book action."""

from __future__ import annotations

import re
from typing import Any

from app.acquisition_links import BookAcquisitionTarget, target_from_book_dict
from app.book_match import pick_best_match
from app.discuss_utils import refers_to_prior_recommendation
from app.store import Store

FIND_BOOK_PHRASES = (
    "help me find",
    "help finding",
    "find book",
    "where can i find",
    "where do i find",
    "where to find",
    "where can i get",
    "where can i buy",
    "where do i get",
    "where to get",
    "where to buy",
    "how do i get",
    "how can i get",
    "how to get a copy",
    "get a copy",
    "find a copy",
    "links for",
    "link for",
    "buy link",
    "purchase link",
    "on libby",
    "on kindle",
    "on audible",
)

FIND_TITLE_PATTERNS: tuple[tuple[re.Pattern[str], int], ...] = (
    (re.compile(r"help me find\s+(?:the\s+book\s+)?(.+)$", re.I), 1),
    (re.compile(r"help finding\s+(?:the\s+book\s+)?(.+)$", re.I), 1),
    (re.compile(r"find book\s+(?:the\s+)?(.+)$", re.I), 1),
    (re.compile(r"^find\s+(?!me\b)(?:the\s+book\s+)?(.+)$", re.I), 1),
    (re.compile(r"where can i find\s+(?:the\s+book\s+)?(.+)$", re.I), 1),
    (re.compile(r"where do i find\s+(?:the\s+book\s+)?(.+)$", re.I), 1),
    (re.compile(r"where to find\s+(?:the\s+book\s+)?(.+)$", re.I), 1),
    (re.compile(r"where can i (?:get|buy)\s+(?:the\s+book\s+)?(.+)$", re.I), 1),
    (re.compile(r"where (?:to|do i) (?:get|buy)\s+(?:the\s+book\s+)?(.+)$", re.I), 1),
    (re.compile(r"how (?:do i|can i|to) get (?:a copy of )?(?:the\s+book\s+)?(.+)$", re.I), 1),
    (re.compile(r"(?:get|find) a copy of\s+(.+)$", re.I), 1),
    (re.compile(r"links? for\s+(.+)$", re.I), 1),
)

_TRAILING_NOISE_RE = re.compile(
    r"\s+(?:on\s+)?(?:libby|kindle|amazon|audible|spotify|apple books?)\s*$",
    re.I,
)
_TRAILING_INSTRUCTION_RE = re.compile(
    r"\s*(?:"
    r"[—–-]\s+(?:also|and|plus|i also|need|want|please).+|"
    r"\s+also need\b.+|"
    r"\s+and i need\b.+"
    r")\s*$",
    re.I,
)
_TRAILING_FRAGMENT_RE = re.compile(
    r"\.\s+(?:where|how)\b.+$",
    re.I,
)
_QUOTE_WRAP_RE = re.compile(r'^["\'](.+)["\']$')

_BOOK_PRONOUNS = frozenset(
    {"it", "its", "this", "that", "them", "they", "one", "those", "these"}
)


def find_book_enabled() -> bool:
    from app.purchase_links import purchase_links_enabled

    return purchase_links_enabled()


def _link_intent_text(msg: str) -> str:
    lines = [ln.strip() for ln in msg.strip().splitlines() if ln.strip()]
    if len(lines) >= 2:
        return lines[0].lower()
    return msg.lower()


def has_link_intent_on_first_line(msg: str) -> bool:
    """Link intent scoped to the first line when the message is multiline."""
    return _has_link_intent(_link_intent_text(msg))


def _has_link_intent(msg: str) -> bool:
    lower = msg.lower()
    if re.match(r"^find book\s+", lower):
        return True
    if re.match(r"^find\s+(?!me\b)", lower):
        return True
    if any(p in lower for p in FIND_BOOK_PHRASES):
        return True
    if re.search(r"\b(?:buy|purchase|order)\b", lower) and re.search(
        r"\b(?:book|copy|kindle|libby|audible)\b", lower
    ):
        return True
    if re.search(r"\bwhere\b.+\b(?:get|buy|find)\b", lower):
        return True
    return False


def looks_like_find_book_request(user_msg: str) -> bool:
    if not find_book_enabled():
        return False
    msg = user_msg.strip()
    if not msg:
        return False
    from app.paste_import import looks_like_list_paste_for_routing

    if looks_like_list_paste_for_routing(msg):
        return False
    from app.discuss_utils import looks_like_discuss_pick_question

    if looks_like_discuss_pick_question(msg):
        return False
    lower = _link_intent_text(msg)
    if not _has_link_intent(lower):
        return False
    from app.intent_utils import looks_like_new_rec_request

    if looks_like_new_rec_request(msg) and not re.search(
        r"\b(?:where|link|buy|get a copy|libby|kindle|audible|#\d|first|second|third|find book|help me find|where to find)\b",
        lower,
    ):
        return False
    if re.match(r"^find\s+(?!me\b)", lower) and extract_find_book_title(msg):
        return True
    return True


def parse_find_book_ordinal(user_msg: str, entities: dict[str, Any] | None = None) -> int | None:
    entities = entities or {}
    ordinal = entities.get("ordinal")
    if ordinal is not None:
        try:
            return int(ordinal)
        except (TypeError, ValueError):
            pass
    msg = user_msg.lower()
    m = re.search(r"#\s*(\d)", msg)
    if m:
        return int(m.group(1))
    m = re.search(r"\bnumber\s+(\d)\b", msg)
    if m and _has_link_intent(msg):
        return int(m.group(1))
    m = re.search(r"\bno\.?\s*(\d)\b", msg)
    if m and _has_link_intent(msg):
        return int(m.group(1))
    word_to_num = {"one": 1, "two": 2, "three": 3}
    m = re.search(r"\bnumber\s+(one|two|three)\b", msg)
    if m and _has_link_intent(msg):
        return word_to_num[m.group(1)]
    for word, num in (("first", 1), ("second", 2), ("third", 3)):
        if re.search(rf"\b{word}\b", msg) and _has_link_intent(msg):
            return num
    return None


def normalize_find_book_message(user_msg: str) -> str:
    """Use the first link-intent clause when the user stacks extra instructions."""
    msg = user_msg.strip()
    if "?" in msg:
        parts = [p.strip() for p in msg.split("?") if p.strip()]
        if len(parts) >= 2:
            first = parts[0]
            rest = " ".join(parts[1:]).lower()
            if _has_link_intent(first.lower()) and (
                _has_link_intent(rest)
                or re.search(r"\b(?:where|how)\b.*\b(?:buy|get|find)\b", rest)
            ):
                return first + "?"
    if re.search(r"[—–-]\s+(?:also|and|plus|i also|need|want)\b", msg, re.I):
        head = re.split(r"\s*[—–-]\s+", msg, maxsplit=1)[0].strip()
        if head and _has_link_intent(head.lower()):
            return head
    return msg


def _strip_find_book_title_noise(title: str) -> str:
    text = title.strip()
    text = _TRAILING_INSTRUCTION_RE.sub("", text).strip()
    text = _TRAILING_FRAGMENT_RE.sub("", text).strip()
    lower = text.lower()
    had_book_suffix = lower.endswith(" book")
    if had_book_suffix:
        text = text[:-5].strip()
        lower = text.lower()
    if lower.startswith("the book "):
        text = text[9:].strip()
    elif had_book_suffix and lower.startswith("the "):
        text = text[4:].strip()
    return text


def _clean_title_fragment(raw: str) -> str:
    text = raw.strip().rstrip("?.!")
    text = _TRAILING_NOISE_RE.sub("", text).strip()
    text = _strip_find_book_title_noise(text)
    m = _QUOTE_WRAP_RE.match(text)
    if m:
        text = m.group(1).strip()
    if text.lower().startswith("the book "):
        text = text[9:].strip()
    if text.lower() in _BOOK_PRONOUNS:
        return ""
    if re.fullmatch(r"this book(?:\s+\w+)*", text, re.I):
        return ""
    return text


def is_vague_book_reference(title: str | None) -> bool:
    if not title:
        return True
    t = title.strip().lower()
    if t in _BOOK_PRONOUNS:
        return True
    first = re.match(r"^([a-z]+)", t)
    if first and first.group(1) in _BOOK_PRONOUNS:
        return True
    return False


def looks_like_context_book_reference(user_msg: str) -> bool:
    """Pronoun follow-ups after discuss or rec — e.g. 'where can I find it?'"""
    if refers_to_prior_recommendation(user_msg):
        return True
    lower = user_msg.strip().lower()
    if re.search(
        r"\b(?:help me find|help finding|can you help me find|could you help me find)\b"
        r"[^?.]{0,24}\b(?:it|them|this|that)\b",
        lower,
    ):
        return True
    if re.search(r"\b(?:where|how).{0,48}\b(?:find|get|buy)\b", lower) and re.search(
        r"\b(?:it|them|this|that)\b", lower
    ):
        return True
    return False


_FIND_PREFIX_RE = re.compile(
    r"^(?:"
    r"help me find|help finding|find book|find|"
    r"where can i find|where do i find|where to find|"
    r"where can i (?:get|buy)|where (?:to|do i) (?:get|buy)|"
    r"how (?:do i|can i|to) get(?: a copy of)?|"
    r"(?:get|find) a copy of|links? for"
    r")\s+(?:the\s+book\s+)?",
    re.I,
)


def extract_find_book_title(user_msg: str) -> str | None:
    msg = normalize_find_book_message(user_msg)
    for pattern, group in FIND_TITLE_PATTERNS:
        m = pattern.search(msg.strip())
        if m:
            title = _clean_title_fragment(m.group(group))
            if len(title) >= 2:
                return title
    stripped = _FIND_PREFIX_RE.sub("", msg.strip(), count=1)
    if stripped and stripped != msg.strip():
        title = _clean_title_fragment(stripped)
        if len(title) >= 2:
            return title
    return None


async def _match_last_recommendations(
    store: Store,
    phone: str,
    title: str,
    author: str | None = None,
) -> BookAcquisitionTarget | None:
    last_ids = await store.get_last_recommendations(phone)
    if not last_ids:
        return None
    books = await store.get_books_by_ids(last_ids)
    if not books:
        return None
    from app.list_match_utils import title_matches_query

    for book in books:
        if title_matches_query(title, book.get("title") or ""):
            return _book_row_to_target(book, source="last_rec")
    best = pick_best_match(title, author, books)
    if best:
        return _book_row_to_target(best, source="last_rec")
    return None


def _book_row_to_target(book: dict[str, Any], *, source: str = "") -> BookAcquisitionTarget:
    _ = source
    book_id = book.get("id")
    if book_id is not None and int(book_id) > 0:
        return target_from_book_dict(book, in_catalog=True)
    return BookAcquisitionTarget(
        title=(book.get("title") or "").strip() or "Unknown title",
        author=(book.get("author") or "").strip() or None,
        in_catalog=False,
        book_id=None,
    )


async def _ordinal_rec_target(
    store: Store,
    phone: str,
    ordinal: int,
) -> BookAcquisitionTarget | None:
    from app.find_book_context import get_last_recommendation_books

    rec_books = await get_last_recommendation_books(store, phone)
    if rec_books:
        idx = ordinal - 1
        if 0 <= idx < len(rec_books):
            return _book_row_to_target(rec_books[idx], source="ordinal_rec")

    last_ids = await store.get_last_recommendations(phone)
    if last_ids:
        idx = ordinal - 1
        if 0 <= idx < len(last_ids):
            books = await store.get_books_by_ids([last_ids[idx]])
            if books:
                return _book_row_to_target(books[0], source="ordinal_rec")
    return None


async def resolve_find_book_target(
    store: Store,
    phone: str,
    user_msg: str,
    entities: dict[str, Any] | None = None,
) -> BookAcquisitionTarget | None:
    entities = dict(entities or {})
    ordinal = parse_find_book_ordinal(user_msg, entities)

    if ordinal is not None:
        target = await _ordinal_rec_target(store, phone, ordinal)
        if target:
            return target

    title = (entities.get("title") or "").strip()
    author = (entities.get("author") or "").strip() or None
    normalized_msg = normalize_find_book_message(user_msg)
    if not title:
        title = (extract_find_book_title(normalized_msg) or "").strip()
    if is_vague_book_reference(title) or looks_like_context_book_reference(normalized_msg):
        title = ""

    if not title:
        from app.find_book_context import resolve_conversation_focus_target

        focused = await resolve_conversation_focus_target(store, phone)
        if focused:
            return focused
        last_ids = await store.get_last_recommendations(phone)
        if last_ids:
            books = await store.get_books_by_ids([last_ids[0]])
            if books:
                return _book_row_to_target(books[0], source="prior_rec")

    if title:
        from_last_rec = await _match_last_recommendations(store, phone, title, author)
        if from_last_rec:
            return from_last_rec

        matches = await store.search_books_by_title_author(title, author, limit=8)
        if matches:
            best = pick_best_match(title, author, matches)
            if best:
                return _book_row_to_target(best, in_catalog=True)
        want = await store.get_want_list(phone)
        from app.list_match_utils import title_matches_query

        for item in want:
            if title_matches_query(title, item.get("title") or ""):
                if item.get("id"):
                    full = await store.get_book_by_id(int(item["id"]))
                    if full:
                        return _book_row_to_target(full, source="want_list")
                return BookAcquisitionTarget(
                    title=item.get("title") or title,
                    author=item.get("author"),
                    in_catalog=False,
                )
        read = await store.get_read_list(phone)
        for item in read:
            if title_matches_query(title, item.get("title") or ""):
                if item.get("id"):
                    full = await store.get_book_by_id(int(item["id"]))
                    if full:
                        return _book_row_to_target(full, source="read_list")
                return BookAcquisitionTarget(
                    title=item.get("title") or title,
                    author=item.get("author") or author,
                    in_catalog=False,
                )
        return BookAcquisitionTarget(
            title=title,
            author=author,
            in_catalog=False,
        )

    return None


def find_book_prompt_reply() -> str:
    return (
        "I didn't catch which book you mean — try just the title, e.g. "
        "where can I find Demon Copperhead or help me find The Martian."
    )
