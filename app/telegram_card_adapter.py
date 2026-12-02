"""Telegram card action adapter — book-id-bound discuss paths.

Card buttons already know the book (callback ``bc:like:i123``). Do **not**
re-enter ``run_agent`` / NL resolve (that path can hijack to last What next?
picks or even ``recommend``).

Typed chat and future Chrome NL keep using the main agent unchanged.
"""

from __future__ import annotations

import logging
from typing import Any, Literal

from app.store import Store

logger = logging.getLogger(__name__)

CardDiscussAction = Literal["memory", "will_like", "what_i_thought", "who_recommended"]


async def run_telegram_card_discuss(
    store: Store,
    phone: str,
    row: dict[str, Any],
    action: CardDiscussAction,
) -> tuple[str, dict[str, Any] | None]:
    """Run Memory / Will I like / What I thought for a known shelf row.

    Returns ``(reply_markdown, optional_inline_keyboard)``.
    Uses the same LLM discuss services as chat, but the book list is fixed from
    ``row`` — never ``resolve_discuss_books`` / last-rec fallback.
    """
    from app.book_card_actions import (
        like_utterance,
        load_memory_receipts_markdown,
        row_title,
        thought_utterance,
        who_utterance,
        why_utterance,
    )
    from app.discuss_utils import list_row_to_discuss_book
    from app.find_book_context import record_discuss_focus
    from app.llm import discuss_recommendations_stream
    from app.memory_retrieve import (
        build_read_context_section_for_discuss,
        ensure_memory_raw_section,
    )
    from app.note_mentioned_reads import (
        format_note_reference_catalog_section,
        offer_for_note,
        resolve_unlogged_finished_mentions,
    )
    from app.observability import apply_discuss_guard, repair_discuss_book_titles

    title = row_title(row)
    book = await list_row_to_discuss_book(store, phone, row)
    books = [book]
    want_note = (row.get("want_note") or row.get("read_note") or "").strip() or None
    note_refs: list[dict[str, Any]] = []
    note_ref_titles: list[str] = []
    offer_markup: dict[str, Any] | None = None

    if action == "memory":
        discuss_intent = "memory_query"
        discuss_submode = "why_saved"
        user_msg = why_utterance(title)
    elif action == "will_like":
        discuss_intent = "justify_prior"
        discuss_submode = None
        user_msg = like_utterance(title)
        if want_note:
            note_refs = await resolve_unlogged_finished_mentions(
                store,
                phone,
                want_note,
                exclude_titles=[title],
            )
            note_ref_titles = [str(b.get("title") or "") for b in note_refs if b.get("title")]
    elif action == "what_i_thought":
        discuss_intent = "memory_query"
        discuss_submode = "what_i_thought"
        user_msg = thought_utterance(title)
    elif action == "who_recommended":
        discuss_intent = "memory_query"
        discuss_submode = "who_recommended"
        user_msg = who_utterance(title)
    else:
        raise ValueError(f"unknown card discuss action: {action}")

    read_books = await store.get_read_list(phone)
    want_rows = await store.get_want_list(phone)
    read_context_section = await build_read_context_section_for_discuss(
        store,
        phone,
        pick=book,
        discuss_intent=discuss_intent,
        user_msg=user_msg if discuss_intent == "justify_prior" else "",
    )
    if note_refs:
        ref_section = format_note_reference_catalog_section(note_refs)
        read_context_section = (
            f"{(read_context_section or '').rstrip()}\n\n{ref_section}".strip()
        )

    # Empty conversation_context on purpose: card clicks must not inherit
    # What next? / discuss thread pollution into the prompt.
    parts: list[str] = []
    async for token in discuss_recommendations_stream(
        user_msg,
        "",
        books,
        read_books=read_books,
        read_context_section=read_context_section,
        discuss_intent=discuss_intent,
        discuss_submode=discuss_submode,
    ):
        parts.append(token)
    reply = "".join(parts).strip()
    if not reply:
        logger.warning(
            "telegram card discuss empty reply action=%s title=%r phone=%s",
            action,
            title,
            phone,
        )
        return (
            "I'm having trouble answering that right now — try again in a moment.",
            None,
        )

    reply = repair_discuss_book_titles(reply, books)
    from app.discuss_postprocess import strip_memory_template_headers

    reply = strip_memory_template_headers(
        reply,
        discuss_intent=discuss_intent,
        discuss_submode=discuss_submode,
    )

    await record_discuss_focus(store, phone, books, user_msg)
    guarded, triggered = apply_discuss_guard(
        reply,
        books,
        read_list=read_books,
        want_list=want_rows,
        user_msg=user_msg,
        discuss_intent=discuss_intent,
        note_referenced_titles=note_ref_titles or None,
    )
    if triggered:
        logger.info(
            "telegram card discuss guard fired action=%s title=%r",
            action,
            title,
        )

    if discuss_intent == "memory_query":
        guarded = ensure_memory_raw_section(
            guarded, books, discuss_submode=discuss_submode
        )

    if action in ("memory", "who_recommended"):
        receipts = await load_memory_receipts_markdown(store, phone, row)
        if receipts:
            guarded = f"{guarded.rstrip()}\n{receipts}"

    if action == "will_like" and want_note:
        footer, kb, _book = await offer_for_note(
            store, phone, want_note, exclude_title=title
        )
        if footer:
            guarded = f"{guarded.rstrip()}\n\n{footer}"
            offer_markup = kb

    return guarded, offer_markup
