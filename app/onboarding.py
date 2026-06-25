"""Onboarding welcome copy and first-contact helpers (M1.68)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Literal

from app.store import Store

WelcomeVariant = Literal["default", "returning", "after_import", "whisper"]

ONBOARDING_WELCOME_SENT_KEY = "onboarding_welcome_sent_at"
MAX_IMPORT_TITLES = 50

_WELCOME_DEFAULT = """\
Hi — I'm **TomeWhisperer**, your book confidant. Here's what I can do:

• **Import** — paste your reading history from Notes (titles only or with your notes), comma lists, or a Goodreads CSV. I'll save everything in one reply.
• **Recommend** — suggest your next read from what you've read, or by mood, genre, and tropes if you're starting fresh.
• **Discuss** — go deeper on any book: themes, tone, whether it fits you — including picks I just suggested and recommendations from friends. 
• **Find** — when you're ready to read, get Libby, Kindle, audiobook, and buy links for any title.
• **Whisper** — after a recommendation, send a pick to a friend with a personal note (*whisper second to a friend* on Telegram).

To get started, paste a few books you've read, or tell me what you're in the mood for. You can also paste a want-to-read list anytime."""

_WELCOME_RETURNING = (
    "Welcome back — paste a list, ask for a recommendation, or say *help* for more."
)

_GREETING_RE = re.compile(
    r"^(?:/start(?:@\w+)?|start|hi|hello|hey|howdy|yo|sup)[!.?\s]*$",
    re.IGNORECASE,
)


_START_COMMAND_RE = re.compile(r"^/start(?:@\w+)?(?:\s|$)", re.IGNORECASE)


def is_start_command(user_msg: str) -> bool:
    """True for Telegram /start (with optional @bot suffix)."""
    return bool(_START_COMMAND_RE.match((user_msg or "").strip()))


def normalize_telegram_start(text: str) -> str:
    """Collapse /start@BotName payloads to /start for greeting routing."""
    t = (text or "").strip()
    if is_start_command(t):
        return "/start"
    return t


async def resolve_welcome_routing(
    store: Store,
    phone: str,
    user_msg: str,
) -> WelcomeVariant | None:
    """
    Return welcome variant when intake should show onboarding copy, else None.

    - First greeting (welcome never sent, or still a fresh user): full capability menu.
    - Returning user + /start: short ack (Q3) — only when welcomed before and not fresh.
    - Returning user + hi/hello: None — fall through to planner.
    """
    if not looks_like_greeting(user_msg):
        return None

    sent = await welcome_was_sent(store, phone)
    fresh = await is_new_user(store, phone)

    if is_start_command(user_msg):
        if sent and not fresh:
            return "returning"
        return "default"

    if sent:
        return None
    return "default"


def render_welcome(
    variant: WelcomeVariant = "default",
    *,
    sender_name: str = "",
    book_title: str = "",
    count: int = 0,
    list_type: str = "read",
    parsed_count: int | None = None,
    skipped_count: int = 0,
    notes_count: int = 0,
    custom_count: int = 0,
    custom_titles: list[str] | None = None,
    truncated: bool = False,
) -> str:
    """Return onboarding copy for the given variant."""
    if variant == "default":
        return _WELCOME_DEFAULT
    if variant == "returning":
        return _WELCOME_RETURNING
    if variant == "whisper":
        sender = sender_name.strip() or "A friend"
        title = book_title.strip() or "this book"
        return (
            f"Hi — I'm TomeWhisperer. *{sender}* whispered *{title}* to you.\n\n"
            "Discuss it, find where to get it, or ask for something similar — "
            "paste a few books you've read anytime and I'll remember them."
        )
    if variant == "after_import":
        return format_import_confirmation(
            count=count,
            list_type=list_type,
            parsed_count=parsed_count,
            skipped_count=skipped_count,
            notes_count=notes_count,
            custom_count=custom_count,
            custom_titles=custom_titles,
            truncated=truncated,
        )
    return _WELCOME_DEFAULT


def format_import_confirmation(
    *,
    count: int,
    list_type: str = "read",
    parsed_count: int | None = None,
    skipped_count: int = 0,
    notes_count: int = 0,
    custom_count: int = 0,
    custom_titles: list[str] | None = None,
    truncated: bool = False,
) -> str:
    """Single-reply confirmation after bulk import (D2, Q9)."""
    lines: list[str] = []
    if truncated:
        lines.append(f"Imported first {MAX_IMPORT_TITLES} books — paste again to add more.")

    label = "read list" if list_type != "want" else "want list"
    if parsed_count is not None and parsed_count != count:
        lines.append(f"Parsed {parsed_count} titles — added {count} to your {label}.")
    elif list_type == "want":
        lines.append(f"Added {count} book(s) to your want list.")
    else:
        lines.append(f"Added {count} book(s) to your read list.")

    if skipped_count > 0:
        noun = "title" if skipped_count == 1 else "titles"
        lines.append(f"{skipped_count} {noun} already on your {label} (skipped).")

    if list_type == "want":
        if custom_count > 0:
            named = custom_titles or []
            if named:
                titles = ", ".join(f"*{t}*" for t in named[:5])
                extra = f" (+{len(named) - 5} more)" if len(named) > 5 else ""
                lines.append(
                    f"{custom_count} weren't in my catalog but I saved them anyway: {titles}{extra}."
                )
            else:
                lines.append(
                    f"{custom_count} weren't in my catalog but I saved them anyway."
                )
    else:
        if custom_count > 0:
            named = custom_titles or []
            if named:
                titles = ", ".join(f"*{t}*" for t in named[:5])
                extra = f" (+{len(named) - 5} more)" if len(named) > 5 else ""
                lines.append(
                    f"{custom_count} weren't in my catalog but I saved them anyway: {titles}{extra}."
                )
            else:
                lines.append(
                    f"{custom_count} weren't in my catalog but I saved them anyway."
                )
    if notes_count > 0:
        noun = "book" if notes_count == 1 else "books"
        lines.append(f"Saved personal notes on {notes_count} {noun}.")
    return " ".join(lines)


def looks_like_greeting(user_msg: str) -> bool:
    """True for /start, hi, hello, and similar short openers."""
    text = (user_msg or "").strip()
    if not text:
        return True
    if _GREETING_RE.match(text):
        return True
    if len(text) <= 3 and text.isalpha():
        return True
    return False


async def is_new_user(store: Store, phone: str) -> bool:
    """No reads and no prior logged interactions."""
    read_list = await store.get_read_list(phone)
    if read_list:
        return False
    interactions = await store.get_recent_interactions(phone, limit=1)
    return len(interactions) == 0


async def mark_welcome_sent(store: Store, phone: str) -> None:
    user = await store.get_or_create_user(phone)
    profile: dict[str, Any] = dict(user.get("profile_json") or {})
    profile[ONBOARDING_WELCOME_SENT_KEY] = datetime.now(timezone.utc).isoformat()
    await store.update_profile(phone, profile)


async def welcome_was_sent(store: Store, phone: str) -> bool:
    user = await store.get_or_create_user(phone)
    profile = user.get("profile_json") or {}
    return bool(profile.get(ONBOARDING_WELCOME_SENT_KEY))


# --- Phase 4: plain paste import (titles only) ---

_IMPORT_EXCLUDE_RE = re.compile(
    r"\b(?:"
    r"recommend|suggest|discuss|tell me more|what should i read|what can i read|"
    r"read next|help me find|where can i get|find book|"
    r"books i(?:'|')?ve read|books i read|my read list|want list|read list|"
    r"remove|delete|finished reading|just finished|i finished|i read|i've read"
    r")\b",
    re.I,
)

_WANT_IMPORT_PREFIX_RE = re.compile(
    r"^(?:to[- ]?read|want(?:\s+to\s+read)?|want(?:ed)?|wants?|wishlist)\s*:\s*",
    re.I,
)

_READ_LIST_HEADER_RE = re.compile(
    r"^(?:"
    r"books?\s+i(?:'|')?ve\s+read|"
    r"my\s+reads?|"
    r"reading\s+history|"
    r"read\s*list|"
    r"have\s+read|"
    r"finished(?:\s+books?)?|"
    r"completed(?:\s+books?)?"
    r")\s*:?\s*$",
    re.I,
)

_WANT_HEADER_RE = re.compile(
    r"^(?:"
    r"want(?:\s+to\s+read|\s+list|\s+books)?|"
    r"wants?\s*(?:list|to\s+read)?|"
    r"to[- ]?read(?:\s+list)?|"
    r"tbr|"
    r"wishlist|"
    r"books?\s+i\s+want\s+to\s+read|"
    r"next\s+up|"
    r"up\s+next|"
    r"reading\s+queue|"
    r"queue"
    r")\s*:?\s*$",
    re.I,
)

_BULLET_PREFIX_RE = re.compile(r"^[\-\*•]\s+")
_NUMBERED_PREFIX_RE = re.compile(r"^\d+[\.\)]\s+")
_CHECKLIST_PREFIX_RE = re.compile(
    r"^(?:"
    r"[\-\*•]\s*(?:\[[ xX]\]|☐|☑|✓|✔)\s+|"
    r"\[[ xX]\]\s+|"
    r"[☐☑✓✔]\s+"
    r")+"
)


def _section_header_kind(line: str) -> Literal["read", "want"] | None:
    """Which list a Notes section label belongs to, if any."""
    stripped = _strip_checklist_and_bullets(line).strip()
    if not stripped:
        return None
    if _READ_LIST_HEADER_RE.match(stripped):
        return "read"
    if _WANT_HEADER_RE.match(stripped):
        return "want"
    return None


def _is_import_section_header(line: str) -> bool:
    """True when a line is a Notes section label, not a book title."""
    return _section_header_kind(line) is not None


def _strip_leading_section_headers(lines: list[str]) -> list[str]:
    while lines and _is_import_section_header(lines[0]):
        lines = lines[1:]
    return lines


def _strip_want_inline_prefix(line: str) -> str:
    """Remove ``To read:`` / ``Want list:`` prefix from a single-line import."""
    return _WANT_IMPORT_PREFIX_RE.sub("", line, count=1).strip()


@dataclass
class ImportEntry:
    """One parsed row from a paste import block."""

    fragment: str
    read_note: str | None = None


@dataclass
class CombinedImportResult:
    """Parsed rows from a paste that may contain read + want sections."""

    read_entries: list[ImportEntry]
    want_entries: list[ImportEntry]
    truncated: bool = False

    @property
    def is_combined(self) -> bool:
        return bool(self.read_entries and self.want_entries)

    @property
    def total_entries(self) -> int:
        return len(self.read_entries) + len(self.want_entries)


def _checkbox_line_target(line: str) -> Literal["read", "want"] | None:
    if _CHECKED_ITEM_RE.search(line):
        return "read"
    if _UNCHECKED_ITEM_RE.search(line):
        return "want"
    return None


def import_entries_to_dicts(entries: list[ImportEntry]) -> list[dict[str, str | None]]:
    return [
        {"fragment": e.fragment, "read_note": e.read_note}
        for e in entries
    ]


def parse_combined_import(user_msg: str) -> CombinedImportResult:
    """
    Parse a paste block, routing rows to read vs want by section header
    (HAVE READ / WANT TO READ) or per-line checkbox ([x] vs [ ]).
    """
    text = (user_msg or "").strip()
    if not text:
        return CombinedImportResult([], [], False)

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    if len(lines) == 1 and re.search(r",|;", lines[0]):
        from app.title_list_parse import split_title_segments

        target: Literal["read", "want"] = infer_import_target(text)
        body_line = _strip_want_inline_prefix(lines[0])
        entries: list[ImportEntry] = []
        seen: set[str] = set()
        for part in split_title_segments(body_line):
            entry = _entry_from_import_line(part)
            if not entry:
                continue
            key = entry.fragment.lower()
            if key in seen:
                continue
            seen.add(key)
            entries.append(entry)
        truncated = len(entries) > MAX_IMPORT_TITLES
        capped = entries[:MAX_IMPORT_TITLES]
        if target == "want":
            return CombinedImportResult([], capped, truncated)
        return CombinedImportResult(capped, [], truncated)

    if len(lines) == 1:
        body_line = _strip_want_inline_prefix(lines[0])
        entry = _entry_from_import_line(body_line)
        if not entry:
            return CombinedImportResult([], [], False)
        target = infer_import_target(text)
        if target == "want":
            return CombinedImportResult([], [entry], False)
        return CombinedImportResult([entry], [], False)

    read_entries: list[ImportEntry] = []
    want_entries: list[ImportEntry] = []
    read_seen: set[str] = set()
    want_seen: set[str] = set()
    current_section: Literal["read", "want"] | None = None

    for line in lines:
        header_kind = _section_header_kind(line)
        if header_kind is not None:
            current_section = header_kind
            continue

        entry = _entry_from_import_line(line)
        if not entry:
            continue

        target = current_section or _checkbox_line_target(line)
        if target is None:
            target = "read"

        key = entry.fragment.lower()
        if target == "read":
            if key in read_seen:
                continue
            read_seen.add(key)
            read_entries.append(entry)
        else:
            if key in want_seen:
                continue
            want_seen.add(key)
            want_entries.append(entry)

    truncated = False
    if len(read_entries) > MAX_IMPORT_TITLES:
        truncated = True
        read_entries = read_entries[:MAX_IMPORT_TITLES]
    if len(want_entries) > MAX_IMPORT_TITLES:
        truncated = True
        want_entries = want_entries[:MAX_IMPORT_TITLES]

    return CombinedImportResult(read_entries, want_entries, truncated)


def looks_like_goodreads_csv(user_msg: str) -> bool:
    """Goodreads library export — Phase 6."""
    first = (user_msg or "").strip().splitlines()[0].lower() if user_msg else ""
    return "book id" in first and "title" in first and "author" in first


def looks_like_annotated_paste(user_msg: str) -> bool:
    """
    Legacy detector — annotated Notes pastes are imported (notes saved) when
    ``parse_import_entries`` finds read_note text. Kept for tests / Phase 5 docs.
    """
    entries, _ = parse_import_entries(user_msg)
    return any(e.read_note for e in entries) and len(entries) >= 2


def annotated_paste_reply() -> str:
    return (
        "That paste looks like titles **with notes** — I can't import notes yet "
        "(coming in the next update).\n\n"
        "For now, paste **titles only**: one per line, optional *Title by Author*. "
        "You can paste up to 50 at a time."
    )


def _looks_like_multiline_book_list(text: str) -> bool:
    """True when the message is clearly a pasted title list (not a log/rec sentence)."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) < 2:
        return False
    signals = 0
    for line in lines:
        if _CHECKLIST_PREFIX_RE.match(line) or re.match(r"^[\-\*•]\s*\[[ xX]\]", line):
            signals += 1
        elif re.search(r"\sby\s", line, re.I):
            signals += 1
    return signals >= 2


