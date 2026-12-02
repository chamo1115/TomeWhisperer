"""Execute queued action plans in priority order."""

from __future__ import annotations

import asyncio

from typing import Any

from app.formatting import (
    format_fallback_recommendations,
    format_backlog_recommendations,
    format_recommendations,
    stream_backlog_recommendations,
    stream_recommendations,
)
from app.list_display import (
    format_paginated_list,
    list_page_profile_update,
    resolve_list_page,
)
from app.list_utils import resolve_list_target
from app.llm import discuss_recommendations_stream
from app.purchase_links import (
    find_book_enabled,
    links_unavailable_reply,
    recommendation_footer_lines_for_user,
)
from app.book_match import pick_best_match, pick_exact_title_match
from app.list_sync import (
    ReadLogOutcome,
    format_batch_read_reply,
    format_custom_read_reply,
    format_single_read_reply,
)
from app.multi_book_log import batch_log_reads, resolve_book_titles
from app.onboarding import (
    MAX_IMPORT_TITLES,
    format_uncertain_import_note,
    import_confirmation_follow_up,
    mark_welcome_sent,
    render_welcome,
)
from app.pending import (
    clear_pending_log_read,
    merge_pending_uncertain_wants,
    remove_pending_uncertain_wants,
    set_pending_log_read,
)
from app.read_log import infer_finished_title, resolve_log_read_metadata
from app.reading_events import append_read_event, append_want_event
from app.list_match_utils import title_matches_query
from app.list_remove_utils import extract_remove_titles
from app.want_list_log import (
    batch_add_wants,
    batch_add_wants_by_ordinals,
    extract_want_titles_from_message,
    format_batch_want_reply,
    parse_add_want_ordinals,
)
from app.read_list_utils import infer_remove_read_entities, looks_like_remove_read_request
from app.want_list_utils import infer_remove_want_entities
from app.state import AgentState
from app.store import Store
from app.observability import apply_discuss_guard
from app.streaming import NullReplyStream, ReplyStream

HELP_TEXT = """I'm TomeWhisperer — I remember what you've read and help you decide what to read next.

**Capture memory**
• Paste a messy list from Notes (read, want, ratings, friend recs) — one message
• Send a **photo or screenshot** of a shelf, cover, or reading app — I'll propose titles to confirm
• "I finished [book]" or "I loved [book] because …" — I'll log it and save your note

**Ask your memory** *(the signature loop)*
• "why did I save [title]?" — your note + every friend who recommended it
• "who recommended [title]?" — who pointed you to that book (not "what did Maya recommend?")
• "what did I think about [title]?" — your saved thoughts / rating first

**Decide & discover**
• "what should I read next?" — picks from your history and backlog
• "similar sci-fi" / "something like Dune" — catalog suggestions when you want something new

**Discuss & find**
• Ask about a pick I suggested — themes, tone, fit
• "help me find [book]" / "where can I get #2?" — Libby, Kindle, audiobook, buy links

**Lists**
• "books I've read" or "want list" — your saved titles (notes stay in memory for later)
• "add first" / "remove Dune from read list" — manage lists

Say *help* anytime to see this again."""


def _stream(state: AgentState) -> ReplyStream:
    return state.get("stream") or NullReplyStream()


def _finished_book_entities(entities: dict[str, Any], user_msg: str) -> dict[str, Any]:
    from app.book_match import parse_title_author
    from app.compound_actions import extract_log_titles_for_compound
    from app.read_log import (
        _planner_title_looks_like_whole_message,
        infer_finished_title_and_author,
        message_mentions_read_log,
    )

    merged = dict(entities or {})

    if message_mentions_read_log(user_msg):
        inferred_title, inferred_author = infer_finished_title_and_author(user_msg)
        if inferred_title:
            merged["title"] = inferred_title
            if inferred_author:
                merged["author"] = inferred_author
            merged["finished_book"] = {
                "title": inferred_title,
                "author": inferred_author or merged.get("author"),
            }
            return merged

    finished = merged.get("finished_book")
    if isinstance(finished, dict) and finished.get("title"):
        planner_title = str(finished.get("title")).strip()
        if planner_title and not _planner_title_looks_like_whole_message(
            planner_title, user_msg
        ):
            merged.setdefault("title", planner_title)
            merged.setdefault("author", finished.get("author"))

    title = merged.get("title")
    if isinstance(title, str) and _planner_title_looks_like_whole_message(title, user_msg):
        merged.pop("title", None)
        title = None

    if not merged.get("title"):
        titles = extract_log_titles_for_compound(user_msg, merged)
        if len(titles) == 1:
            parsed_title, author = parse_title_author(titles[0])
            merged["title"] = parsed_title
            if author:
                merged["author"] = author
        else:
            inferred_title, inferred_author = infer_finished_title_and_author(user_msg)
            if inferred_title:
                merged["title"] = inferred_title
            if inferred_author:
                merged["author"] = inferred_author
    return merged


def _emit(stream: ReplyStream, text: str) -> str:
    if stream.enabled:
        stream.emit_message(text)
        return stream.full_reply
    return text


async def _run_welcome(state: AgentState, store: Store) -> str | None:
    variant = (state.get("entities") or {}).get("welcome_variant", "default")
    if variant not in ("default", "returning"):
        variant = "default"
    if variant == "default":
        await mark_welcome_sent(store, state["phone"])
    text = render_welcome(variant)
    return _emit(_stream(state), text)


def _import_uncertain_suffix(entities: dict[str, Any]) -> str:
    raw = entities.get("import_uncertain_entries") or []
    if not raw:
        return ""
    from app.paste_import import ImportEntry

    uncertain = [
        ImportEntry(
            fragment=str(row.get("fragment") or ""),
            want_note=row.get("want_note") or row.get("read_note"),
            uncertain=True,
        )
        for row in raw
        if row.get("fragment")
    ]
    note = format_uncertain_import_note(uncertain)
    return f" {note}" if note else ""


async def _persist_uncertain_imports(store: Store, phone: str, entities: dict[str, Any]) -> None:
    raw = entities.get("import_uncertain_entries") or []
    if raw:
        await merge_pending_uncertain_wants(store, phone, raw)


