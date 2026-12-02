"""Onboarding welcome copy and first-contact helpers (M1.68)."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Literal

from app.paste_import import (
    MAX_IMPORT_TITLES,
    CombinedImportResult,
    ImportEntry,
    format_uncertain_import_note,
    import_entries_to_dicts,
    infer_import_target,
    looks_like_annotated_paste,
    looks_like_goodreads_csv,
    looks_like_paste_import,
    parse_combined_import,
    parse_import_entries,
    parse_plain_import_titles,
)
from app.store import Store

WelcomeVariant = Literal["default", "returning", "after_import", "whisper"]

ONBOARDING_WELCOME_SENT_KEY = "onboarding_welcome_sent_at"

# Shown in Telegram under "What can this bot do?" before the user taps Start.
TELEGRAM_BOT_ABOUT = (
    "Hello book enthusiasts! This bot is a beta version of TomeWhisperer: "
    "a pocket sized librarian that acts as your reading memory and helps you "
    "find your next best read."
)

_WELCOME_DEFAULT = """\
Hi — I'm **TomeWhisperer**, your book confidant. I remember what you've read, what you want to read, and why — your **reading memory** in one place.

• **Import** — paste **anything messy** from Notes, or **send a photo / screenshot** of a shelf, cover, or reading app. Messy is fine.
• **Remember** — ask why you saved a book, who recommended it, or what you thought — I cite your notes and friends.
• **Whisper** — send a pick to a friend with a personal note (*whisper second to a friend* on Telegram).
• **Decide** — pick from **your backlog** using your saved notes.
• **Discuss** — go deeper on any book: themes, tone, fit — including picks I just suggested.
• **Find** — when you're ready to read, get Libby, Kindle, audiobook, and buy links for any title.
• **Your lists** — ask *list read books* or *list want books* / *list my TBR* anytime to see what's on your shelf.

To get started, **paste a list from Notes**, or log a finished book — e.g. *I loved Project Hail Mary because the humor*.

**Try these (copy & paste):**
• *list read books*
• *list want books* *(or list my TBR)*
• *recommend from my backlog*
• *why did I save [title]?*
• *who recommended [title]?*
• *what did I think about [title]?*
• *recommend something new*
• *help me find #1* *(after a pick)*"""

_WELCOME_RETURNING = (
    "Welcome back — paste a list to refresh your memory, log a finished book, "
    "or ask *why did I save [title]?* / *who recommended [title]?*. "
    "Say *help* for more."
)

_GREETING_RE = re.compile(
    r"^(?:/start(?:@\w+)?|start|hi|hello|hey|howdy|yo|sup)[!.?\s]*$",
    re.I,
)

_START_COMMAND_RE = re.compile(r"^/start(?:@\w+)?(?:\s|$)", re.I)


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
    book_author: str = "",
    sender_note: str = "",
    count: int = 0,
    list_type: str = "read",
    parsed_count: int | None = None,
    skipped_count: int = 0,
    notes_count: int = 0,
    custom_count: int = 0,
    custom_titles: list[str] | None = None,
    truncated: bool = False,
    skipped_titles: list[str] | None = None,
    include_follow_up: bool = True,
) -> str:
    """Return onboarding copy for the given variant."""
    if variant == "default":
        return _WELCOME_DEFAULT
    if variant == "returning":
        return _WELCOME_RETURNING
    if variant == "whisper":
        return _format_whisper_welcome(
            sender_name=sender_name,
            book_title=book_title,
            book_author=book_author,
            sender_note=sender_note,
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
            skipped_titles=skipped_titles,
            include_follow_up=include_follow_up,
        )
    return _WELCOME_DEFAULT


def _format_whisper_welcome(
    *,
    sender_name: str = "",
    book_title: str = "",
    book_author: str = "",
    sender_note: str = "",
) -> str:
    sender = sender_name.strip() or "A friend"
    title = book_title.strip() or "this book"
    author = book_author.strip()
    note = sender_note.strip()

    if author:
        intro = f"Hi — I'm **TomeWhisperer**. *{sender}* whispered *{title}* by *{author}* to you."
    else:
        intro = f"Hi — I'm **TomeWhisperer**. *{sender}* whispered *{title}* to you."

    parts = [intro]
    if note:
        parts.append(f"*{sender}* thinks you'll like it because {note}.")
    parts.append(
        "Discuss it, find where to get it, or ask for something similar. "
        "Paste books you've read anytime — I'll build your reading memory "
        "and help you decide what to read next."
    )
    return "\n\n".join(parts)


_IMPORT_FOLLOW_UP = """\
You can paste want or read lists anytime.

**What would you like to do next?**
• *recommend from my backlog*
• *why did I save [title]?*
• *who recommended [title]?*
• *what did I think about [title]?*
• *recommend something new*
• *help me find #1* *(after a pick)*"""

_IMPORT_SPLIT_WANT_NUDGE = (
    "If you still have a **want-to-read** section, paste it next — "
    "I'll keep this window open ~90 seconds."
)


