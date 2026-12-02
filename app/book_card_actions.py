"""M1.74 / M1.74.9 — book-card action helpers (Memory / Find / More wiring)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.book_card import BookListStatus, infer_list_status
from app.store import Store
from app.whisper_share import WhisperTarget


def row_title(row: dict[str, Any]) -> str:
    return str(row.get("title") or "Untitled").strip() or "Untitled"


def row_author(row: dict[str, Any]) -> str | None:
    author = (row.get("author") or "").strip()
    if not author or author.lower() == "unknown":
        return None
    return author


def why_utterance(title: str) -> str:
    """Memory button — meaning-recovery Synthesis (why saved)."""
    return f'why did I save "{title}"?'


def who_utterance(title: str) -> str:
    return f'who recommended "{title}"?'


def like_utterance(title: str) -> str:
    """Want-list fit pitch — routes via looks_like_justify_prior_pick."""
    return f"Why do you think I'll like {title}?"


def thought_utterance(title: str) -> str:
    """Finished-list reflection — routes to what_i_thought memory submode."""
    return f'what did I think about "{title}"?'


def discuss_open_invite(title: str) -> str:
    """Open a free-form discuss thread (not another Synthesis dump)."""
    return (
        f"Let's dig into *{title}*. Ask me anything — themes, tone, pacing, "
        f"whether it fits you, comparisons to what you've read, spoiler level…\n\n"
        f"What do you want to explore?"
    )


async def start_card_discuss_thread(
    store: Store,
    phone: str,
    row: dict[str, Any],
) -> str:
    """Focus the book + activate discuss thread for follow-up Q&A."""
    from app.find_book_context import set_list_discuss_focus

    title = row_title(row)
    book_id = None
    if row.get("id") is not None:
        try:
            book_id = int(row["id"])
        except (TypeError, ValueError):
            book_id = None
    await set_list_discuss_focus(store, phone, title=title, book_id=book_id)
    return discuss_open_invite(title)


def whisper_target_from_row(row: dict[str, Any]) -> WhisperTarget:
    title = row_title(row)
    author = row_author(row)
    status = infer_list_status(row)
    source = "read_list" if status == "read" else "want_list"
    book_id = row.get("id")
    if book_id is not None:
        try:
            return WhisperTarget(
                book_id=int(book_id),
                custom_title=None,
                custom_author=None,
                source=source,
                display_title=title,
                display_author=author,
            )
        except (TypeError, ValueError):
            pass
    return WhisperTarget(
        book_id=None,
        custom_title=title,
        custom_author=author,
        source=source,
        display_title=title,
        display_author=author,
    )


def whisper_note_prompt(target: WhisperTarget) -> str:
    author_bit = f" by {target.display_author}" if target.display_author else ""
    return (
        f"What would you like to tell them about *{target.display_title}*"
        f"{author_bit}?"
    )


def find_reply_for_row(row: dict[str, Any]) -> str:
    from app.acquisition_links import format_find_book_reply, target_from_book_dict

    in_catalog = row.get("id") is not None
    target = target_from_book_dict(row, in_catalog=bool(in_catalog))
    return format_find_book_reply(target)


def _format_event_date(raw: Any) -> str:
    text = str(raw or "").strip()
    if not text:
        return "unknown date"
    try:
        # Accept ISO with/without timezone.
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        return text[:10] if len(text) >= 10 else text


def _human_event_type(etype: str, meta: dict[str, Any]) -> str:
    et = (etype or "event").strip()
    mapping = {
        "added_to_tbr": "Added to TBR",
        "recommended_by_friend": "Friend recommendation",
        "finished": "Finished",
        "note": "Note",
        "discuss": "Discuss",
        "whisper_sent": "Whisper sent",
        "whisper_received": "Whisper received",
        "status_changed": "Status changed",
    }
    label = mapping.get(et, et.replace("_", " ").title())
    if et == "recommended_by_friend":
        who = meta.get("sender_name") or meta.get("source_person")
        if who:
            return f"Recommended by {who}"
    return label


def _event_text_key(text: str) -> str:
    return " ".join((text or "").casefold().split())


def filter_notes_timeline_events(
    events: list[dict[str, Any]],
    *,
    current_note: str = "",
) -> list[dict[str, Any]]:
    """Drop redundant TBR-add / duplicate friend-note noise from the ledger."""
    if not events:
        return []
    ordered = sorted(events, key=lambda e: int(e.get("id") or 0))
    friend_texts = {
        _event_text_key(str(ev.get("event_text") or ""))
        for ev in ordered
        if (ev.get("event_type") or "") == "recommended_by_friend"
        and (ev.get("event_text") or "").strip()
    }
    current_key = _event_text_key(current_note)
    kept: list[dict[str, Any]] = []
    kept_tbr = False
    seen_text: set[str] = set()
    if current_key:
        seen_text.add(current_key)

    for ev in ordered:
        etype = str(ev.get("event_type") or "event")
        text = (ev.get("event_text") or "").strip()
        key = _event_text_key(text)

        if etype == "added_to_tbr":
            if kept_tbr:
                continue
            kept_tbr = True
            # Always keep the first TBR-add date. Drop body text when it duplicates
            # a friend recommendation or the current note (redundant ledger noise).
            if key and (key in friend_texts or key in seen_text):
                ev = {**ev, "event_text": ""}
            elif key:
                seen_text.add(key)
            kept.append(ev)
            continue

        if key and key in seen_text and etype in {
            "recommended_by_friend",
            "note",
            "added_to_tbr",
        }:
            continue
        if key:
            seen_text.add(key)
        kept.append(ev)
    return kept


def format_notes_timeline_html(
    row: dict[str, Any],
    events: list[dict[str, Any]],
    *,
    status: BookListStatus | None = None,
) -> str:
    """Dated notes/events (legacy Notes surface; kept for NL / tests)."""
    from app.telegram_format import escape_html

    title = escape_html(row_title(row))
    st = status or infer_list_status(row)
    lines = [f"<b>Notes — {title}</b>"]

    current = ""
    if st == "want":
        current = (row.get("want_note") or "").strip()
    elif st == "read":
        current = (row.get("read_note") or "").strip()
    if current:
        lines.append("")
        lines.append(f"<b>Current note</b>\n{escape_html(current)}")

    filtered = filter_notes_timeline_events(events, current_note=current)
    if not filtered:
        if not current:
            lines.append("")
            lines.append("No notes or events saved for this book yet.")
        return "\n".join(lines)

    lines.append("")
    lines.append("<b>Timeline</b>")
    # Newest last in store merge; show newest first for scanning.
    for ev in reversed(filtered):
        etype = str(ev.get("event_type") or "event")
        meta = ev.get("metadata") or {}
        if not isinstance(meta, dict):
            meta = {}
        when = _format_event_date(ev.get("created_at") or ev.get("ts"))
        label = escape_html(_human_event_type(etype, meta))
        text = (ev.get("event_text") or "").strip()
        if text:
            lines.append(f"• <b>{escape_html(when)}</b> — {label}: {escape_html(text)}")
        else:
            lines.append(f"• <b>{escape_html(when)}</b> — {label}")
    return "\n".join(lines)


def _receipt_events_for_memory(
    row: dict[str, Any],
    events: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Chronological receipts for Memory footer (incl. first TBR-added date)."""
    # Empty current_note so friend pitches matching the denormalized want_note
    # still appear under Memory receipts.
    filtered = filter_notes_timeline_events(events, current_note="")
    has_tbr = any((ev.get("event_type") or "") == "added_to_tbr" for ev in filtered)
    if not has_tbr:
        added = (row.get("added_at") or row.get("created_at") or "").strip()
        if added:
            filtered = [
                {
                    "id": 0,
                    "event_type": "added_to_tbr",
                    "event_text": "",
                    "created_at": added,
                    "metadata": {},
                },
                *filtered,
            ]
    # Chronological: oldest first.
    return sorted(
        filtered,
        key=lambda e: (
            str(e.get("created_at") or e.get("ts") or ""),
            int(e.get("id") or 0),
        ),
    )