def _strip_checklist_and_bullets(line: str) -> str:
    line = line.strip()
    prev = None
    while line != prev:
        prev = line
        line = _BULLET_PREFIX_RE.sub("", line)
        line = _NUMBERED_PREFIX_RE.sub("", line)
        line = _CHECKLIST_PREFIX_RE.sub("", line).strip()
    return line.strip()


def _split_line_title_and_note(line: str) -> tuple[str, str | None]:
    """Split iPhone Notes / checklist lines into title fragment and optional note."""
    line = _strip_checklist_and_bullets(line)
    if not line:
        return "", None

    if re.search(r"\s[—–]\s", line):
        head, tail = re.split(r"\s[—–]\s", line, maxsplit=1)
        note = tail.strip() if tail and len(tail.strip()) >= 4 else None
        return head.strip(), note

    m = re.match(r"^(.+?\sby\s+.+?)\s+-\s+(.+)$", line, re.I)
    if m and len(m.group(2).strip()) >= 4:
        return m.group(1).strip(), m.group(2).strip()

    m = re.match(r"^(.+?)\s+\(([^)]{4,})\)\s*$", line)
    if m:
        return m.group(1).strip(), m.group(2).strip()

    return line, None


def _entry_from_import_line(line: str) -> ImportEntry | None:
    if _is_import_section_header(line):
        return None
    from app.title_list_parse import clean_title_fragment
    from app.book_match import parse_title_author

    title_part, read_note = _split_line_title_and_note(line)
    if not title_part:
        return None
    title, author = parse_title_author(title_part)
    cleaned = clean_title_fragment(title or title_part)
    if not cleaned:
        return None
    if author and " by " in title_part.lower():
        fragment = f"{cleaned} by {author}"
    else:
        fragment = cleaned
    return ImportEntry(fragment=fragment, read_note=read_note)