async def _run_import_reads(state: AgentState, store: Store) -> str | None:
    from app.paste_import_session import (
        clear_pending_import_continuation,
        save_pending_import_continuation,
    )

    entities = state.get("entities") or {}
    titles = entities.get("import_titles") or []
    truncated = bool(entities.get("import_truncated"))
    raw_entries = entities.get("import_entries")
    if not titles:
        return _emit(
            _stream(state),
            "I couldn't parse any titles to import — try one title per line.",
        )

    from app.multi_book_log import BatchReadEntry

    entries: list[BatchReadEntry] | None = None
    if raw_entries:
        entries = [
            BatchReadEntry(
                fragment=str(row.get("fragment") or ""),
                read_note=row.get("read_note") or row.get("want_note"),
                rating=row.get("rating"),
                recommender=row.get("recommender"),
                provenance_source=row.get("provenance_source"),
            )
            for row in raw_entries
            if row.get("fragment")
        ]

    result = await batch_log_reads(
        store,
        state["phone"],
        titles=titles if entries is None else None,
        entries=entries,
        max_entries=MAX_IMPORT_TITLES,
        source="import",
    )
    added = len(result.logged_catalog) + len(result.logged_custom)
    parsed_count = len(entries) if entries else len(titles)
    skipped_count = len(result.already_on_list)

    expects_want = bool(entities.get("import_expects_want_continuation"))
    text = render_welcome(
        "after_import",
        count=added,
        list_type="read",
        parsed_count=parsed_count,
        skipped_count=skipped_count,
        notes_count=result.notes_saved,
        custom_count=len(result.logged_custom),
        custom_titles=result.logged_custom,
        truncated=truncated and added > 0,
        skipped_titles=result.already_on_list or None,
        # D5: always share the same menu family (want + read).
        include_follow_up=True,
    )
    if expects_want:
        # D6: keep 90s link only for true split sessions; menu already attached.
        from app.onboarding import import_split_want_nudge

        text += "\n\n" + import_split_want_nudge()
    text += _import_uncertain_suffix(entities)
    await _persist_uncertain_imports(store, state["phone"], entities)
    if expects_want:
        await save_pending_import_continuation(store, state["phone"], "read")
    else:
        await clear_pending_import_continuation(store, state["phone"])
    return _emit(_stream(state), text)


async def _run_import_wants(state: AgentState, store: Store) -> str | None:
    from app.paste_import_session import clear_pending_import_continuation

    entities = state.get("entities") or {}
    titles = entities.get("import_titles") or []
    truncated = bool(entities.get("import_truncated"))
    raw_entries = entities.get("import_entries")
    if not titles:
        return _emit(
            _stream(state),
            "I couldn't parse any titles to import — try one title per line.",
        )

    from app.want_list_log import BatchWantEntry

    entries: list[BatchWantEntry] | None = None
    if raw_entries:
        entries = [
            BatchWantEntry(
                fragment=str(row.get("fragment") or ""),
                want_note=row.get("want_note") or row.get("read_note"),
                recommender=row.get("recommender"),
                provenance_source=row.get("provenance_source"),
            )
            for row in raw_entries
            if row.get("fragment")
        ]

    result = await batch_add_wants(
        store,
        state["phone"],
        titles if entries is None else None,
        entries=entries,
        max_entries=MAX_IMPORT_TITLES,
        source="import",
    )
    added = len(result.added)
    parsed_count = len(entries) if entries else len(titles)
    # Already-read titles get their own explicit lines (not "want list skipped").
    skipped_count = len(result.already_on_list)
    already_lines: list[str] = []
    if result.already_read:
        from app.want_list_log import format_already_read_on_want_lines

        already_lines = format_already_read_on_want_lines(
            result.already_read,
            notes_kept=result.already_read_notes_kept,
        )

    if added == 0 and skipped_count == 0 and already_lines:
        text = "\n".join(already_lines)
        text += "\n\n" + import_confirmation_follow_up()
    else:
        text = render_welcome(
            "after_import",
            count=added,
            list_type="want",
            parsed_count=parsed_count,
            skipped_count=skipped_count,
            notes_count=max(
                0, int(result.notes_saved or 0) - len(result.already_read_notes_kept)
            ),
            custom_count=len(result.logged_custom) if added > 0 else 0,
            custom_titles=result.logged_custom if added > 0 else None,
            truncated=truncated and added > 0,
            skipped_titles=result.already_on_list or None,
        )
        if already_lines:
            text = f"{text}\n" + "\n".join(already_lines) if text else "\n".join(already_lines)
    text += _import_uncertain_suffix(entities)
    await _persist_uncertain_imports(store, state["phone"], entities)
    await clear_pending_import_continuation(store, state["phone"])
    if added == 1 and result.added:
        from app.book_card_access import open_card_keyboard_for_row

        row = await store.find_want_list_row(state["phone"], result.added[0])
        if row:
            state["reply_markup"] = open_card_keyboard_for_row(row)
    # Offer to log finished titles named inside imported want notes.
    note = None
    if entries:
        note = next(
            (e.want_note for e in entries if e.want_note and str(e.want_note).strip()),
            None,
        )
    text = await _maybe_append_note_mention_offer(
        state,
        store,
        state["phone"],
        text,
        note=note,
        exclude_title=result.added[0] if result.added else None,
    )
    return _emit(_stream(state), text)


async def _run_import_both(state: AgentState, store: Store) -> str | None:
    """Import read and want sections from a single combined Notes paste."""
    from app.paste_import_session import clear_pending_import_continuation

    entities = state.get("entities") or {}
    read_raw = entities.get("import_read_entries") or []
    want_raw = entities.get("import_want_entries") or []
    truncated = bool(entities.get("import_truncated"))

    if not read_raw and not want_raw:
        return _emit(
            _stream(state),
            "I couldn't parse any titles to import — try one title per line.",
        )

    from app.multi_book_log import BatchReadEntry
    from app.want_list_log import BatchWantEntry

    read_entries = [
        BatchReadEntry(
            fragment=str(row.get("fragment") or ""),
            read_note=row.get("read_note") or row.get("want_note"),
            rating=row.get("rating"),
            recommender=row.get("recommender"),
            provenance_source=row.get("provenance_source"),
        )
        for row in read_raw
        if row.get("fragment")
    ]
    want_entries = [
        BatchWantEntry(
            fragment=str(row.get("fragment") or ""),
            want_note=row.get("want_note") or row.get("read_note"),
            recommender=row.get("recommender"),
            provenance_source=row.get("provenance_source"),
        )
        for row in want_raw
        if row.get("fragment")
    ]

    parts: list[str] = []
    read_added = 0
    want_added = 0
    notes_saved = 0

    if read_entries:
        read_result = await batch_log_reads(
            store,
            state["phone"],
            entries=read_entries,
            max_entries=MAX_IMPORT_TITLES,
            source="import",
        )
        read_added = len(read_result.logged_catalog) + len(read_result.logged_custom)
        notes_saved += int(read_result.notes_saved or 0)
        if read_added > 0 or read_result.already_on_list:
            read_text = render_welcome(
                "after_import",
                count=read_added,
                list_type="read",
                parsed_count=len(read_entries),
                skipped_count=len(read_result.already_on_list),
                notes_count=read_result.notes_saved,
                custom_count=len(read_result.logged_custom) if read_added > 0 else 0,
                custom_titles=read_result.logged_custom if read_added > 0 else None,
                truncated=truncated and read_added > 0,
                skipped_titles=read_result.already_on_list or None,
                include_follow_up=False,
            )
            parts.append(read_text)

    if want_entries:
        want_result = await batch_add_wants(
            store,
            state["phone"],
            entries=want_entries,
            max_entries=MAX_IMPORT_TITLES,
            source="import",
        )
        want_added = len(want_result.added)
        notes_saved += int(want_result.notes_saved or 0)
        if want_added > 0 or want_result.already_on_list or want_result.already_read:
            want_notes = max(
                0,
                int(want_result.notes_saved or 0)
                - len(want_result.already_read_notes_kept),
            )
            want_text = render_welcome(
                "after_import",
                count=want_added,
                list_type="want",
                parsed_count=len(want_entries),
                skipped_count=len(want_result.already_on_list),
                notes_count=want_notes,
                custom_count=len(want_result.logged_custom) if want_added > 0 else 0,
                custom_titles=want_result.logged_custom if want_added > 0 else None,
                truncated=truncated and want_added > 0,
                skipped_titles=want_result.already_on_list or None,
                include_follow_up=False,
            )
            if want_result.already_read:
                from app.want_list_log import format_already_read_on_want_lines

                already_lines = format_already_read_on_want_lines(
                    want_result.already_read,
                    notes_kept=want_result.already_read_notes_kept,
                )
                if already_lines:
                    want_text = (
                        f"{want_text}\n" + "\n".join(already_lines)
                        if want_text
                        else "\n".join(already_lines)
                    )
            parts.append(want_text)

    if not parts:
        return _emit(_stream(state), "Those books are already on your lists.")

    reply = "\n\n".join(parts)
    # D5/D7: shared menu after adds or note-only saves.
    if read_added > 0 or want_added > 0 or notes_saved > 0:
        reply += "\n\n" + import_confirmation_follow_up()
    reply += _import_uncertain_suffix(entities)
    await _persist_uncertain_imports(store, state["phone"], entities)
    await clear_pending_import_continuation(store, state["phone"])
    return _emit(_stream(state), reply)