def format_memory_receipts_markdown(
    row: dict[str, Any],
    events: list[dict[str, Any]],
) -> str:
    """Append under Memory Synthesis — chronological receipts (markdown)."""
    ordered = _receipt_events_for_memory(row, events)
    if not ordered:
        return ""
    lines = ["", "**Receipts**"]
    for ev in ordered:
        etype = str(ev.get("event_type") or "event")
        meta = ev.get("metadata") or {}
        if not isinstance(meta, dict):
            meta = {}
        when = _format_event_date(ev.get("created_at") or ev.get("ts"))
        label = _human_event_type(etype, meta)
        text = (ev.get("event_text") or "").strip()
        if text:
            lines.append(f"• {when} — {label}: {text}")
        else:
            lines.append(f"• {when} — {label}")
    return "\n".join(lines)


async def load_memory_receipts_markdown(
    store: Store,
    phone: str,
    row: dict[str, Any],
) -> str:
    from app.memory_retrieve import get_events_for_book

    book_id = None
    if row.get("id") is not None:
        try:
            book_id = int(row["id"])
        except (TypeError, ValueError):
            book_id = None
    events = await get_events_for_book(
        store,
        phone,
        title=row_title(row),
        book_id=book_id,
        limit=24,
    )
    return format_memory_receipts_markdown(row, events)


async def load_notes_timeline_html(
    store: Store,
    phone: str,
    row: dict[str, Any],
) -> str:
    from app.memory_retrieve import get_events_for_book

    book_id = None
    if row.get("id") is not None:
        try:
            book_id = int(row["id"])
        except (TypeError, ValueError):
            book_id = None
    events = await get_events_for_book(
        store,
        phone,
        title=row_title(row),
        book_id=book_id,
        limit=24,
    )
    return format_notes_timeline_html(row, events)