_CHECKED_ITEM_RE = re.compile(r"\[[xX]\]")
_UNCHECKED_ITEM_RE = re.compile(r"\[\s\]")


def _checklist_import_target(user_msg: str) -> Literal["read", "want"] | None:
    """iPhone Notes: checked [x] → read history, unchecked [ ] → want list."""
    lines = [ln for ln in (user_msg or "").splitlines() if ln.strip()]
    checked = sum(1 for ln in lines if _CHECKED_ITEM_RE.search(ln))
    unchecked = sum(1 for ln in lines if _UNCHECKED_ITEM_RE.search(ln))
    if checked >= 1 and unchecked >= 1:
        return None
    if checked >= 2:
        return "read"
    if unchecked >= 2:
        return "want"
    return None


def infer_import_target(user_msg: str) -> Literal["read", "want"]:
    text = (user_msg or "").strip()
    lower = text.lower()
    first_line = lower.splitlines()[0].strip() if lower else ""
    first_stripped = _strip_checklist_and_bullets(first_line).strip()

    checklist_target = _checklist_import_target(text)
    if checklist_target:
        return checklist_target

    if _READ_LIST_HEADER_RE.match(first_stripped):
        return "read"
    if _WANT_HEADER_RE.match(first_stripped):
        return "want"
    if _WANT_IMPORT_PREFIX_RE.match(first_line):
        return "want"
    if re.search(r"\b(?:want list|wishlist|tbr)\b", first_line):
        return "want"
    return "read"