async def _run_recommend(state: AgentState, store: Store) -> str | None:
    stream = _stream(state)
    read_titles = [b["title"] for b in state.get("read_list", [])]
    phone = state["phone"]
    book_ids = state.get("book_ids_recommended") or []
    from_want_list = state.get("recommend_mode") == "backlog"
    # Telegram: markdown *Title* → HTML italics for recommend replies.
    state["reply_parse_mode"] = "HTML"
    footer_lines = await recommendation_footer_lines_for_user(
        store, phone, pick_count=len(book_ids), from_want_list=from_want_list
    )

    if state.get("recommend_mode") == "backlog":
        backlog_out = state.get("backlog_llm_out")
        candidates = state.get("backlog_candidates") or []
        if state.get("streamed_recommend"):
            if stream.enabled:
                footer = "\n".join(footer_lines)
                if footer and footer not in (stream.full_reply or ""):
                    stream.write("\n" + footer + "\n")
                stream.end_reply()
                return stream.full_reply
            return stream.full_reply if stream.full_reply else ""

        if backlog_out and candidates:
            if stream.enabled:
                return stream_backlog_recommendations(
                    stream,
                    backlog_out,
                    candidates,
                    backlog_size=len(candidates),
                    footer_lines=footer_lines,
                )
            return format_backlog_recommendations(
                backlog_out,
                candidates,
                backlog_size=len(candidates),
                footer_lines=footer_lines,
            )

        if candidates:
            from app.llm import build_backlog_fallback_out

            fallback = build_backlog_fallback_out(
                candidates,
                pick_max=min(3, len(candidates)),
                backlog_size=len(candidates),
            )
            return format_backlog_recommendations(
                fallback,
                candidates,
                backlog_size=len(candidates),
                footer_lines=footer_lines,
            )

        text = (
            "Your want list looks empty — add a few titles first, "
            "or ask me to recommend something new from the catalog."
        )
        return _emit(stream, text) if not stream.enabled else _stream_lines(stream, text)

    if book_ids:
        from app.find_book_context import record_recommendation_session

        await record_recommendation_session(store, phone, book_ids)

    if state.get("streamed_recommend"):
        if state.get("stream_rerendered"):
            return stream.full_reply if stream.enabled else ""

        reply = stream.full_reply if stream.enabled else ""
        if stream.enabled:
            footer = "\n".join(footer_lines)
            if footer and footer not in reply:
                stream.write("\n" + footer + "\n")
            stream.end_reply()
            return stream.full_reply
        return reply

    llm_out = state.get("llm_out")
    if llm_out and book_ids:
        books = await store.get_books_by_ids(book_ids)
        if stream.enabled:
            return stream_recommendations(
                stream,
                llm_out,
                books,
                read_titles=read_titles,
                footer_lines=footer_lines,
            )
        return format_recommendations(
            llm_out,
            books,
            read_titles=read_titles,
            footer_lines=footer_lines,
        )

    if book_ids:
        books = await store.get_books_by_ids(book_ids)
        if books:
            text = format_fallback_recommendations(books)
            return _emit(stream, text) if not stream.enabled else _stream_lines(stream, text)

    if state.get("candidate_books"):
        text = format_fallback_recommendations(state["candidate_books"])
        return _emit(stream, text) if not stream.enabled else _stream_lines(stream, text)

    text = (
        "I'm not finding good matches for that in my catalog right now — "
        "try a specific author, era, or mood?"
    )
    return _emit(stream, text) if not stream.enabled else _stream_lines(stream, text)


def _stream_lines(stream: ReplyStream, text: str) -> str:
    if hasattr(stream, "reset_reply"):
        stream.reset_reply()
    stream.start_reply()
    for line in text.split("\n"):
        stream.write(line + "\n")
    stream.end_reply()
    return stream.full_reply if hasattr(stream, "full_reply") else text


async def _stream_lines_paced(
    stream: ReplyStream,
    text: str,
    *,
    line_delay_s: float = 0.05,
) -> str:
    """Stream deterministic replies line-by-line so output feels like LLM turns."""
    if hasattr(stream, "reset_reply"):
        stream.reset_reply()
    stream.start_reply()
    lines = text.split("\n")
    for i, line in enumerate(lines):
        suffix = "\n" if i < len(lines) - 1 else ""
        stream.write(line + suffix)
        if line_delay_s > 0 and i < len(lines) - 1:
            await asyncio.sleep(line_delay_s)
    stream.end_reply()
    return stream.full_reply if hasattr(stream, "full_reply") else text


async def _run_start_reading(state: AgentState, store: Store) -> str | None:
    from app.reading_start import apply_started_reading

    stream = _stream(state)
    reply = await apply_started_reading(store, state["phone"], state["user_msg"])
    return _emit(stream, reply or "I couldn't match that to a book on your want list.")


