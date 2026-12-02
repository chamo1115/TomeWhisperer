"""Log books the user mentions having read (including combined read + rec messages)."""

from __future__ import annotations

import re
from typing import Any

from app.book_match import pick_best_match
from app.store import Store

_UNICODE_APOSTROPHE = str.maketrans(
    {
        "\u2019": "'",
        "\u2018": "'",
        "\u2032": "'",
    }
)


def normalize_read_log_text(text: str) -> str:
    """Normalize curly quotes/apostrophes so DNF/finished patterns match mobile keyboards."""
    return (text or "").translate(_UNICODE_APOSTROPHE)


READ_SIGNALS = (
    "recently read",
    "just read",
    "also read",
    "have also read",
    "finished reading",
    "finished",
    "i read",
    "i've read",
    "i have read",
    "already read",
)

# Preference prose after the finished title — not additional books to log.
_PREFERENCE_TAIL_PATTERNS = (
    re.compile(
        r"\s+but\s+(?:i\s+)?(?:want|need|would like|am looking|prefer|don't want|do not want)\b",
        re.I,
    ),
    re.compile(r"\s+although\s+", re.I),
    re.compile(r"\s+though\s+", re.I),
    re.compile(r"\s+while\s+(?:i\s+)?(?:want|prefer|need)\b", re.I),
    re.compile(
        r"\s+and\s+(?:i\s+)?(?:want|need|would like)\s+(?:a\s+)?book\b",
        re.I,
    ),
    re.compile(
        r"\s+and\s+(?:i\s+)?(?:want(?:ed|s)?|need(?:ed|s)?)\s+(?:something|a\s+(?:book|read|novel|shorter|lighter))\b",
        re.I,
    ),
    re.compile(
        r"\s+and\s+(?:i\s+)?(?:want(?:ed|s)?|need(?:ed|s)?)\b",
        re.I,
    ),
)

_FINISHED_TITLE_STOP = (
    r"(?:\s+and\s+(?:i\s+)?(?:want(?:ed|s)?|would|need|am|right)\b"
    r"|\s+but\s+(?:i\s+)?(?:want|need|would like|prefer|am looking)\b"
    r"|\s[—–-]\s"
    r"|[.,]|$)"
)

_LOVED_TITLE_STOP = r"(?:\s+because\b|\s+for\b|[.,;—–-]|$)"

# Comma suffixes that express rating, not a second book ("finished X, I loved it").
_READ_SENTIMENT_COMMA_TAIL = re.compile(
    r",\s*(?:"
    r"(?:i\s+)?(?:really\s+)?(?:loved|liked|enjoyed|hated)\s+it"
    r"|(?:i\s+)?(?:really\s+)?(?:loved|liked|enjoyed|hated)"
    r"|it\s+was\s+(?:great|good|amazing|okay|fine)"
    r")\s*\.?$",
    re.I,
)

FINISHED_TITLE_PATTERNS = (
    rf"(?:recently|just)\s+read(?:ing)?\s+(.+?){_FINISHED_TITLE_STOP}",
    rf"(?:i\s+)?(?:just\s+)?finished\s+reading\s+(.+?){_FINISHED_TITLE_STOP}",
    rf"(?:i\s+)?finished\s+reading\s+(.+?){_FINISHED_TITLE_STOP}",
    rf"(?:i\s+)?finished\s+(.+?){_FINISHED_TITLE_STOP}",
    rf"(?<![a-z])i(?:'ve|\s+have)?\s+(?:also\s+)?read\s+(.+?){_FINISHED_TITLE_STOP}",
    r"(?:i\s+)?(?:have\s+)?also\s+read\s+(.+?)(?:[.,]|$)",
    rf"^(?:i\s+)?loved\s+(.+?){_LOVED_TITLE_STOP}",
    rf"^(?:i\s+)?(?:really\s+)?(?:didn'?t|did not)\s+(?:like|enjoy|love)\s+(.+?){_LOVED_TITLE_STOP}",
    rf"^(?:i\s+)?(?:didn'?t|did not)\s+finish(?:\s+reading)?\s+(.+?)(?:\s*,|\s+because\b|[.;—–-]|$)",
    rf"^dnf['']?d?\s+(.+?)(?:\s*,|\s+because\b|\s+(?:was|is|felt|got)\s+|[.;—–-]|$)",
    rf"\bdnf['']?d?\s+(.+?)(?:\s*,|\s+because\b|\s+(?:was|is|felt|got)\s+|[.;—–-]|$)",
    rf"^hated\s+(.+?){_LOVED_TITLE_STOP}",
)