def import_confirmation_follow_up() -> str:
    """Shared closing prompt after a successful import (single or combined)."""
    return _IMPORT_FOLLOW_UP


def import_split_want_nudge() -> str:
    """Shown only for true HAVE→WANT split-paste sessions."""
    return _IMPORT_SPLIT_WANT_NUDGE


def _format_book_name_list(titles: list[str], *, max_show: int = 5) -> str:
    if not titles:
        return ""
    head = titles[:max_show]
    formatted = ", ".join(f"*{t}*" for t in head)
    if len(titles) > max_show:
        formatted += f" (+{len(titles) - max_show} more)"
    return formatted


def _format_skip_line(
    skipped_count: int,
    label: str,
    skipped_titles: list[str] | None,
) -> str:
    noun = "title" if skipped_count == 1 else "titles"
    line = f"{skipped_count} {noun} already on your {label}"
    names = _format_book_name_list(skipped_titles or [])
    if names:
        return f"{line} (skipped: {names})."
    return f"{line} (skipped)."


def _format_custom_catalog_line(
    custom_count: int,
    custom_titles: list[str] | None,
) -> str:
    named = custom_titles or []
    if named:
        titles = _format_book_name_list(named)
        return f"{custom_count} weren't in my catalog but I saved them anyway: {titles}."
    return f"{custom_count} weren't in my catalog but I saved them anyway."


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
    skipped_titles: list[str] | None = None,
    include_follow_up: bool = True,
) -> str:
    """Confirmation block for one list (read or want). Combined imports join two blocks."""
    label = "read list" if list_type != "want" else "want list"
    section: list[str] = []
    parsed = parsed_count if parsed_count is not None else count + skipped_count

    if truncated and count > 0:
        section.append(
            f"Imported first {MAX_IMPORT_TITLES} books — paste again to add more."
        )

    if count == 0:
        if skipped_count > 0 and parsed > 0 and skipped_count >= parsed:
            noun = "title" if parsed == 1 else "titles"
            if notes_count > 0:
                # D7: note-only updates lead with notes, not "nothing new".
                note_noun = "book" if notes_count == 1 else "books"
                line = (
                    f"All {parsed} {noun} were already in Reading Memory "
                    f"({label}) — only saved personal notes on {notes_count} {note_noun}"
                )
                names = _format_book_name_list(skipped_titles or [])
                if names:
                    section.append(f"{line} (skipped: {names}).")
                else:
                    section.append(f"{line}.")
            else:
                line = (
                    f"All {parsed} {noun} were already in Reading Memory "
                    f"({label}) — nothing new added"
                )
                names = _format_book_name_list(skipped_titles or [])
                if names:
                    section.append(f"{line} (skipped: {names}).")
                else:
                    section.append(f"{line}.")
        elif skipped_count > 0:
            section.append(_format_skip_line(skipped_count, label, skipped_titles))
            section.append(f"No new books were added to Reading Memory ({label}).")
        else:
            section.append(f"No new books were added to Reading Memory ({label}).")
    elif parsed_count is not None and parsed_count != count:
        section.append(
            f"Parsed {parsed_count} titles — added {count} to Reading Memory ({label})."
        )
        if skipped_count > 0:
            section.append(_format_skip_line(skipped_count, label, skipped_titles))
    else:
        section.append(f"Added {count} book(s) to Reading Memory ({label}).")
        if skipped_count > 0:
            section.append(_format_skip_line(skipped_count, label, skipped_titles))

    if count > 0 and custom_count > 0:
        section.append(_format_custom_catalog_line(custom_count, custom_titles))

    # Note-only path already named notes in the lead line — avoid a second notes sentence.
    note_already_in_lead = (
        count == 0
        and notes_count > 0
        and skipped_count > 0
        and parsed > 0
        and skipped_count >= parsed
    )
    if notes_count > 0 and not note_already_in_lead:
        noun = "book" if notes_count == 1 else "books"
        section.append(f"Saved personal notes on {notes_count} {noun}.")

    body = "\n".join(section)
    # D5: menu after adds, note-only saves, or "already in memory" confirms.
    show_follow_up = include_follow_up and (
        count > 0 or notes_count > 0 or skipped_count > 0
    )
    if show_follow_up:
        return f"{body}\n\n{_IMPORT_FOLLOW_UP}" if body else _IMPORT_FOLLOW_UP
    return body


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


__all__ = [
    "CombinedImportResult",
    "ImportEntry",
    "MAX_IMPORT_TITLES",
    "format_import_confirmation",
    "format_uncertain_import_note",
    "import_confirmation_follow_up",
    "import_split_want_nudge",
    "import_entries_to_dicts",
    "infer_import_target",
    "is_new_user",
    "is_start_command",
    "looks_like_annotated_paste",
    "looks_like_goodreads_csv",
    "looks_like_greeting",
    "looks_like_paste_import",
    "mark_welcome_sent",
    "normalize_telegram_start",
    "parse_combined_import",
    "parse_import_entries",
    "parse_plain_import_titles",
    "render_welcome",
    "resolve_welcome_routing",
    "welcome_was_sent",
]
