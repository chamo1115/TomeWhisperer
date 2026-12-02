"""Whisper recipient redeem — deep link, Add to TBR, welcome (M1.696 Phase 4.1).

M1.91.E1 (PP18): when the book is already on the recipient's want list, show
confirm-add-perspective (Yes/No) instead of "Add to TBR".
"""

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
WHISPER_MEM_YES_CALLBACK_PREFIX = "whisper_mem_yes:"
WHISPER_MEM_NO_CALLBACK_PREFIX = "whisper_mem_no:"

from app.onboarding import import_confirmation_follow_up


def _redeem_next_steps() -> str:
    return "\n\n" + import_confirmation_follow_up()


class WhisperRedeemStatus(str, Enum):
    ADDED = "added"
    ALREADY_WANT = "already_want"
    ON_READ_LIST = "on_read_list"
    INVALID = "invalid"
    EXPIRED = "expired"
    ALREADY_REDEEMED = "already_redeemed"
    DECLINED = "declined"


class WhisperCardKind(str, Enum):
    """Which CTA to show on the redeem card (M1.91.E1 / PP18)."""

    ADD_TBR = "add_tbr"
    ADD_PERSPECTIVE = "add_perspective"  # already on want
    KEEP_ON_READ = "keep_on_read"  # already finished


@dataclass(frozen=True)
class WhisperRedeemView:
    """Card shown before the recipient confirms (Add to TBR or Yes/No)."""

    card_text: str
    reply_markup: dict[str, Any]
    token: str
    card_kind: WhisperCardKind = WhisperCardKind.ADD_TBR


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


def whisper_mem_yes_callback_data(token: str) -> str:
    return f"{WHISPER_MEM_YES_CALLBACK_PREFIX}{token.strip()}"


def whisper_mem_no_callback_data(token: str) -> str:
    return f"{WHISPER_MEM_NO_CALLBACK_PREFIX}{token.strip()}"


def parse_whisper_tbr_callback(data: str) -> str | None:
    raw = (data or "").strip()
    if not raw.startswith(WHISPER_TBR_CALLBACK_PREFIX):
        return None
    token = raw[len(WHISPER_TBR_CALLBACK_PREFIX) :].strip()
    return token or None


def parse_whisper_mem_yes_callback(data: str) -> str | None:
    raw = (data or "").strip()
    if not raw.startswith(WHISPER_MEM_YES_CALLBACK_PREFIX):
        return None
    token = raw[len(WHISPER_MEM_YES_CALLBACK_PREFIX) :].strip()
    return token or None


def parse_whisper_mem_no_callback(data: str) -> str | None:
    raw = (data or "").strip()
    if not raw.startswith(WHISPER_MEM_NO_CALLBACK_PREFIX):
        return None
    token = raw[len(WHISPER_MEM_NO_CALLBACK_PREFIX) :].strip()
    return token or None


def render_whisper_redeem_card_text(
    whisper: dict[str, Any],
    *,
    title: str,
    author: str | None,
    card_kind: WhisperCardKind = WhisperCardKind.ADD_TBR,
) -> str:
    sender = str(whisper.get("sender_display_name") or "A friend").strip()
    note = str(whisper.get("sender_note") or "").strip()
    author_line = f" by {author}" if author else ""

    if card_kind == WhisperCardKind.ADD_PERSPECTIVE:
        if note:
            reason_line = f"*{sender}* thinks you should read it because _{note}_."
        else:
            reason_line = f"*{sender}* thinks you should read it."
        return "\n".join(
            [
                f"*{title}* is already on your Want list.",
                "",
                reason_line,
                "",
                "Tap **Add** to save this to Reading Memory, or **Skip**.",
            ]
        )

    if card_kind == WhisperCardKind.KEEP_ON_READ:
        if note:
            reason_line = f"*{sender}* also recommended it because _{note}_."
        else:
            reason_line = f"*{sender}* also recommended it."
        return "\n".join(
            [
                f"You've already read *{title}*{author_line}.",
                "",
                reason_line,
                "",
                "Tap **Add** to save this note to Reading Memory, or **Skip**.",
            ]
        )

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
            "Tap **Add** to save it, or **Skip**.",
        ]
    )
    return "\n".join(lines)


def whisper_redeem_inline_keyboard(token: str) -> dict[str, Any]:
    return inline_keyboard(
        [[inline_button("Add to TBR", callback_data=whisper_tbr_callback_data(token))]]
    )


