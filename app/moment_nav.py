"""M1.74 Phase 3 — persistent jobs keyboard + two-step Add books hub."""

from __future__ import annotations

import re
from typing import Any, Literal

from app.store import Store
from app.telegram_keyboards import inline_button, inline_keyboard

BTN_WHAT_NEXT = "What next?"
BTN_MY_BOOKS = "My books"
BTN_ADD_BOOKS = "Add books"

ADD_BOOKS_CALLBACK_PREFIX = "ab:"
CaptureDestination = Literal["want", "read"]
CaptureMode = Literal["title", "paste", "photo"]

# profile_json payload: {"destination": "want"|"read", "mode": "title"|"paste"|"photo"|null}
PENDING_CAPTURE_KEY = "pending_capture"

_WHAT_NEXT_AGENT_MSG = "what should I read next?"

_DEST_HUB_TEXT = (
    "**Add books** — where should they go?\n\n"
    "Pick a list first, then how you’ll capture."
)

_METHOD_HUB_WANT = (
    "Adding to **Want (TBR)**.\n\n"
    "How do you want to capture?"
)

_METHOD_HUB_READ = (
    "Adding to **Already Read**.\n\n"
    "How do you want to capture?"
)

_PHOTO_PROMPT_WANT = (
    "Send a **photo** of a shelf, cover, or reading app — "
    "confirmed titles go on your **want list**."
)

_PHOTO_PROMPT_READ = (
    "Send a **photo** of a shelf, cover, or reading app — "
    "confirmed titles go on your **read list**."
)

_TITLE_PROMPT_WANT = (
    "Type a title (and author if you know it) for your **want list**, "
    "e.g. *The Master and Margarita by Mikhail Bulgakov*"
)

_TITLE_PROMPT_READ = (
    "Type a title (and author if you know it) for your **read list**, "
    "e.g. *The Martian by Andy Weir*"
)

_PASTE_PROMPT_WANT = (
    "Paste your list in the next message — I'll save titles to your **want list** "
    "(Notes / Goodreads / messy list)."
)

_PASTE_PROMPT_READ = (
    "Paste your list in the next message — I'll save titles to your **read list** "
    "(Notes / Goodreads / messy list)."
)

_MY_BOOKS_STUB = (
    "**My books** shelf browse is next.\n\n"
    "For now open a card with *show [title]* "
    "(e.g. *show Anathem*), or tap **Open card** after adding a book."
)


def main_jobs_keyboard() -> dict[str, Any]:
    """Persistent reply keyboard for episodic turning points.

    Note: Telegram still lets the user hide this when focusing the text field.
    ``is_persistent`` asks clients to restore it when the system keyboard closes,
    but Desktop often ignores that — bot menu commands are the durable fallback.
    """
    return {
        "keyboard": [
            [
                {"text": BTN_WHAT_NEXT},
                {"text": BTN_MY_BOOKS},
                {"text": BTN_ADD_BOOKS},
            ]
        ],
        "resize_keyboard": True,
        "is_persistent": True,
        "one_time_keyboard": False,
        "input_field_placeholder": "What next? · My books · Add books",
    }


def jobs_bot_commands() -> list[dict[str, str]]:
    """Always-available Menu (/) commands — survive reply-keyboard dismiss."""
    return [
        {"command": "whatnext", "description": "What should I read next?"},
        {"command": "mybooks", "description": "Browse Want / Read lists"},
        {"command": "addbooks", "description": "Add books (photo, title, paste)"},
        {"command": "whispers", "description": "Open unread whisper inbox"},
    ]


_JOBS_COMMAND_RE = re.compile(
    r"^/(whatnext|mybooks|addbooks)(?:@\w+)?(?:\s.*)?$",
    re.I,
)

_JOBS_COMMAND_TO_BTN = {
    "whatnext": BTN_WHAT_NEXT,
    "mybooks": BTN_MY_BOOKS,
    "addbooks": BTN_ADD_BOOKS,
}


def normalize_jobs_nav_text(text: str) -> str | None:
    """Map reply-keyboard taps and /commands to a jobs button label."""
    t = (text or "").strip()
    if t in {BTN_WHAT_NEXT, BTN_MY_BOOKS, BTN_ADD_BOOKS}:
        return t
    m = _JOBS_COMMAND_RE.match(t)
    if not m:
        return None
    return _JOBS_COMMAND_TO_BTN[m.group(1).lower()]


def is_main_nav_button(text: str) -> bool:
    return normalize_jobs_nav_text(text) is not None