_READ_LOG_OPENERS = (
    re.compile(r"^(?:i\s+)?loved\s+", re.I),
    re.compile(r"^(?:i\s+)?(?:really\s+)?(?:didn'?t|did not)\s+(?:like|enjoy|love)\s+", re.I),
    re.compile(r"^(?:i\s+)?(?:didn'?t|did not)\s+finish\s+", re.I),
    re.compile(r"^dnf['']?d?\s+", re.I),
    re.compile(r"^hated\s+", re.I),
)


def truncate_read_clause_preference_tail(clause: str) -> str:
    """
    Drop constraint prose after the finished book (e.g. 'Circe but I want less myth…').
    """
    if not clause.strip():
        return ""
    cut = len(clause)
    for pat in _PREFERENCE_TAIL_PATTERNS:
        m = pat.search(clause)
        if m and m.start() > 0:
            cut = min(cut, m.start())
    return clause[:cut].strip().rstrip(".,;—–-?! ")


def strip_read_log_sentiment_tail(clause: str) -> str:
    """Drop trailing comma sentiment ('finished X, I loved it') — not a second title."""
    return _READ_SENTIMENT_COMMA_TAIL.sub("", (clause or "").strip()).strip()


# Contrast / in-progress tails after a finished-book clause — not additional finished reads.
_READ_LOG_CONTRAST_TAIL = re.compile(
    r"\.\s+(?:"
    r"the rest\b.+"
    r"|(?:everything|the others?)\s+(?:else\s+)?(?:i\s+)?(?:have\s+)?not\b.+"
    r"|(?:i\s+)?(?:have\s+)?not\s+read\b.+"
    r"|(?:i\s+'m|i am)\s+(?:currently\s+|in the process of\s+)?reading\b.+"
    r")",
    re.I | re.DOTALL,
)


def strip_read_log_contrast_tail(clause: str) -> str:
    """
    Drop contrast tails like 'The rest I have not read' or 'I am reading Morning Star'.
    Keeps only the finished-book portion for title extraction.
    """
    text = (clause or "").strip()
    if not text:
        return ""
    match = _READ_LOG_CONTRAST_TAIL.search(text)
    if match and match.start() > 0:
        text = text[: match.start()]
    return text.strip().rstrip(".,;—–-?! ")


def _looks_like_discuss_read_question(user_msg: str) -> bool:
    """Questions about saved or recommended books — not read-log statements."""
    lower = normalize_read_log_text(user_msg).lower()
    if re.search(r"\bwhy\s+(?:should\s+i\s+read|do\s+you\s+think)\b", lower):
        return True
    if re.search(r"\bwhy\s+did\s+i\s+(?:save|add|keep|put)\b", lower):
        return True
    if re.search(r"\b(?:tell me more|what did .+ recommend)\b", lower):
        return True
    # "Should I read A or B?" / mood choose — discuss/compare, not log_read.
    if re.search(
        r"\b(?:should|shall|do|did|can|could|would)\s+i\s+(?:read|pick|choose|start)\b",
        lower,
    ):
        return True
    from app.memory_retrieve import looks_like_compare_backlog_query

    if looks_like_compare_backlog_query(user_msg):
        return True
    return False