async def _run_discuss(state: AgentState, store: Store) -> tuple[str | None, bool]:
    stream = _stream(state)
    from app.purchase_links import is_purchase_link_primary_request

    if is_purchase_link_primary_request(state["user_msg"]):
        msg = await _run_find_book(state, store)
        return msg, False

    phone = state["phone"]
    from app.discuss_utils import classify_discuss_intent, classify_discuss_submode, resolve_discuss_books
    from app.find_book_context import get_last_recommendation_books

    discuss_intent = classify_discuss_intent(state["user_msg"])
    discuss_submode = classify_discuss_submode(state["user_msg"], discuss_intent)

    if discuss_intent == "reading_profile":
        from app.read_list_catalog import resolve_catalog_books_for_read_list
        from app.taste import aggregate_enjoyed_genres, format_genres_enjoyed_reply

        read_books = state.get("read_list") or await store.get_read_list(phone)
        catalog_books = await resolve_catalog_books_for_read_list(store, read_books)
        ranked = aggregate_enjoyed_genres(catalog_books)
        reply = format_genres_enjoyed_reply(ranked, read_count=len(read_books))
        return _emit(stream, reply), False

    last_rec_books = await get_last_recommendation_books(store, phone)
    books = await resolve_discuss_books(
        store,
        phone,
        state["user_msg"],
        last_rec_books=last_rec_books or None,
    )

    if not books:
        if discuss_intent == "compare_backlog":
            return _emit(
                stream,
                "Name two or more titles from your want list to compare — "
                "e.g. *Compare East of Eden and Brothers Karamazov from my want list*.",
            ), False
        if discuss_intent == "memory_query":
            return _emit(
                stream,
                "I couldn't match that to a book on your lists — try the exact title "
                "or ask *list my want list* first.",
            ), False
        if discuss_intent == "friend_rec_query":
            from app.memory_retrieve import extract_friend_name_from_query

            friend = extract_friend_name_from_query(state["user_msg"])
            if friend:
                return _emit(
                    stream,
                    f"I don't have any books on file from *{friend}* yet — "
                    "redeem a whisper from them first.",
                ), False
            return _emit(
                stream,
                "I don't have any friend recommendations on file yet — "
                "redeem a whisper from a friend first.",
            ), False
        return _emit(stream, "Ask me for recommendations first, then we can talk about them."), False

    # Friend-rec list Q&A is deterministic SQL — don't rely on the LLM to enumerate titles.
    if discuss_intent == "friend_rec_query":
        from app.memory_retrieve import (
            extract_friend_name_from_query,
            format_friend_rec_list_reply,
        )

        friend = extract_friend_name_from_query(state["user_msg"])
        reply = format_friend_rec_list_reply(books, friend_name=friend)
        from app.find_book_context import record_discuss_focus

        await record_discuss_focus(store, phone, books, state["user_msg"])
        return _emit(stream, reply), False

    # Plain-text discuss for Telegram + CLI. JSON DiscussOut is brittle with local
    # Ollama (model often returns prose → "having trouble answering" after retries).
    if stream.enabled:
        stream.status("Thinking about your question…")
        stream.start_reply()
    parts: list[str] = []
    read_books = state.get("read_list") or await store.get_read_list(phone)
    want_rows = await store.get_want_list(phone)
    from app.memory_retrieve import build_read_context_section_for_discuss

    read_context_section = await build_read_context_section_for_discuss(
        store,
        phone,
        pick=books[0] if books else None,
        discuss_intent=discuss_intent,
        user_msg=state.get("user_msg") or "",
    )
    async for token in discuss_recommendations_stream(
        state["user_msg"],
        state.get("conversation_context", ""),
        books,
        read_books=read_books,
        read_context_section=read_context_section,
        discuss_intent=discuss_intent,
        discuss_submode=discuss_submode,
    ):
        if stream.enabled:
            stream.write(token)
        parts.append(token)
    reply = "".join(parts).strip()
    if stream.enabled:
        stream.end_reply()
    if not reply:
        return (
            "I'm having trouble answering that. Try asking about a specific title from the list.",
            False,
        )
    from app.discuss_postprocess import strip_memory_template_headers

    reply = strip_memory_template_headers(
        reply,
        discuss_intent=discuss_intent,
        discuss_submode=discuss_submode,
    )
    from app.find_book_context import record_discuss_focus

    await record_discuss_focus(store, phone, books, state["user_msg"])
    guarded, triggered = apply_discuss_guard(
        reply, books, read_list=read_books, want_list=want_rows,
        user_msg=state["user_msg"],
        discuss_intent=discuss_intent,
    )
    if discuss_intent == "memory_query" and discuss_submode in (
        "why_saved",
        "who_recommended",
        "what_i_thought",
        "memory_synthesis",
        None,
    ):
        from app.memory_retrieve import ensure_memory_raw_section

        # Section assembly already fixes friend-vs-user attribution. Do not run
        # apply_friend_whisper_attribution here — it rewrote the whole message and
        # could wipe **Synthesis** / **About** headers.
        guarded = ensure_memory_raw_section(
            guarded, books, discuss_submode=discuss_submode
        )
    if not stream.enabled:
        return _emit(stream, guarded), triggered
    if triggered:
        return guarded, True
    return guarded, False


async def _run_whisper(state: AgentState, store: Store) -> str | None:
    import logging

    from app.book_whispers import create_book_whisper
    from app.pending_whisper import clear_pending_whisper, get_pending_whisper, set_pending_whisper
    from app.whisper_share import (
        is_whisper_ambiguous_request,
        resolve_whisper_target,
        whisper_clarifier_reply,
        whisper_note_saved_reply,
        whisper_sender_display_name,
        whisper_unresolved_reply,
    )

    logger = logging.getLogger(__name__)
    stream = _stream(state)
    phone = state["phone"]
    user_msg = state["user_msg"]
    entities = state.get("entities", {})

    note = entities.get("whisper_note")
    pending = await get_pending_whisper(store, phone)

    if note and pending:
        display_title = str(pending.get("display_title") or "this book")
        if len(str(note).split()) < 3:
            return _emit(
                stream,
                f"Please share at least a few words — what would you tell your friend about *{display_title}*?",
            )

        user = await store.get_or_create_user(phone)
        display_name = whisper_sender_display_name(user, phone)
        source = pending.get("source") or "catalog"
        try:
            row = await create_book_whisper(
                store,
                sender_user_id=phone,
                sender_display_name=display_name,
                sender_note=str(note),
                source=source,
                book_id=pending.get("book_id"),
                custom_title=pending.get("custom_title"),
                custom_author=pending.get("custom_author"),
            )
        except ValueError:
            return _emit(
                stream,
                f"Please share at least a few words — what would you tell your friend about *{display_title}*?",
            )

        await clear_pending_whisper(store, phone)
        logger.info("whisper created token=%s book=%s", row["whisper_token"], display_title)

        from app.telegram_client import is_telegram_user_id
        from app.telegram_keyboards import whisper_choose_friend_keyboard
        from app.pending_whisper_send import set_pending_whisper_send

        telegram = is_telegram_user_id(phone)
        if telegram:
            await set_pending_whisper_send(store, phone, row["whisper_token"])
            state["reply_markup"] = whisper_choose_friend_keyboard()
            state["reply_parse_mode"] = "HTML"

        return _emit(
            stream,
            whisper_note_saved_reply(
                display_title=display_title,
                note=str(note),
                telegram=telegram,
                display_author=pending.get("display_author"),
            ),
        )

    if is_whisper_ambiguous_request(user_msg):
        return _emit(stream, whisper_clarifier_reply())

    target = await resolve_whisper_target(store, phone, user_msg, entities)
    if target is None:
        return _emit(stream, whisper_unresolved_reply())

    await set_pending_whisper(store, phone, target.to_pending_payload())
    author_bit = f" by {target.display_author}" if target.display_author else ""
    return _emit(
        stream,
        f"What would you like to tell them about *{target.display_title}*{author_bit}?",
    )