def add_books_destination_keyboard() -> dict[str, Any]:
    """Step 1 — Want vs Already Read (no Cancel; tap Add books again to restart)."""
    return inline_keyboard(
        [
            [
                inline_button(
                    "Want (TBR)",
                    callback_data=f"{ADD_BOOKS_CALLBACK_PREFIX}dest:want",
                ),
                inline_button(
                    "Already Read",
                    callback_data=f"{ADD_BOOKS_CALLBACK_PREFIX}dest:read",
                ),
            ],
        ]
    )


def add_books_method_keyboard(destination: CaptureDestination) -> dict[str, Any]:
    """Step 2 — capture method on one row (destination already chosen)."""
    return inline_keyboard(
        [
            [
                inline_button(
                    "Photo",
                    callback_data=f"{ADD_BOOKS_CALLBACK_PREFIX}method:photo",
                ),
                inline_button(
                    "Title & Author",
                    callback_data=f"{ADD_BOOKS_CALLBACK_PREFIX}method:title",
                ),
                inline_button(
                    "Paste list",
                    callback_data=f"{ADD_BOOKS_CALLBACK_PREFIX}method:paste",
                ),
            ],
        ]
    )


def add_books_hub_message() -> str:
    return _DEST_HUB_TEXT


def add_books_method_message(destination: CaptureDestination) -> str:
    return _METHOD_HUB_WANT if destination == "want" else _METHOD_HUB_READ


# Backward-compatible alias used by older call sites / tests.
def add_books_hub_keyboard() -> dict[str, Any]:
    return add_books_destination_keyboard()


def parse_add_books_callback(data: str) -> str | None:
    """Return action token: dest:want|dest:read|method:photo|…|back|cancel."""
    raw = (data or "").strip()
    if not raw.startswith(ADD_BOOKS_CALLBACK_PREFIX):
        return None
    action = raw[len(ADD_BOOKS_CALLBACK_PREFIX) :]
    allowed = {
        "dest:want",
        "dest:read",
        "method:photo",
        "method:title",
        "method:paste",
        "back",
        "cancel",
        # legacy one-step actions (map in handler)
        "photo",
        "title",
        "paste",
    }
    if action in allowed:
        return action
    return None


def what_next_agent_message() -> str:
    return _WHAT_NEXT_AGENT_MSG


def my_books_stub_message() -> str:
    return _MY_BOOKS_STUB


def capture_prompt(mode: CaptureMode, destination: CaptureDestination) -> str:
    if mode == "photo":
        return _PHOTO_PROMPT_WANT if destination == "want" else _PHOTO_PROMPT_READ
    if mode == "title":
        return _TITLE_PROMPT_WANT if destination == "want" else _TITLE_PROMPT_READ
    return _PASTE_PROMPT_WANT if destination == "want" else _PASTE_PROMPT_READ


def destination_label(destination: CaptureDestination) -> str:
    return "want list" if destination == "want" else "read list"


async def get_pending_capture(store: Store, phone: str) -> dict[str, Any] | None:
    user = await store.get_or_create_user(phone)
    raw = (user.get("profile_json") or {}).get(PENDING_CAPTURE_KEY)
    if not isinstance(raw, dict):
        # Migrate legacy string mode → want + mode
        legacy = (user.get("profile_json") or {}).get("pending_capture_mode")
        if legacy in {"title", "paste", "photo"}:
            return {"destination": "want", "mode": legacy}
        return None
    dest = raw.get("destination")
    mode = raw.get("mode")
    if dest not in {"want", "read"}:
        return None
    if mode is not None and mode not in {"title", "paste", "photo"}:
        mode = None
    return {"destination": dest, "mode": mode}


_MODE_UNSET = object()


async def set_pending_capture(
    store: Store,
    phone: str,
    *,
    destination: CaptureDestination | None = None,
    mode: CaptureMode | None | object = _MODE_UNSET,
    clear: bool = False,
) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    profile.pop("pending_capture_mode", None)  # drop legacy key
    if clear:
        profile.pop(PENDING_CAPTURE_KEY, None)
        await store.update_profile(phone, profile)
        return

    current = await get_pending_capture(store, phone) or {}
    dest = destination or current.get("destination") or "want"
    # Explicit mode=None clears capture method; omit mode to keep current.
    if mode is _MODE_UNSET:
        next_mode = current.get("mode")
    else:
        next_mode = mode
    profile[PENDING_CAPTURE_KEY] = {
        "destination": dest,
        "mode": next_mode,
    }
    await store.update_profile(phone, profile)


async def clear_pending_capture(store: Store, phone: str) -> None:
    await set_pending_capture(store, phone, clear=True)


# Compat aliases for older imports
async def get_pending_capture_mode(store: Store, phone: str) -> CaptureMode | None:
    pending = await get_pending_capture(store, phone)
    if not pending:
        return None
    mode = pending.get("mode")
    return mode if mode in {"title", "paste", "photo"} else None