async def resolve_card_list_status(
    store: Store,
    phone: str,
    row: dict[str, Any],
) -> BookListStatus:
    """Shelf list plus open ``started_reading`` session → card chip."""
    from app.reading_sessions import row_is_currently_reading

    base = infer_list_status(row)
    if base == "want" and await row_is_currently_reading(store, phone, row):
        return "reading"
    return base


def _row_ids_for_events(row: dict[str, Any]) -> tuple[int | None, str, str | None]:
    title = row_title(row)
    author = row_author(row)
    book_id = row.get("id")
    bid = int(book_id) if book_id is not None else None
    return bid, title, author


async def apply_status_started_reading(
    store: Store,
    phone: str,
    row: dict[str, Any],
) -> str:
    """Mark a want-list book as in progress (stays on TBR)."""
    from app.reading_sessions import record_started_reading, row_is_currently_reading

    title = row_title(row)
    if infer_list_status(row) != "want":
        return f"*{title}* isn't on your Want (TBR) list — open it from TBR to start reading."
    if await row_is_currently_reading(store, phone, row):
        return f"*{title}* is already marked as currently reading."
    book_id, title, author = _row_ids_for_events(row)
    await record_started_reading(
        store,
        phone,
        book_id=book_id,
        title=title,
        author=author,
    )
    return (
        f"Marked *{title}* as currently reading — I'll leave it out of What next? "
        f"until you finish, DNF, or move it back to TBR only."
    )


async def apply_status_clear_reading(
    store: Store,
    phone: str,
    row: dict[str, Any],
) -> str:
    """Undo in-progress without finishing (book stays on want list)."""
    from app.reading_sessions import record_cleared_started, row_is_currently_reading

    title = row_title(row)
    if not await row_is_currently_reading(store, phone, row):
        return f"*{title}* isn't marked as in progress."
    book_id, title, author = _row_ids_for_events(row)
    await record_cleared_started(
        store,
        phone,
        book_id=book_id,
        title=title,
        author=author,
    )
    return f"*{title}* is back on TBR only (not in progress)."


async def apply_status_dnf(
    store: Store,
    phone: str,
    row: dict[str, Any],
) -> str:
    """DNF: close session, log on Finished list with rating 2 (paste-import parity)."""
    from app.reading_events import append_read_event

    title = row_title(row)
    if infer_list_status(row) != "want":
        return f"*{title}* isn't on your Want list — use Change status from TBR."
    book_id, title, author = _row_ids_for_events(row)
    added, _removed, disp_title, _disp_author = await store.promote_want_row_to_read(
        phone,
        row,
        rating=2,
    )
    await append_read_event(
        store,
        phone,
        source="chat",
        book_id=book_id,
        custom_title=title if book_id is None else None,
        custom_author=author,
        rating=2,
    )
    if added:
        return f"Logged *{disp_title}* as did not finish (DNF) on your Finished list."
    return f"*{disp_title}* was already on Finished — noted as DNF."


async def apply_status_to_want(
    store: Store,
    phone: str,
    row: dict[str, Any],
) -> str:
    """Move a finished book back onto Want (TBR)."""
    title = row_title(row)
    author = row_author(row)
    book_id = row.get("id")
    note = (row.get("read_note") or "").strip() or None

    if book_id is not None:
        bid = int(book_id)
        await store.remove_from_read_list(phone, bid)
        await store.add_to_want_list(phone, bid, want_note=note)
        return f"Moved *{title}* back to your Want (TBR) list."

    await store.remove_custom_read(phone, title)
    await store.add_custom_want(phone, title, author, want_note=note)
    return f"Moved *{title}* back to your Want (TBR) list."


async def apply_status_to_read(
    store: Store,
    phone: str,
    row: dict[str, Any],
) -> str:
    """Mark a Want book as Finished."""
    from app.reading_events import append_read_event

    book_id, catalog_title, author = _row_ids_for_events(row)
    added, _removed, title, _author = await store.promote_want_row_to_read(phone, row)
    if infer_list_status(row) == "want" or added:
        await append_read_event(
            store,
            phone,
            source="chat",
            book_id=book_id,
            custom_title=catalog_title if book_id is None else None,
            custom_author=author,
            read_note=(row.get("want_note") or "").strip() or None,
        )
    if added:
        return f"Marked *{title}* as Finished."
    return f"*{title}* was already on your Finished list (cleared from Want if needed)."


async def apply_remove(
    store: Store,
    phone: str,
    row: dict[str, Any],
) -> str:
    from app.action_runner import _remove_one_from_read, _remove_one_from_want

    title = row_title(row)
    status = infer_list_status(row)
    if status == "read":
        read = await store.get_read_list(phone)
        ok, name = await _remove_one_from_read(store, phone, read, title)
        if ok:
            return f"Removed *{name}* from your Finished list."
        return f"I couldn't remove *{title}* from your Finished list."
    want = await store.get_want_list(phone)
    ok, name = await _remove_one_from_want(store, phone, want, title)
    if ok:
        return f"Removed *{name}* from your Want (TBR) list."
    return f"I couldn't remove *{title}* from your Want list."