async def _run_find_book(state: AgentState, store: Store) -> str | None:
    stream = _stream(state)
    if not find_book_enabled():
        return _emit(stream, links_unavailable_reply())

    from app.acquisition_links import format_find_book_reply
    from app.find_book_context import get_last_recommendation_books, load_find_book_session, record_find_book
    from app.find_book_utils import (
        find_book_prompt_reply,
        parse_find_book_ordinal,
        resolve_find_book_target,
    )

    phone = state["phone"]
    user_msg = state["user_msg"]
    entities = state.get("entities", {})
    from_ordinal = parse_find_book_ordinal(user_msg, entities)
    session = await load_find_book_session(store, phone)
    rec_books = await get_last_recommendation_books(store, phone)
    rec_ids = [
        int(b["id"])
        for b in rec_books
        if b.get("id") is not None and int(b["id"]) > 0
    ]
    if not rec_ids:
        rec_ids = await store.get_last_recommendations(phone)

    target = await resolve_find_book_target(
        store,
        phone,
        user_msg,
        entities,
    )
    if target is None:
        return _emit(stream, find_book_prompt_reply())

    await record_find_book(
        store,
        phone,
        target,
        from_ordinal=from_ordinal,
        rec_book_ids=rec_ids or [],
    )

    next_hint = None
    pick_count = len(rec_books) if rec_books else len(rec_ids or [])
    if from_ordinal is not None and pick_count > from_ordinal:
        next_hint = from_ordinal + 1

    text = format_find_book_reply(target, next_ordinal_hint=next_hint)
    state["reply_parse_mode"] = "HTML"
    if stream.enabled:
        stream.status("Pulling up links…")
        return await _stream_lines_paced(stream, text)
    return text


async def _run_list(state: AgentState, store: Store) -> str | None:
    phone = state["phone"]
    entities = state.get("entities", {})
    list_target = resolve_list_target(state["user_msg"], entities)
    page = int(entities.get("list_page") or 1)

    user = await store.get_or_create_user(phone)
    profile: dict = dict(user.get("profile_json") or {})
    profile.update(list_page_profile_update(list_target, page))
    await store.update_profile(phone, profile)

    show_footer = page == 1
    sections: list[str] = []

    if list_target in ("want", "both"):
        want = await store.get_want_list(phone)
        want_text, page = format_paginated_list(
            want,
            heading="*Your Want List*",
            page=page,
            list_kind="want",
            empty_line="- (empty — say 'add first' after a recommendation)",
            show_try_next_footer=show_footer,
        )
        sections.append(want_text)

    if list_target in ("read", "both"):
        read = await store.get_read_list(phone)
        read_text, page = format_paginated_list(
            read,
            heading="*Books You've Read*",
            page=page,
            list_kind="read",
            empty_line='- (empty — log books with e.g. "I finished The Martian, loved it")',
            show_try_next_footer=show_footer,
        )
        sections.append(read_text)

    text = "\n\n".join(sections)
    if _stream(state).enabled:
        return _stream_lines(_stream(state), text)
    return _emit(_stream(state), text)


async def _maybe_append_note_mention_offer(
    state: AgentState,
    store: Store,
    phone: str,
    text: str,
    *,
    note: str | None,
    exclude_title: str | None = None,
) -> str:
    """After a want save, offer to log finished titles named inside the note."""
    from app.note_mentioned_reads import offer_for_note

    footer, kb, _book = await offer_for_note(
        store, phone, note, exclude_title=exclude_title
    )
    if not footer:
        return text
    if kb is not None:
        state["reply_markup"] = kb
    return f"{text.rstrip()}\n\n{footer}"