def message_mentions_read_log(user_msg: str) -> bool:
    """True when the user is logging a finished/read book (not asking for recs)."""
    msg = normalize_read_log_text(user_msg)
    lower = msg.lower()
    if re.search(
        r"\b(what book should i read|what should i read|read next|recommend|suggest)\b",
        lower,
    ):
        return False
    if _looks_like_discuss_read_question(msg):
        return False
    if re.search(r"\b(?:recently|just)\s+read(?:ing)?\b", lower):
        return True
    if re.search(r"\b(?:also\s+read|have\s+also\s+read|already\s+read)\b", lower):
        return True
    if re.search(r"\bfinished(?:\s+reading)?\b", lower):
        return True
    # Past tense "I read X" — not modal "Should I read X".
    if re.search(r"(?<![a-z])i(?:'ve|\s+have)\s+(?:also\s+)?read\b", lower):
        return True
    if re.search(r"(?<![a-z])i\s+read\b", lower) and not re.search(
        r"\b(?:should|shall|do|did|can|could|would|may|might)\s+i\s+read\b", lower
    ):
        return True
    stripped = msg.strip()
    return any(pat.search(stripped) for pat in _READ_LOG_OPENERS)


def _message_mentions_finished_book(user_msg: str) -> bool:
    return message_mentions_read_log(user_msg)


def _finished_book_from_entities(entities: dict[str, Any]) -> tuple[str | None, str | None]:
    finished = entities.get("finished_book")
    if isinstance(finished, dict):
        title = (finished.get("title") or "").strip() or None
        author = (finished.get("author") or "").strip() or None
        if title:
            return title, author

    return None, None


_ADD_READ_TITLE_RE = re.compile(
    r"\b(?:please\s+)?(?:add|save|put|log)\s+(?:the\s+book\s+)?(.+?)\s+to\s+(?:my\s+)?"
    r"(?:read(?:\s+list)?|finished(?:\s+list)?|books?\s+i'?ve?\s+read)\b",
    re.I,
)


def extract_add_read_title(user_msg: str) -> tuple[str | None, str | None]:
    """Title/author from 'add Dune to my read list' style messages."""
    from app.intent_utils import looks_like_add_read_request

    if not looks_like_add_read_request(user_msg):
        return None, None
    match = _ADD_READ_TITLE_RE.search(normalize_read_log_text(user_msg))
    if not match:
        return None, None
    from app.book_match import parse_title_author

    title, author = parse_title_author(match.group(1).strip().rstrip(".,;"))
    if not title or len(title) <= 2:
        return None, None
    return title, author


def infer_finished_title(user_msg: str) -> str | None:
    title, _author = infer_finished_title_and_author(user_msg)
    return title


def infer_finished_title_and_author(user_msg: str) -> tuple[str | None, str | None]:
    raw = _extract_finished_title_raw(user_msg)
    if not raw:
        return None, None
    from app.book_match import parse_title_author

    title, author = parse_title_author(raw.strip().rstrip(".,;"))
    if len(title) <= 2:
        return None, None
    return title, author


def _extract_finished_title_raw(user_msg: str) -> str | None:
    msg = strip_read_log_sentiment_tail(normalize_read_log_text(user_msg))
    for pattern in FINISHED_TITLE_PATTERNS:
        match = re.search(pattern, msg, re.IGNORECASE)
        if match:
            title = match.group(1).strip().rstrip(".,;?")
            if len(title) > 2:
                return title
    return None


def _planner_title_looks_like_whole_message(title: str, user_msg: str) -> bool:
    return title.strip().lower() == user_msg.strip().lower()


