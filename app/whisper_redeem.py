"""Whisper recipient redeem — deep link, Add to TBR, welcome (M1.696 Phase 4.1)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Literal

from app.book_whispers import (
    get_book_whisper_by_token,
    is_whisper_expired,
    is_whisper_redeemed,
    mark_whisper_redeemed,
)
from app.onboarding import mark_welcome_sent
from app.store import Store
from app.telegram_keyboards import inline_button, inline_keyboard
from app.whisper_delivery import resolve_whisper_title_author

WHISPER_START_RE = re.compile(r"^/start(?:@\w+)?\s+whisper_(.+)$", re.I)
WHISPER_TBR_CALLBACK_PREFIX = "whisper_tbr:"

_REDEEM_NEXT_STEPS = (
    "\n\nDiscuss it, find where to get it, or ask something similar. "
    "You can also paste books you've read at anytime.\n\n"
    "I'll build your reading memory and help you strategize your next reads."
)


class WhisperRedeemStatus(str, Enum):
    ADDED = "added"
    ALREADY_WANT = "already_want"
    ON_READ_LIST = "on_read_list"
    INVALID = "invalid"
    EXPIRED = "expired"
    ALREADY_REDEEMED = "already_redeemed"


@dataclass(frozen=True)
class WhisperRedeemView:
    """Card shown before the recipient taps Add to TBR."""

    card_text: str
    reply_markup: dict[str, Any]
    token: str


@dataclass(frozen=True)
class WhisperRedeemResult:
    status: WhisperRedeemStatus
    title: str
    author: str | None = None
    sender_name: str = ""
    sender_note: str = ""
    confirmation: str = ""
    welcome: str = ""


def parse_whisper_start_token(text: str) -> str | None:
    """Extract token from `/start whisper_{token}` (Telegram deep link)."""
    match = WHISPER_START_RE.match((text or "").strip())
    if not match:
        return None
    token = match.group(1).strip()
    return token or None


def whisper_tbr_callback_data(token: str) -> str:
    return f"{WHISPER_TBR_CALLBACK_PREFIX}{token.strip()}"


def parse_whisper_tbr_callback(data: str) -> str | None:
    raw = (data or "").strip()
    if not raw.startswith(WHISPER_TBR_CALLBACK_PREFIX):
        return None
    token = raw[len(WHISPER_TBR_CALLBACK_PREFIX) :].strip()
    return token or None


def render_whisper_redeem_card_text(
    whisper: dict[str, Any],
    *,
    title: str,
    author: str | None,
) -> str:
    sender = str(whisper.get("sender_display_name") or "A friend").strip()
    note = str(whisper.get("sender_note") or "").strip()
    author_line = f" by {author}" if author else ""
    lines = [
        f"*{sender}* whispered a book to you:",
        "",
        f"*{title}*{author_line}",
    ]
    if note:
        lines.extend(["", f"Note: _{note}_"])
    lines.extend(
        [
            "",
            "Tap **Add to TBR** below to save it to your want list.",
        ]
    )
    return "\n".join(lines)


def whisper_redeem_inline_keyboard(token: str) -> dict[str, Any]:
    return inline_keyboard(
        [[inline_button("Add to TBR", callback_data=whisper_tbr_callback_data(token))]]
    )


def whisper_redeem_error_message(status: WhisperRedeemStatus) -> str:
    if status == WhisperRedeemStatus.INVALID:
        return (
            "That whisper link isn't valid — ask your friend to send a fresh one "
            "from TomeWhisperer."
        )
    if status == WhisperRedeemStatus.EXPIRED:
        return (
            "This whisper has expired — ask your friend to whisper the book to you again."
        )
    if status == WhisperRedeemStatus.ALREADY_REDEEMED:
        return "You've already opened this whisper — check *list want books* for the title."
    return "Something went wrong with that whisper link — please try again."


async def build_whisper_redeem_view(
    store: Store,
    token: str,
) -> WhisperRedeemView | None:
    whisper = await get_book_whisper_by_token(store, token)
    if whisper is None:
        return None
    if is_whisper_redeemed(whisper):
        return None
    if is_whisper_expired(whisper):
        return None

    title, author = await resolve_whisper_title_author(store, whisper)
    card = render_whisper_redeem_card_text(whisper, title=title, author=author)
    return WhisperRedeemView(
        card_text=card,
        reply_markup=whisper_redeem_inline_keyboard(token),
        token=token,
    )


async def _add_whisper_to_want_list(
    store: Store,
    whisper: dict[str, Any],
    recipient_phone: str,
) -> Literal["added", "already_want", "on_read_list"]:
    note = str(whisper.get("sender_note") or "").strip() or None
    book_id = whisper.get("book_id")
    if book_id is not None:
        status = await store.add_to_want_list(
            recipient_phone,
            int(book_id),
            want_note=note,
        )
        return status  # type: ignore[return-value]

    title = str(whisper.get("custom_title") or "").strip()
    author = str(whisper.get("custom_author") or "").strip() or None
    if author == "Unknown":
        author = None
    if not title:
        title, author = await resolve_whisper_title_author(store, whisper)

    if await store.has_want_title(recipient_phone, title, author):
        return "already_want"
    if await store.has_read_title(recipient_phone, title, author):
        return "on_read_list"

    added = await store.add_custom_want(
        recipient_phone,
        title,
        author,
        want_note=note,
    )
    return "added" if added else "already_want"


def _confirmation_for_status(
    status: WhisperRedeemStatus,
    *,
    title: str,
) -> str:
    if status == WhisperRedeemStatus.ADDED:
        return f"Added *{title}* to your want list.{_REDEEM_NEXT_STEPS}"
    if status == WhisperRedeemStatus.ALREADY_WANT:
        return f"*{title}* is already on your want list.{_REDEEM_NEXT_STEPS}"
    if status == WhisperRedeemStatus.ON_READ_LIST:
        return f"You've already read *{title}* — nice!"
    return ""


async def record_friend_rec_memory(
    store: Store,
    whisper: dict[str, Any],
    *,
    recipient_phone: str,
    title: str,
    author: str | None,
    sender_name: str,
    sender_note: str,
    write_friend_rec: bool = True,
    write_event: bool = True,
) -> None:
    """Persist friend recommendation for memory discuss (M1.696 Phase 4.2)."""
    from app.reading_events import append_friend_rec_event

    sender_phone = str(whisper.get("sender_user_id") or "").strip()
    if not sender_phone:
        return

    book_id = whisper.get("book_id")
    custom_title = whisper.get("custom_title") if book_id is None else None
    custom_author = whisper.get("custom_author") if book_id is None else None
    if book_id is None and not custom_title:
        custom_title = title
        custom_author = author

    message = sender_note.strip() or f"Whispered *{title}* to you."
    if write_friend_rec:
        await store.insert_friend_recommendation(
            sender_phone=sender_phone,
            receiver_phone=recipient_phone,
            book_id=int(book_id) if book_id is not None else None,
            custom_title=str(custom_title).strip() if custom_title else None,
            custom_author=str(custom_author).strip() if custom_author else None,
            message=message,
        )
    if write_event:
        await append_friend_rec_event(
            store,
            recipient_phone,
            sender_phone=sender_phone,
            sender_name=sender_name,
            book_id=int(book_id) if book_id is not None else None,
            custom_title=str(custom_title).strip() if custom_title and book_id is None else None,
            custom_author=str(custom_author).strip() if custom_author and book_id is None else None,
            message=message,
        )


async def _update_redeem_profile_focus(
    store: Store,
    recipient_phone: str,
    whisper: dict[str, Any],
    *,
    title: str,
) -> None:
    """One-turn discuss/find default after whisper redeem (4.2.3)."""
    user = await store.get_or_create_user(recipient_phone)
    profile: dict[str, Any] = dict(user.get("profile_json") or {})
    book_id = whisper.get("book_id")
    if book_id is not None:
        profile["whisper_redeem_book_id"] = int(book_id)
        profile.pop("whisper_redeem_title", None)
    else:
        profile["whisper_redeem_title"] = title
        profile.pop("whisper_redeem_book_id", None)
    await store.update_profile(recipient_phone, profile)


async def redeem_whisper(
    store: Store,
    token: str,
    *,
    recipient_phone: str,
) -> WhisperRedeemResult:
    """Add whisper book to recipient want list and return confirmation + welcome copy."""
    whisper = await get_book_whisper_by_token(store, token)
    if whisper is None:
        return WhisperRedeemResult(status=WhisperRedeemStatus.INVALID, title="")

    title, author = await resolve_whisper_title_author(store, whisper)
    sender_name = str(whisper.get("sender_display_name") or "A friend").strip()
    sender_note = str(whisper.get("sender_note") or "").strip()

    if is_whisper_redeemed(whisper):
        return WhisperRedeemResult(
            status=WhisperRedeemStatus.ALREADY_REDEEMED,
            title=title,
            author=author,
            sender_name=sender_name,
            sender_note=sender_note,
        )

    if is_whisper_expired(whisper):
        return WhisperRedeemResult(
            status=WhisperRedeemStatus.EXPIRED,
            title=title,
            author=author,
            sender_name=sender_name,
            sender_note=sender_note,
        )

    want_status = await _add_whisper_to_want_list(store, whisper, recipient_phone)
    if want_status == "added":
        from app.reading_events import append_want_event

        book_id = whisper.get("book_id")
        await append_want_event(
            store,
            recipient_phone,
            source="chat",
            book_id=int(book_id) if book_id is not None else None,
            custom_title=whisper.get("custom_title") if book_id is None else None,
            custom_author=whisper.get("custom_author") if book_id is None else None,
            want_note=sender_note or None,
        )
        redeem_status = WhisperRedeemStatus.ADDED
    elif want_status == "on_read_list":
        redeem_status = WhisperRedeemStatus.ON_READ_LIST
    else:
        redeem_status = WhisperRedeemStatus.ALREADY_WANT

    await mark_whisper_redeemed(store, token, redeemed_by_user_id=recipient_phone)
    await mark_welcome_sent(store, recipient_phone)
    await record_friend_rec_memory(
        store,
        whisper,
        recipient_phone=recipient_phone,
        title=title,
        author=author,
        sender_name=sender_name,
        sender_note=sender_note,
    )
    await _update_redeem_profile_focus(store, recipient_phone, whisper, title=title)

    return WhisperRedeemResult(
        status=redeem_status,
        title=title,
        author=author,
        sender_name=sender_name,
        sender_note=sender_note,
        confirmation=_confirmation_for_status(redeem_status, title=title),
        welcome="",
    )
