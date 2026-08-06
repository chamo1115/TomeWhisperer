"""Carry import section context across Telegram split-paste chunks."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from app.paste_import import (
    ImportEntry,
    _section_header_kind,
    infer_import_target,
    looks_like_paste_import,
    parse_combined_import,
)
from app.store import Store

PENDING_IMPORT_CONTINUATION_KEY = "pending_import_continuation"
PASTE_CONTINUATION_TTL_SECONDS = 90

Section = Literal["read", "want", "reading", "maybe"]


def _entries_look_like_want_tbr(entries: list[ImportEntry]) -> bool:
    """Continuation rows with TBR-style notes — not finished-read signals."""
    if len(entries) < 2:
        return False
    for entry in entries:
        if entry.rating in (4, 5):
            return False
        note = (entry.read_note or entry.want_note or "").lower()
        if re.search(r"\b(?:finished|have read|loved|dnf|didn'?t finish)\b", note):
            return False
    return True


def resolve_continuation_section(
    pending_section: Section,
    user_msg: str,
) -> Section:
    """
    Pick the shelf for a follow-up chunk that lost its section header.

    If the prior chunk ended in read but this chunk looks like TBR notes,
    route to want (common when Telegram splits between HAVE READ and WANT blocks).
    """
    text = (user_msg or "").strip()
    if not text:
        return pending_section

    first_line = text.splitlines()[0].strip()
    header = _section_header_kind(first_line)
    if header == "want":
        return "want"
    if header == "reading":
        return "reading"
    if header == "read":
        return "read"

    if pending_section in ("want", "reading", "maybe"):
        return pending_section

    if pending_section == "read" and infer_import_target(text) == "want":
        return "want"

    if pending_section == "read":
        probe = parse_combined_import(text)
        if probe.read_entries and not probe.want_entries:
            if _entries_look_like_want_tbr(probe.read_entries):
                return "want"

    return pending_section


def looks_like_paste_continuation(user_msg: str, pending_section: Section) -> bool:
    """True when this message is likely the next chunk of a split Notes paste."""
    from app.compound_actions import looks_like_compound_log_and_recommend
    from app.find_book_utils import looks_like_find_book_request
    from app.intent_utils import looks_like_discuss_request, looks_like_rec_request
    from app.list_utils import looks_like_list_request
    from app.onboarding import looks_like_greeting
    from app.read_log import looks_like_chat_single_log_read

    text = (user_msg or "").strip()
    if not text or looks_like_greeting(text):
        return False
    if looks_like_rec_request(text):
        return False
    if looks_like_list_request(text):
        return False
    if looks_like_find_book_request(text):
        return False
    if looks_like_discuss_request(text):
        return False
    if looks_like_compound_log_and_recommend(text):
        return False
    if looks_like_chat_single_log_read(text):
        return False
    if looks_like_paste_import(text):
        return True

    section = resolve_continuation_section(pending_section, text)
    combined = parse_combined_import(text, initial_section=section)
    return combined.total_entries >= 1 or bool(combined.uncertain_entries)


async def get_pending_import_section(store: Store, phone: str) -> Section | None:
    user = await store.get_or_create_user(phone)
    raw = (user.get("profile_json") or {}).get(PENDING_IMPORT_CONTINUATION_KEY)
    if not isinstance(raw, dict):
        return None
    section = raw.get("section")
    if section not in ("read", "want", "reading", "maybe"):
        return None
    expires_at = raw.get("expires_at")
    if not expires_at:
        return None
    try:
        expiry = datetime.fromisoformat(str(expires_at).replace("Z", "+00:00"))
    except ValueError:
        return None
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > expiry:
        return None
    return section  # type: ignore[return-value]


async def save_pending_import_continuation(
    store: Store,
    phone: str,
    section: Section | None,
) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    if section is None:
        profile.pop(PENDING_IMPORT_CONTINUATION_KEY, None)
    else:
        expiry = datetime.now(timezone.utc) + timedelta(seconds=PASTE_CONTINUATION_TTL_SECONDS)
        profile[PENDING_IMPORT_CONTINUATION_KEY] = {
            "section": section,
            "expires_at": expiry.isoformat(),
        }
    await store.update_profile(phone, profile)


async def clear_pending_import_continuation(store: Store, phone: str) -> None:
    await save_pending_import_continuation(store, phone, None)


def import_expects_want_continuation(
    user_msg: str,
    combined: Any,
    *,
    paste_continuation: bool,
) -> bool:
    """
    True when a read-only import chunk likely precedes a separate want block
    (Telegram split paste between HAVE READ and WANT sections).
    """
    from app.paste_import import (
        CombinedImportResult,
        _looks_like_prose_intro,
        _section_header_kind,
        looks_like_paste_chunk_start,
        looks_like_provenance_one_liner,
    )

    if paste_continuation or not isinstance(combined, CombinedImportResult):
        return False
    if combined.is_combined or combined.want_entries:
        return False
    if not combined.read_entries:
        return False
    text = (user_msg or "").strip()
    if not text:
        return False
    # Annotated single captures are complete — do not open a 90s want window.
    if looks_like_provenance_one_liner(text):
        return False
    if looks_like_paste_chunk_start(text):
        return True
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return False
    first = lines[0]
    if _section_header_kind(first) == "read" or _looks_like_prose_intro(first):
        return True
    return False