async def _run_add_want(state: AgentState, store: Store) -> str | None:
    phone = state["phone"]
    entities = state.get("entities", {})

    pending_rows = entities.get("pending_want_entries")
    if isinstance(pending_rows, list) and pending_rows:
        from app.want_list_log import BatchWantEntry

        entries = [
            BatchWantEntry(
                fragment=str(row.get("fragment") or ""),
                want_note=row.get("want_note") or row.get("read_note"),
            )
            for row in pending_rows
            if row.get("fragment")
        ]
        if entries:
            result = await batch_add_wants(
                store,
                phone,
                entries=entries,
                prefer_exact_title=True,
            )
            await remove_pending_uncertain_wants(
                store,
                phone,
                [e.fragment for e in entries],
            )
            if result.added:
                if len(result.added) == 1:
                    text = f"I've saved *{result.added[0]}* to your want list."
                else:
                    text = format_batch_want_reply(result, input_count=len(entries))
                note = next(
                    (e.want_note for e in entries if e.want_note and str(e.want_note).strip()),
                    None,
                )
                text = await _maybe_append_note_mention_offer(
                    state,
                    store,
                    phone,
                    text,
                    note=note,
                    exclude_title=result.added[0] if result.added else None,
                )
                return _emit(_stream(state), text)
            if result.already_on_list:
                title = result.already_on_list[0]
                note = next(
                    (e.want_note for e in entries if e.want_note and str(e.want_note).strip()),
                    None,
                )
                text = f"*{title}* is already on your want list."
                text = await _maybe_append_note_mention_offer(
                    state,
                    store,
                    phone,
                    text,
                    note=note,
                    exclude_title=title,
                )
                return _emit(_stream(state), text)
            if result.already_read:
                from app.want_list_log import format_already_read_on_want_line

                title = result.already_read[0]
                note_kept = title in result.already_read_notes_kept or any(
                    t.casefold() == title.casefold()
                    for t in result.already_read_notes_kept
                )
                return _emit(
                    _stream(state),
                    format_already_read_on_want_line(title, note_kept=note_kept),
                )

    ordinal = entities.get("ordinal")
    book_id = entities.get("book_id")

    ordinals = entities.get("ordinals")
    if not isinstance(ordinals, list) or not ordinals:
        ordinals = parse_add_want_ordinals(state["user_msg"])
    if not ordinals and ordinal:
        ordinals = [int(ordinal)]

    if isinstance(ordinals, list) and len(ordinals) >= 1:
        if len(ordinals) >= 2:
            result = await batch_add_wants_by_ordinals(store, phone, ordinals)
            return _emit(
                _stream(state),
                format_batch_want_reply(result, input_count=len(ordinals)),
            )
        idx = int(ordinals[0]) - 1
        last_recs = await store.get_last_recommendations(phone)
        if 0 <= idx < len(last_recs):
            book_id = last_recs[idx]
        else:
            return _emit(
                _stream(state),
                "I don't have a recent recommendation at that position. Ask for recs first.",
            )

    batch_titles = entities.get("book_titles")
    if not isinstance(batch_titles, list) or len(batch_titles) < 2:
        extracted = extract_want_titles_from_message(state["user_msg"])
        if len(extracted) >= 2:
            batch_titles = extracted
        elif len(extracted) == 1:
            entities.setdefault("title", extracted[0])

    if isinstance(batch_titles, list) and len(batch_titles) >= 2:
        result = await batch_add_wants(store, phone, batch_titles)
        return _emit(
            _stream(state),
            format_batch_want_reply(result, input_count=len(batch_titles)),
        )

    if ordinal and not book_id:
        last_recs = await store.get_last_recommendations(phone)
        idx = int(ordinal) - 1
        if 0 <= idx < len(last_recs):
            book_id = last_recs[idx]
        else:
            return _emit(
                _stream(state),
                "I don't have a recent recommendation at that position. Ask for recs first.",
            )

    if not book_id and (entities.get("title") or entities.get("author")):
        from app.ingest_title import sanitize_title_author_entities
        from app.note_mentioned_reads import extract_want_note_from_add_message
        from app.shelf_ingest import resolve_import_catalog_match

        entities = sanitize_title_author_entities(entities)
        state["entities"] = entities
        title = (entities.get("title") or "").strip() or None
        author = (entities.get("author") or "").strip() or None
        want_note = entities.get("want_note") or entities.get("read_note")
        if isinstance(want_note, str):
            want_note = want_note.strip() or None
        else:
            want_note = None
        if not want_note and title:
            want_note = extract_want_note_from_add_message(
                state["user_msg"], title=str(title)
            )
        if title:
            book = await resolve_import_catalog_match(store, title, author)
            if book:
                book_id = book["id"]
            else:
                matches = await store.search_books_by_title_author(title, author, limit=8)
                best = pick_exact_title_match(title, matches) if matches else None
                if best is None and matches:
                    best = pick_best_match(title, matches, author)
                if best:
                    book_id = best["id"]
                elif matches and len(matches) == 1:
                    book_id = matches[0]["id"]
                else:
                    if await store.has_read_title(phone, title):
                        from app.want_list_log import format_already_read_on_want_line

                        return _emit(
                            _stream(state),
                            format_already_read_on_want_line(str(title), note_kept=False),
                        )
                    if await store.has_want_title(phone, title):
                        text = f"*{title}* is already on your want list."
                        if want_note:
                            row = await store.find_want_list_row(phone, title, author)
                            if row and row.get("id") is not None:
                                await store.merge_want_note(
                                    phone, want_note, book_id=int(row["id"])
                                )
                            text = await _maybe_append_note_mention_offer(
                                state,
                                store,
                                phone,
                                text,
                                note=want_note,
                                exclude_title=str(title),
                            )
                        return _emit(_stream(state), text)
                    # add_custom_want re-parses/folds and prefers catalog again
                    await store.add_custom_want(
                        phone, title, author, want_note=want_note
                    )
                    row = await store.find_want_list_row(phone, title, author)
                    if row and row.get("id") is not None:
                        await append_want_event(
                            store,
                            phone,
                            source="chat",
                            book_id=int(row["id"]),
                            want_note=want_note,
                        )
                        from app.book_card_access import open_card_keyboard_for_book_id

                        state["reply_markup"] = open_card_keyboard_for_book_id(
                            int(row["id"])
                        )
                        display = (row.get("title") or title).strip()
                        text = f"I've saved *{display}* to your want list."
                        text = await _maybe_append_note_mention_offer(
                            state,
                            store,
                            phone,
                            text,
                            note=want_note,
                            exclude_title=display,
                        )
                        return _emit(_stream(state), text)
                    await append_want_event(
                        store,
                        phone,
                        source="chat",
                        custom_title=str(title),
                        custom_author=author,
                        want_note=want_note,
                    )
                    from app.book_card_access import open_card_keyboard_for_row

                    row = await store.find_want_list_row(phone, str(title), author)
                    if row:
                        state["reply_markup"] = open_card_keyboard_for_row(row)
                    text = f"I've saved *{title}* to your want list."
                    text = await _maybe_append_note_mention_offer(
                        state,
                        store,
                        phone,
                        text,
                        note=want_note,
                        exclude_title=str(title),
                    )
                    return _emit(_stream(state), text)

    if book_id:
        book = await store.get_book_by_id(int(book_id))
        if book:
            from app.note_mentioned_reads import extract_want_note_from_add_message

            want_note = entities.get("want_note") or entities.get("read_note")
            if isinstance(want_note, str):
                want_note = want_note.strip() or None
            else:
                want_note = None
            if not want_note:
                want_note = extract_want_note_from_add_message(
                    state["user_msg"], title=str(book.get("title") or "")
                )
            status = await store.add_to_want_list(
                phone, book["id"], want_note=want_note
            )
            if status == "on_read_list":
                from app.want_list_log import format_already_read_on_want_line

                return _emit(
                    _stream(state),
                    format_already_read_on_want_line(book["title"], note_kept=False),
                )
            if status == "already_want":
                text = f"*{book['title']}* is already on your want list."
                if want_note:
                    await store.merge_want_note(
                        phone, want_note, book_id=int(book["id"])
                    )
                text = await _maybe_append_note_mention_offer(
                    state,
                    store,
                    phone,
                    text,
                    note=want_note,
                    exclude_title=book["title"],
                )
                return _emit(_stream(state), text)
            await append_want_event(
                store,
                phone,
                source="chat",
                book_id=int(book["id"]),
                want_note=want_note,
            )
            from app.book_card_access import open_card_keyboard_for_book_id

            state["reply_markup"] = open_card_keyboard_for_book_id(int(book["id"]))
            text = f"I've saved *{book['title']}* to your want list."
            text = await _maybe_append_note_mention_offer(
                state,
                store,
                phone,
                text,
                note=want_note,
                exclude_title=book["title"],
            )
            return _emit(_stream(state), text)
        return _emit(_stream(state), "That book ID isn't in my library.")

    return _emit(
        _stream(state),
        "Which book? Say 'add first' after a recommendation, or name a title.",
    )


async def _record_chat_log_read_event(
    store: Store,
    phone: str,
    *,
    book_id: int | None = None,
    title: str | None = None,
    author: str | None = None,
    read_note: str | None = None,
    rating: int | None = None,
) -> None:
    await append_read_event(
        store,
        phone,
        source="chat",
        book_id=book_id,
        custom_title=title,
        custom_author=author,
        read_note=read_note,
        rating=rating,
    )
    if title and str(title).strip():
        from app.find_book_context import set_list_discuss_focus

        await set_list_discuss_focus(
            store,
            phone,
            title=str(title).strip(),
            book_id=book_id,
        )