def whisper_perspective_inline_keyboard(token: str) -> dict[str, Any]:
    """Yes / No for already-on-list perspective confirm (PP18)."""
    return inline_keyboard(
        [
            [
                inline_button("Yes", callback_data=whisper_mem_yes_callback_data(token)),
                inline_button("No", callback_data=whisper_mem_no_callback_data(token)),
            ]
        ]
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
    if status == WhisperRedeemStatus.DECLINED:
        return "Okay — I won't add that recommendation to your Reading Memory."
    return "Something went wrong with that whisper link — please try again."


async def _recipient_list_status(
    store: Store,
    recipient_phone: str,
    whisper: dict[str, Any],
    *,
    title: str,
    author: str | None,
) -> Literal["none", "want", "read"]:
    """Where the whisper title sits on the recipient's shelves."""
    book_id = whisper.get("book_id")
    if book_id is not None:
        if await store.is_on_read_list(recipient_phone, int(book_id)):
            return "read"
        if await store.is_on_want_list(recipient_phone, int(book_id)):
            return "want"
        book = await store.get_book_by_id(int(book_id))
        if book:
            bt = str(book.get("title") or title)
            ba = str(book.get("author") or author or "").strip() or None
            if await store.has_read_title(recipient_phone, bt, ba):
                return "read"
            if await store.has_want_title(recipient_phone, bt, ba):
                return "want"
        return "none"

    if await store.has_read_title(recipient_phone, title, author):
        return "read"
    if await store.has_want_title(recipient_phone, title, author):
        return "want"
    return "none"


async def build_whisper_redeem_view(
    store: Store,
    token: str,
    *,
    recipient_phone: str | None = None,
) -> WhisperRedeemView | None:
    whisper = await get_book_whisper_by_token(store, token)
    if whisper is None:
        return None
    if is_whisper_redeemed(whisper):
        return None
    if is_whisper_expired(whisper):
        return None

    title, author = await resolve_whisper_title_author(store, whisper)
    card_kind = WhisperCardKind.ADD_TBR
    if recipient_phone:
        status = await _recipient_list_status(
            store, recipient_phone, whisper, title=title, author=author
        )
        if status == "want":
            card_kind = WhisperCardKind.ADD_PERSPECTIVE
        elif status == "read":
            card_kind = WhisperCardKind.KEEP_ON_READ

    card = render_whisper_redeem_card_text(
        whisper, title=title, author=author, card_kind=card_kind
    )
    # Always two CTAs — Add is smart (shelf vs memory-only); Skip dismisses.
    from app.whisper_inbox import whisper_inbox_item_keyboard

    return WhisperRedeemView(
        card_text=card,
        reply_markup=whisper_inbox_item_keyboard(token),
        token=token,
        card_kind=card_kind,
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
        return f"Added *{title}* to Reading Memory.{_redeem_next_steps()}"
    if status == WhisperRedeemStatus.ALREADY_WANT:
        return (
            f"*{title}* was already in Reading Memory — "
            f"kept this whisper as another source.{_redeem_next_steps()}"
        )
    if status == WhisperRedeemStatus.ON_READ_LIST:
        return (
            f"You've already read *{title}* — "
            f"kept this whisper in Reading Memory.{_redeem_next_steps()}"
        )
    if status == WhisperRedeemStatus.DECLINED:
        return whisper_redeem_error_message(WhisperRedeemStatus.DECLINED)
    return ""


def _whisper_provenance_metadata(
    *,
    sender_name: str,
    sender_note: str,
) -> dict[str, Any]:
    from app.provenance import provenance_event_metadata, provenance_from_whisper

    prov = provenance_from_whisper(
        sender_name=sender_name,
        sender_note=sender_note or None,
    )
    return provenance_event_metadata(prov)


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
    # Always denormalize title/author so "What did X recommend?" works even if
    # catalog ids drift across books vs books_ol cutovers.
    custom_title = str(whisper.get("custom_title") or title or "").strip() or None
    custom_author = str(whisper.get("custom_author") or author or "").strip() or None

    message = sender_note.strip() or f"Whispered *{title}* to you."
    meta = _whisper_provenance_metadata(
        sender_name=sender_name, sender_note=sender_note
    )
    if write_friend_rec:
        await store.insert_friend_recommendation(
            sender_phone=sender_phone,
            receiver_phone=recipient_phone,
            book_id=int(book_id) if book_id is not None else None,
            custom_title=custom_title,
            custom_author=custom_author,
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
            metadata=meta,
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


async def decline_whisper(
    store: Store,
    token: str,
    *,
    recipient_phone: str,
) -> WhisperRedeemResult:
    """Mark whisper handled without writing Reading Memory (PP18 No)."""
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

    await mark_whisper_redeemed(store, token, redeemed_by_user_id=recipient_phone)
    return WhisperRedeemResult(
        status=WhisperRedeemStatus.DECLINED,
        title=title,
        author=author,
        sender_name=sender_name,
        sender_note=sender_note,
        confirmation=_confirmation_for_status(
            WhisperRedeemStatus.DECLINED, title=title
        ),
    )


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
    from app.reading_events import append_want_event

    book_id = whisper.get("book_id")
    note = sender_note or None
    meta = _whisper_provenance_metadata(
        sender_name=sender_name, sender_note=sender_note
    )
    want_event_kwargs: dict[str, Any] = {
        "source": "chat",
        "book_id": int(book_id) if book_id is not None else None,
        "custom_title": whisper.get("custom_title") if book_id is None else None,
        "custom_author": whisper.get("custom_author") if book_id is None else None,
        "want_note": note,
        "metadata": meta,
    }

    if want_status == "added":
        await append_want_event(store, recipient_phone, **want_event_kwargs)
        redeem_status = WhisperRedeemStatus.ADDED
    elif want_status == "on_read_list":
        # Already finished — memory/receipts only (no second shelf copy).
        redeem_status = WhisperRedeemStatus.ON_READ_LIST
        if note:
            if book_id is not None:
                await store.merge_read_note(
                    recipient_phone, note, book_id=int(book_id)
                )
            else:
                await store.merge_read_note(
                    recipient_phone,
                    note,
                    custom_title=str(whisper.get("custom_title") or title or "").strip()
                    or None,
                )
    else:
        # Already on want — append provenance + merge note (M1.91 C4).
        redeem_status = WhisperRedeemStatus.ALREADY_WANT
        if book_id is not None:
            await store.merge_want_note(recipient_phone, note, book_id=int(book_id))
        else:
            await store.merge_want_note(
                recipient_phone,
                note,
                custom_title=str(whisper.get("custom_title") or title or "").strip()
                or None,
                custom_author=author,
            )
        await append_want_event(store, recipient_phone, **want_event_kwargs)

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