async def set_pending_capture_mode(
    store: Store,
    phone: str,
    mode: CaptureMode | None,
) -> None:
    if mode is None:
        pending = await get_pending_capture(store, phone)
        if pending and pending.get("destination"):
            await set_pending_capture(
                store, phone, destination=pending["destination"], mode=None
            )
        else:
            await clear_pending_capture(store, phone)
        return
    await set_pending_capture(store, phone, mode=mode)


async def clear_pending_capture_mode(store: Store, phone: str) -> None:
    await clear_pending_capture(store, phone)


def title_capture_to_agent_message(
    user_text: str,
    *,
    destination: CaptureDestination = "want",
) -> str:
    """Turn a title-capture reply into add-want or log-read utterance."""
    text = (user_text or "").strip()
    if not text:
        return "add " if destination == "want" else "I finished "
    lower = text.casefold()
    if destination == "want":
        if lower.startswith(("add ", "save ", "put ")):
            return text
        return f"add {text}"
    # read list
    if lower.startswith(
        ("i finished ", "i've finished ", "finished ", "i read ", "log ")
    ):
        return text
    return f"I finished {text}"


_READ_SECTION_HEADER_RE = re.compile(
    r"^(?:"
    r"have\s+read|already\s+read|finished(?:\s+reading)?|reading\s+history|"
    r"books?\s+i(?:'ve|\s+have)?\s+read|read\s*list|read\s*:"
    r")\b",
    re.I,
)
_WANT_SECTION_HEADER_RE = re.compile(
    r"^(?:"
    r"want(?:\s+to\s+read)?|tbr|to-read|to\s+read|wishlist|want\s*list|want\s*:"
    r")\b",
    re.I,
)


def looks_like_non_book_capture_text(user_text: str) -> bool:
    """True when Add-books capture should NOT treat the message as a title/list.

    Prevents discuss / justify / decide phrases from being forced into
    ``I finished …`` or paste-import title rows.
    """
    text = (user_text or "").strip()
    if not text:
        return False
    from app.discuss_utils import (
        looks_like_justify_prior_pick,
        looks_like_saved_book_discuss_query,
    )
    from app.memory_retrieve import looks_like_memory_discuss_query

    if looks_like_justify_prior_pick(text):
        return True
    if looks_like_memory_discuss_query(text):
        return True
    if looks_like_saved_book_discuss_query(text):
        return True
    if is_main_nav_button(text):
        return True
    lower = text.casefold()
    if re.search(r"\bwhy do you think i(?:['’]ll| will) like\b", lower):
        return True
    if re.search(r"\bgiven my (?:previous |prior )?read", lower):
        return True
    # Apostrophe optional — Telegram often delivers "Im in between" without it.
    if re.search(r"\bi(?:['’]?m| am) in between\b", lower):
        return True
    if re.search(r"\bwhat (?:should i read|next)\b", lower):
        return True
    if re.search(r"\btell me more\b", lower):
        return True
    return False


def paste_capture_to_agent_message(
    user_text: str,
    *,
    destination: CaptureDestination,
) -> str:
    """Force paste routing with an explicit section header when missing."""
    text = (user_text or "").strip()
    if not text:
        return "Want to read:\n" if destination == "want" else "Have read:\n"
    first = text.splitlines()[0].strip()
    if destination == "want":
        if _WANT_SECTION_HEADER_RE.match(first):
            return text
        return f"Want to read:\n{text}"
    if _READ_SECTION_HEADER_RE.match(first):
        return text
    return f"Have read:\n{text}"


def attach_main_keyboard_if_needed(
    reply_markup: dict[str, Any] | None,
) -> dict[str, Any]:
    """Keep the jobs bar on chat text replies.

    Telegram allows only one ``reply_markup`` per message. Reply keyboards
    (jobs bar / Choose friend) win for text replies. Inline-only markups are
    *not* returned here — callers that need inline should send them on a
    separate message, then call ``reattach_jobs_keyboard``.
    """
    if reply_markup and "keyboard" in reply_markup:
        return reply_markup
    return main_jobs_keyboard()


async def reattach_jobs_keyboard(
    chat_id: int | str,
    *,
    send_message_fn: Any | None = None,
    delete_message_fn: Any | None = None,
) -> None:
    """No-op — do not send placeholder messages after inline-only sends.

    Telegram cannot attach a reply keyboard on the same message as an inline
    keyboard. We used to send a ``·`` / ``.`` just to reattach the jobs bar;
    that flickered in chat (even when immediately deleted). Rely on
    ``is_persistent`` from the last real jobs-keyboard message instead.
    """
    del chat_id, send_message_fn, delete_message_fn