async def _run_log_read(state: AgentState, store: Store) -> str | None:
    phone = state["phone"]
    entities = _finished_book_entities(state.get("entities", {}), state["user_msg"])
    action_plan = state.get("action_plan", [])

    titles = resolve_book_titles(state["user_msg"], entities)
    if len(titles) >= 2:
        result = await batch_log_reads(
            store,
            phone,
            titles,
            sentiment=entities.get("sentiment"),
        )
        return _emit(
            _stream(state),
            format_batch_read_reply(result.to_sync_outcome(), input_count=len(titles)),
        )

    only_log = action_plan == ["log_read"]
    compound_turn = "recommend" in action_plan

    title = entities.get("title")
    author = entities.get("author")
    if not title:
        return _emit(
            _stream(state),
            'Which book did you finish? e.g. "I finished The Martian, loved it"',
        )

    rating, read_note = resolve_log_read_metadata(
        state["user_msg"],
        entities,
        title=str(title),
    )

    want_row = await store.find_want_list_row(phone, str(title), author)
    if want_row:
        added, removed_from_want, disp_title, disp_author = await store.promote_want_row_to_read(
            phone,
            want_row,
            rating=rating,
            read_note=read_note,
        )
        if added:
            row_book_id = want_row.get("id")
            await _record_chat_log_read_event(
                store,
                phone,
                book_id=int(row_book_id) if row_book_id is not None else None,
                title=disp_title,
                author=want_row.get("author") or disp_author,
                read_note=read_note,
                rating=rating,
            )
        await clear_pending_log_read(store, phone)
        return _emit(
            _stream(state),
            format_single_read_reply(
                disp_title,
                disp_author,
                outcome=ReadLogOutcome(
                    newly_added=added,
                    already_on_read=not added,
                    removed_from_want=removed_from_want,
                    title=disp_title,
                    dnf=rating == 2,
                ),
                only_log=only_log,
                rating=rating,
            ),
        )

    book = None
    if book_id := entities.get("book_id"):
        book = await store.get_book_by_id(int(book_id))
        if book and title and book["title"].lower()[:20] != str(title).lower()[:20]:
            book = None
            entities.pop("book_id", None)

    if not book:
        matches = await store.search_books_by_title_author(title, author, limit=8)
        book = pick_best_match(title, matches, author) if matches else None
        if not matches:
            await clear_pending_log_read(store, phone)
            if await store.has_read_title(phone, title, author):
                return _emit(
                    _stream(state),
                    f"*{title}* is already on your read list.",
                )
            await store.add_custom_read(
                phone, title, author, rating=rating, read_note=read_note
            )
            await _record_chat_log_read_event(
                store,
                phone,
                title=str(title),
                author=author,
                read_note=read_note,
                rating=rating,
            )
            return _emit(
                _stream(state),
                format_custom_read_reply(str(title), author=author, rating=rating),
            )

        if book is None and len(matches) > 1 and not author:
            if compound_turn:
                await store.add_custom_read(
                    phone, title, author, rating=rating, read_note=read_note
                )
                await _record_chat_log_read_event(
                    store,
                    phone,
                    title=str(title),
                    author=author,
                    read_note=read_note,
                    rating=rating,
                )
                await clear_pending_log_read(store, phone)
                return _emit(
                    _stream(state),
                    format_custom_read_reply(str(title), author=author, rating=rating),
                )
            if only_log:
                await set_pending_log_read(store, phone, title, matches)
                return _emit(
                    _stream(state),
                    f"I've got *{title}* — which author did you read? "
                    "(Any name is fine, or say *unknown*.)",
                )
            await store.add_custom_read(
                phone, title, author, rating=rating, read_note=read_note
            )
            await _record_chat_log_read_event(
                store,
                phone,
                title=str(title),
                author=author,
                read_note=read_note,
                rating=rating,
            )
            await clear_pending_log_read(store, phone)
            return _emit(
                _stream(state),
                format_custom_read_reply(
                    str(title),
                    author=author,
                    rating=rating,
                    ambiguous_catalog=True,
                ),
            )

        if book is None:
            await clear_pending_log_read(store, phone)
            if await store.has_read_title(phone, title, author):
                return _emit(
                    _stream(state),
                    f"*{title}* is already on your read list.",
                )
            await store.add_custom_read(
                phone, title, author, rating=rating, read_note=read_note
            )
            await _record_chat_log_read_event(
                store,
                phone,
                title=str(title),
                author=author,
                read_note=read_note,
                rating=rating,
            )
            return _emit(
                _stream(state),
                format_custom_read_reply(
                    str(title),
                    author=author,
                    rating=rating,
                ),
            )

        assert book is not None
    if await store.is_on_read_list(phone, book["id"]):
        await store.remove_custom_reads_matching_title(phone, book["title"])
        await clear_pending_log_read(store, phone)
        return _emit(
            _stream(state),
            format_single_read_reply(
                book["title"],
                book["author"],
                outcome=ReadLogOutcome(already_on_read=True, title=book["title"], dnf=rating == 2),
                only_log=only_log,
                rating=rating,
            ),
        )

    _added, removed_from_want = await store.add_to_read_list(
        phone, book["id"], rating=rating, read_note=read_note
    )
    await _record_chat_log_read_event(
        store,
        phone,
        book_id=int(book["id"]),
        title=book["title"],
        author=book.get("author"),
        read_note=read_note,
        rating=rating,
    )
    await clear_pending_log_read(store, phone)

    return _emit(
        _stream(state),
        format_single_read_reply(
            book["title"],
            book["author"],
            outcome=ReadLogOutcome(
                newly_added=True,
                removed_from_want=removed_from_want,
                title=book["title"],
                dnf=rating == 2,
            ),
            only_log=only_log,
            rating=rating,
        ),
    )


async def _remove_one_from_read(
    store: Store,
    phone: str,
    read: list[dict],
    title_query: str,
) -> tuple[bool, str]:
    for entry in read:
        if title_matches_query(title_query, entry.get("title") or ""):
            if entry.get("id"):
                if await store.remove_from_read_list(phone, int(entry["id"])):
                    return True, entry["title"]
            elif await store.remove_custom_read(phone, entry["title"]):
                return True, entry["title"]
            return False, ""
    matches = await store.search_books_by_title_author(title_query, None, limit=8)
    query_key = title_query.lower()
    for match in matches:
        if "dune" in query_key and "dune" not in match["title"].lower():
            continue
        if title_matches_query(title_query, match["title"]):
            if await store.remove_from_read_list(phone, match["id"]):
                return True, match["title"]
    return False, ""


async def _remove_one_from_want(
    store: Store,
    phone: str,
    want: list[dict],
    title_query: str,
) -> tuple[bool, str]:
    for item in want:
        if title_matches_query(title_query, item["title"]):
            if item.get("id") is not None:
                if await store.remove_from_want_list(phone, int(item["id"])):
                    return True, item["title"]
            elif await store.remove_custom_want(phone, item["title"]):
                return True, item["title"]
            return False, ""
    matches = await store.search_books_by_title_author(title_query, None, limit=8)
    for match in matches:
        if title_matches_query(title_query, match["title"]):
            if await store.remove_from_want_list(phone, match["id"]):
                return True, match["title"]
    return False, ""