def looks_like_chat_single_log_read(user_msg: str) -> bool:
    """Single-book, single-line chat log_read (not a multiline/comma-list paste)."""
    from app.intent_utils import looks_like_add_want_request, looks_like_rec_request

    text = (user_msg or "").strip()
    if not text or "\n" in text:
        return False
    from app.compound_actions import looks_like_compound_log_and_recommend

    if looks_like_compound_log_and_recommend(text):
        return False
    if looks_like_rec_request(text):
        return False
    if looks_like_add_want_request(text):
        return False
    if _looks_like_discuss_read_question(text):
        return False
    from app.moment_nav import looks_like_non_book_capture_text

    if looks_like_non_book_capture_text(text):
        return False
    from app.memory_retrieve import looks_like_compare_backlog_query

    if looks_like_compare_backlog_query(text):
        return False
    if not message_mentions_read_log(text):
        return False
    from app.multi_book_log import looks_like_multi_book_log

    if looks_like_multi_book_log(text, {}):
        return False
    return infer_finished_title(text) is not None


def apply_chat_log_read_routing(
    user_msg: str,
    action_plan: list[str],
    entities: dict[str, Any] | None,
) -> tuple[list[str], dict[str, Any], bool]:
    """
    Correct planner misroutes (e.g. recommend on "I loved X because …").

    Returns (action_plan, entities, applied) where applied=True when log_read was forced.
    """
    from app.intent_utils import looks_like_add_want_request, looks_like_rec_request

    entities = dict(entities or {})
    if looks_like_rec_request(user_msg):
        return action_plan, entities, False
    if looks_like_add_want_request(user_msg):
        return action_plan, entities, False
    if _looks_like_discuss_read_question(user_msg):
        return action_plan, entities, False
    if not message_mentions_read_log(user_msg):
        return action_plan, entities, False

    title = infer_finished_title(user_msg)
    author = None
    if title:
        _title, author = infer_finished_title_and_author(user_msg)
        if _title:
            title = _title
    if not title:
        planner_title = entities.get("title")
        if isinstance(planner_title, str) and planner_title.strip():
            if not _planner_title_looks_like_whole_message(planner_title, user_msg):
                title = planner_title.strip()
    if not title:
        return action_plan, entities, False

    entities["title"] = title
    entities["finished_book"] = {
        "title": title,
        "author": author or entities.get("author"),
    }
    if author:
        entities["author"] = author
    if entities.get("sentiment") is None and re.search(r"\bloved\b", user_msg, re.I):
        entities["sentiment"] = "loved"
    if entities.get("sentiment") is None and re.search(
        r"\b(?:didn'?t|did not)\s+finish\b", user_msg, re.I
    ):
        entities["sentiment"] = "disliked"

    cleaned = [a for a in action_plan if a not in ("recommend", "discuss", "help")]
    if "log_read" not in cleaned:
        cleaned.append("log_read")
    return ["log_read"], entities, True


def resolve_finished_book(user_msg: str, entities: dict[str, Any]) -> tuple[str | None, str | None]:
    """Title/author for a book the user says they have read."""
    if not _message_mentions_finished_book(user_msg):
        return None, None

    title, author = _finished_book_from_entities(entities)
    if not title:
        title = infer_finished_title(user_msg)
    return title, author


def rating_from_sentiment(sentiment: str | None) -> int | None:
    if sentiment == "loved":
        return 5
    if sentiment == "liked":
        return 4
    if sentiment == "disliked":
        return 2
    return None


_REC_TAIL_RE = re.compile(
    r"\b(?:recommend|suggest|what\s+should\s+i\s+read|what\s+book\s+should\s+i\s+read)\b",
    re.I,
)


def _clean_read_note(text: str) -> str | None:
    note = text.strip().rstrip(".,;!? ")
    if len(note) < 2 or _REC_TAIL_RE.search(note):
        return None
    return note