def parse_import_entries(user_msg: str) -> tuple[list[ImportEntry], bool]:
    """Parse a paste block into import rows (single-list legacy API)."""
    combined = parse_combined_import(user_msg)
    if combined.read_entries and not combined.want_entries:
        return combined.read_entries, combined.truncated
    if combined.want_entries and not combined.read_entries:
        return combined.want_entries, combined.truncated
    if combined.is_combined:
        target = infer_import_target(user_msg)
        entries = combined.read_entries if target == "read" else combined.want_entries
        return entries, combined.truncated
    return [], combined.truncated


def parse_plain_import_titles(user_msg: str) -> tuple[list[str], bool]:
    """Extract title fragments from a plain paste block."""
    entries, truncated = parse_import_entries(user_msg)
    return [e.fragment for e in entries], truncated


def looks_like_paste_import(user_msg: str) -> bool:
    """Multiline title paste or 3+ comma-separated titles — no rec/discuss/list verbs."""
    from app.find_book_utils import looks_like_find_book_request
    from app.list_utils import looks_like_list_request

    text = (user_msg or "").strip()
    if not text or looks_like_greeting(text):
        return False
    if looks_like_list_request(text):
        return False
    if looks_like_goodreads_csv(text):
        return False
    multiline_list = _looks_like_multiline_book_list(text)
    if looks_like_find_book_request(text) and not multiline_list:
        return False
    if not multiline_list and _IMPORT_EXCLUDE_RE.search(text):
        return False

    entries, _ = parse_import_entries(text)
    combined = parse_combined_import(text)
    if combined.total_entries >= 2:
        return True
    if len(entries) >= 2:
        return True
    if re.search(r",|;", text):
        return len(entries) >= 3
    return False