async def _run_remove_want(state: AgentState, store: Store) -> str | None:
    phone = state["phone"]
    entities = infer_remove_want_entities(state["user_msg"], state.get("entities", {}))
    ordinal = entities.get("ordinal")
    book_id = entities.get("book_id")

    batch_titles = entities.get("book_titles")
    if not isinstance(batch_titles, list) or len(batch_titles) < 2:
        extracted = extract_remove_titles(state["user_msg"])
        if len(extracted) >= 2:
            batch_titles = extracted

    if isinstance(batch_titles, list) and len(batch_titles) >= 2:
        want = await store.get_want_list(phone)
        removed: list[str] = []
        not_found: list[str] = []
        for title_query in batch_titles:
            ok, name = await _remove_one_from_want(store, phone, want, str(title_query))
            if ok:
                removed.append(name)
                want = await store.get_want_list(phone)
            else:
                not_found.append(str(title_query))
        if removed:
            lines = [f"Removed {len(removed)} book(s) from your want list:"]
            for t in removed:
                lines.append(f"- *{t}*")
            if not_found:
                lines.append(f"Not on your want list: {', '.join(not_found)}.")
            return _emit(_stream(state), "\n".join(lines))
        return _emit(
            _stream(state),
            "I couldn't find those titles on your want list. Say *want list* to see what's saved.",
        )

    if ordinal:
        want = await store.get_want_list(phone)
        idx = int(ordinal) - 1
        if 0 <= idx < len(want):
            item = want[idx]
            book_id = item.get("id")
            if book_id is None:
                if await store.remove_custom_want(phone, item["title"]):
                    return _emit(
                        _stream(state),
                        f"Removed *{item['title']}* from your want list.",
                    )
                return _emit(_stream(state), "That title isn't on your want list.")
        else:
            return _emit(
                _stream(state),
                "I don't see that position on your want list. Say *list* to see numbered titles.",
            )

    if not book_id and (title := entities.get("title")):
        want = await store.get_want_list(phone)
        for item in want:
            if title_matches_query(title, item["title"]):
                if item.get("id") is not None:
                    book_id = int(item["id"])
                    break
                if await store.remove_custom_want(phone, item["title"]):
                    return _emit(
                        _stream(state),
                        f"Removed *{item['title']}* from your want list.",
                    )
                return _emit(
                    _stream(state),
                    f"I don't have *{title}* on your want list right now.",
                )
        if not book_id:
            matches = await store.search_books_by_title_author(title, None, limit=3)
            for match in matches:
                if await store.remove_from_want_list(phone, match["id"]):
                    return _emit(
                        _stream(state),
                        f"Removed *{match['title']}* from your want list.",
                    )
            return _emit(
                _stream(state),
                f"I don't have *{title}* on your want list right now.",
            )

    if book_id:
        book = await store.get_book_by_id(int(book_id))
        if book and await store.remove_from_want_list(phone, book["id"]):
            return _emit(
                _stream(state),
                f"Removed *{book['title']}* from your want list.",
            )
        return _emit(_stream(state), "That title isn't on your want list.")

    want = await store.get_want_list(phone)
    if not want:
        return _emit(_stream(state), "Your want list is empty.")
    lines = ["*Your Want List* — which should I remove?"]
    for i, b in enumerate(want, 1):
        lines.append(f"{i}. {b['title']} by {b['author']}")
    lines.append('Say e.g. *remove first* or *delete "Title" from want list*.')
    return _emit(_stream(state), "\n".join(lines))


async def _run_remove_read(state: AgentState, store: Store) -> str | None:
    phone = state["phone"]
    entities = infer_remove_read_entities(state["user_msg"], state.get("entities", {}))
    ordinal = entities.get("ordinal")
    title_query = (entities.get("title") or "").strip()
    removed = False
    removed_title = ""

    batch_titles = entities.get("book_titles")
    if not isinstance(batch_titles, list) or len(batch_titles) < 2:
        extracted = extract_remove_titles(state["user_msg"])
        if len(extracted) >= 2:
            batch_titles = extracted

    read = await store.get_read_list(phone)
    if isinstance(batch_titles, list) and len(batch_titles) >= 2:
        removed_names: list[str] = []
        not_found: list[str] = []
        for title_q in batch_titles:
            ok, name = await _remove_one_from_read(store, phone, read, str(title_q))
            if ok:
                removed_names.append(name)
                read = await store.get_read_list(phone)
            else:
                not_found.append(str(title_q))
        if removed_names:
            lines = [f"Removed {len(removed_names)} book(s) from your read list:"]
            for t in removed_names:
                lines.append(f"- *{t}*")
            if not_found:
                lines.append(f"Not on your read list: {', '.join(not_found)}.")
            return _emit(_stream(state), "\n".join(lines))
        return _emit(
            _stream(state),
            "I couldn't find those titles on your read list. Say *list my read books* to see what's saved.",
        )

    if ordinal:
        idx = int(ordinal) - 1
        if 0 <= idx < len(read):
            entry = read[idx]
            if entry.get("id"):
                removed = await store.remove_from_read_list(phone, int(entry["id"]))
                removed_title = entry["title"]
            else:
                removed = await store.remove_custom_read(phone, entry["title"])
                removed_title = entry["title"]

    if not removed and title_query:
        query_key = title_query.lower()
        for entry in read:
            if title_matches_query(title_query, entry.get("title") or ""):
                if entry.get("id"):
                    removed = await store.remove_from_read_list(phone, int(entry["id"]))
                else:
                    removed = await store.remove_custom_read(phone, entry["title"])
                removed_title = entry["title"]
                break
        if not removed:
            matches = await store.search_books_by_title_author(title_query, None, limit=8)
            for match in matches:
                if "dune" in query_key and "dune" not in match["title"].lower():
                    continue
                if title_matches_query(title_query, match["title"]):
                    if await store.remove_from_read_list(phone, match["id"]):
                        removed = True
                        removed_title = match["title"]
                        break

    if removed:
        return _emit(
            _stream(state),
            f"Removed *{removed_title}* from your read list.",
        )

    if not read:
        return _emit(_stream(state), "Your read list is already empty.")

    lines = ["*Books You've Read* — which should I remove?"]
    for i, b in enumerate(read[:15], 1):
        lines.append(f"{i}. {b['title']} by {b['author']}")
    lines.append('Say e.g. *remove first* or *delete Dune from read list*.')
    return _emit(_stream(state), "\n".join(lines))


async def run_action_plan(state: AgentState, store: Store) -> tuple[str, dict[str, bool]]:
    stream = _stream(state)
    action_plan = state.get("action_plan") or ["help"]
    parts: list[str] = []
    observability: dict[str, bool] = {}

    for action in action_plan:
        if action == "help":
            text = HELP_TEXT
            if stream.enabled and len(action_plan) == 1:
                parts.append(_emit(stream, text))
            else:
                parts.append(text)
            continue
        handler = {
            "recommend": _run_recommend,
            "discuss": _run_discuss,
            "start_reading": _run_start_reading,
            "find_book": _run_find_book,
            "whisper": _run_whisper,
            "list": _run_list,
            "add_want": _run_add_want,
            "remove_want": _run_remove_want,
            "remove_read": _run_remove_read,
            "log_read": _run_log_read,
            "welcome": _run_welcome,
            "import_reads": _run_import_reads,
            "import_wants": _run_import_wants,
            "import_both": _run_import_both,
        }.get(action)
        if not handler:
            continue
        result = await handler(state, store)
        if action == "discuss":
            msg, guard_triggered = result
            if guard_triggered:
                observability["discuss_guard_triggered"] = True
        else:
            msg = result
        if msg:
            parts.append(msg)

    if stream.enabled and stream.reply_started:
        return stream.full_reply or "\n\n".join(parts), observability

    return ("\n\n".join(parts) if parts else HELP_TEXT), observability