def extract_read_note_from_message(user_msg: str, *, title: str | None = None) -> str | None:
    """
    Extract optional read_note from a single-book log_read chat message (M1.68 Phase 7).

    Handles because-clauses, em-dash tails, DNF comma reasons, and comma suffixes after title.
    """
    msg = truncate_read_clause_preference_tail((user_msg or "").strip())
    msg = strip_read_log_sentiment_tail(msg)
    if not msg:
        return None

    m = re.search(r"\bbecause\s+(.+)$", msg, re.I | re.DOTALL)
    if m:
        return _clean_read_note(m.group(1))

    m = re.search(r"\bfor\s+(?:its|the)\s+(.+)$", msg, re.I | re.DOTALL)
    if m:
        return _clean_read_note(m.group(1))

    m = re.search(r"[—–]\s+(.+)$", msg)
    if m:
        return _clean_read_note(m.group(1))

    m = re.search(r"\bdnf['']?d?\s+[^,]+,\s*(.+)$", msg, re.I | re.DOTALL)
    if m:
        return _clean_read_note(m.group(1))

    if title:
        title_escaped = re.escape(title.strip())
        m = re.search(rf"{title_escaped}\s*,\s*(.+)$", msg, re.I | re.DOTALL)
        if m:
            tail = m.group(1).strip()
            if not re.match(r"^(?:and|but)\s", tail, re.I):
                return _clean_read_note(tail)

    return None


def _rating_from_log_message(user_msg: str, read_note: str | None) -> int | None:
    from app.paste_import import rating_from_note_text

    if read_note:
        rating = rating_from_note_text(read_note)
        if rating is not None:
            return rating
    lower = (user_msg or "").lower()
    if re.search(r"\b(?:dnf|didn'?t finish|did not finish)\b", lower):
        return 2
    if re.search(r"\bhated\b", lower):
        return 2
    if re.search(r"\bloved\b", lower):
        return 5
    if re.search(r"\b(?:pretty good|enjoyed)\b", lower):
        return 4
    return None


def resolve_log_read_metadata(
    user_msg: str,
    entities: dict[str, Any],
    *,
    title: str,
) -> tuple[int | None, str | None]:
    """Resolve rating + read_note for a single-book log_read action."""
    read_note = entities.get("read_note")
    if isinstance(read_note, str):
        read_note = read_note.strip() or None
    else:
        read_note = None
    if not read_note:
        read_note = extract_read_note_from_message(user_msg, title=title)

    rating = rating_from_sentiment(entities.get("sentiment"))
    if rating is None:
        rating = _rating_from_log_message(user_msg, read_note)
    return rating, read_note


async def try_log_finished_book(
    store: Store,
    phone: str,
    user_msg: str,
    entities: dict[str, Any],
) -> str | None:
    """
    If the user mentioned a finished book, add it to read_list.
    Returns a short note to prepend to the bot reply, or None.
    """
    title, author = resolve_finished_book(user_msg, entities)
    if not title:
        return None

    matches = await store.search_books_by_title_author(title, author, limit=8)
    rating, read_note = resolve_log_read_metadata(user_msg, entities, title=title)
    if not matches:
        await store.add_custom_read(phone, title, author, rating=rating, read_note=read_note)
        from app.list_sync import format_custom_read_reply

        return format_custom_read_reply(title, author=author, rating=rating)

    book = pick_best_match(title, matches, author)
    if book is None:
        await store.add_custom_read(phone, title, author, rating=rating, read_note=read_note)
        from app.list_sync import format_custom_read_reply

        return format_custom_read_reply(title, author=author, rating=rating)

    if await store.is_on_read_list(phone, book["id"]):
        await store.remove_custom_reads_matching_title(phone, book["title"])
        return f"*{book['title']}* is already on your read list."

    rating, read_note = resolve_log_read_metadata(user_msg, entities, title=book["title"])
    _added, removed_from_want = await store.add_to_read_list(
        phone, book["id"], rating=rating, read_note=read_note
    )
    from app.list_sync import ReadLogOutcome, format_single_read_reply

    return format_single_read_reply(
        book["title"],
        book["author"],
        outcome=ReadLogOutcome(
            newly_added=True,
            removed_from_want=removed_from_want,
            dnf=rating == 2,
        ),
        only_log=True,
        rating=rating,
    )
