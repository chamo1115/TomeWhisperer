"""M1.91 Phase C — paste + whisper provenance alignment."""

from __future__ import annotations

import json

import pytest

from app.book_whispers import create_book_whisper
from app.multi_book_log import BatchReadEntry, batch_log_reads
from app.onboarding import format_import_confirmation
from app.paste_import import ImportEntry, import_entries_to_dicts
from app.reading_events import EVENT_ADDED_TO_TBR, EVENT_IMPORTED, EVENT_RECOMMENDED_BY_FRIEND
from app.want_list_log import BatchWantEntry, batch_add_wants
from app.whisper_redeem import WhisperRedeemStatus, redeem_whisper

pytestmark = pytest.mark.usefixtures("bind_stores")


def _meta(event: dict) -> dict:
    meta = event.get("metadata") or {}
    if isinstance(meta, str):
        meta = json.loads(meta)
    return meta


def test_import_entries_keep_structured_fields():
    entries = [
        ImportEntry(
            fragment="The Martian",
            recommender="Ryan",
            provenance_source="BookTok",
            want_note="best sci-fi",
        )
    ]
    rows = import_entries_to_dicts(entries, for_want=True)
    assert rows[0]["recommender"] == "Ryan"
    assert rows[0]["provenance_source"] == "BookTok"
    # Free-text note stays exact; person/label ride metadata, not rewritten into the quote.
    assert rows[0]["want_note"] == "best sci-fi"


def test_bought_after_hearing_keeps_user_sentence():
    from app.paste_import import parse_combined_import, import_entries_to_dicts

    msg = "Read:\nBought Circe after hearing Lex Fridman mention it"
    combined = parse_combined_import(msg)
    rows = import_entries_to_dicts(combined.read_entries, for_want=False)
    assert rows
    assert rows[0]["fragment"] == "Circe"
    assert rows[0]["provenance_source"] == "Lex Fridman"
    assert rows[0]["read_note"] == "Bought Circe after hearing Lex Fridman mention it"
    assert "via Lex" not in (rows[0]["read_note"] or "")


def test_format_import_confirmation_reading_memory():
    text = format_import_confirmation(count=2, list_type="want", include_follow_up=False)
    assert "Reading Memory" in text
    assert "want list" in text


@pytest.mark.asyncio
async def test_paste_want_writes_source_type_metadata(test_store):
    phone = "test:paste_prov"
    result = await batch_add_wants(
        test_store,
        phone,
        entries=[
            BatchWantEntry(
                fragment="The Martian",
                want_note="Recommended by Ryan — via BookTok — fun",
                recommender="Ryan",
                provenance_source="BookTok",
            )
        ],
        source="import",
    )
    assert "The Martian" in result.added
    wants = await test_store.get_want_list(phone)
    martian = next(w for w in wants if w["title"] == "The Martian")
    assert "Ryan" in (martian.get("want_note") or "")

    events = await test_store.get_reading_events(phone)
    tbr = next(e for e in events if e["event_type"] == EVENT_ADDED_TO_TBR)
    meta = _meta(tbr)
    assert meta.get("source_type") == "paste"
    assert meta.get("source_person") == "Ryan"
    assert meta.get("source_label") == "BookTok"


@pytest.mark.asyncio
async def test_paste_read_writes_source_type_metadata(test_store):
    phone = "test:paste_read_prov"
    result = await batch_log_reads(
        test_store,
        phone,
        entries=[
            BatchReadEntry(
                fragment="Dune",
                read_note="via podcast",
                recommender=None,
                provenance_source="podcast",
            )
        ],
        source="import",
    )
    assert "Dune" in result.logged_catalog or "Dune" in result.logged_custom
    events = await test_store.get_reading_events(phone)
    imported = next(e for e in events if e["event_type"] == EVENT_IMPORTED)
    meta = _meta(imported)
    assert meta.get("source_type") == "paste"
    assert meta.get("source_label") == "podcast"
    assert "source_person" not in meta


@pytest.mark.asyncio
async def test_paste_second_source_appends_and_merges_note(test_store):
    phone = "test:paste_append"
    await batch_add_wants(
        test_store,
        phone,
        entries=[
            BatchWantEntry(
                fragment="Project Hail Mary",
                want_note="Recommended by Ryan",
                recommender="Ryan",
            )
        ],
        source="import",
    )
    second = await batch_add_wants(
        test_store,
        phone,
        entries=[
            BatchWantEntry(
                fragment="Project Hail Mary",
                want_note="via BookTok",
                provenance_source="BookTok",
            )
        ],
        source="import",
    )
    assert second.already_on_list
    assert second.added == []

    wants = await test_store.get_want_list(phone)
    row = next(w for w in wants if "Hail Mary" in w["title"])
    note = row.get("want_note") or ""
    assert "Ryan" in note
    assert "BookTok" in note

    events = await test_store.get_reading_events(phone)
    tbr_events = [e for e in events if e["event_type"] == EVENT_ADDED_TO_TBR]
    assert len(tbr_events) >= 2
    labels = {_meta(e).get("source_label") or _meta(e).get("source_person") for e in tbr_events}
    assert "Ryan" in labels or any(_meta(e).get("source_person") == "Ryan" for e in tbr_events)
    assert any(_meta(e).get("source_label") == "BookTok" for e in tbr_events)


@pytest.mark.asyncio
async def test_whisper_redeem_writes_source_type(test_store):
    recipient = "tg:phase_c_whisper"
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:sender_c",
        sender_display_name="Aurelio",
        sender_note="mind blowing sci fi",
        source="want_list",
        custom_title="Hyperion Phase C",
        custom_author="Dan Simmons",
    )
    result = await redeem_whisper(
        test_store, row["whisper_token"], recipient_phone=recipient
    )
    assert result.status == WhisperRedeemStatus.ADDED
    assert "Reading Memory" in result.confirmation

    events = await test_store.get_reading_events(recipient)
    tbr = next(e for e in events if e["event_type"] == EVENT_ADDED_TO_TBR)
    assert _meta(tbr).get("source_type") == "whisper"
    assert _meta(tbr).get("source_person") == "Aurelio"
    friend = next(e for e in events if e["event_type"] == EVENT_RECOMMENDED_BY_FRIEND)
    assert _meta(friend).get("source_type") == "whisper"


@pytest.mark.asyncio
async def test_whisper_second_redeem_merges_note_and_appends(test_store):
    recipient = "tg:phase_c_append"
    await test_store.add_custom_want(
        recipient, "Unique Whisper Append", want_note="Saved earlier myself"
    )
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:friend2",
        sender_display_name="Simon",
        sender_note="Martian energy vibe",
        source="want_list",
        custom_title="Unique Whisper Append",
    )
    result = await redeem_whisper(
        test_store, row["whisper_token"], recipient_phone=recipient
    )
    assert result.status == WhisperRedeemStatus.ALREADY_WANT
    assert "Reading Memory" in result.confirmation

    wants = await test_store.get_want_list(recipient)
    row_want = next(w for w in wants if "Unique Whisper Append" in w["title"])
    note = row_want.get("want_note") or ""
    assert "Saved earlier myself" in note
    assert "Martian energy" in note

    events = await test_store.get_reading_events(recipient)
    tbr = [e for e in events if e["event_type"] == EVENT_ADDED_TO_TBR]
    assert tbr
    assert any(_meta(e).get("source_type") == "whisper" for e in tbr)
    friends = [e for e in events if e["event_type"] == EVENT_RECOMMENDED_BY_FRIEND]
    assert friends
    assert _meta(friends[0]).get("source_person") == "Simon"


@pytest.mark.asyncio
async def test_add_title_to_want_list_not_backlog_recommend(test_store):
    """E2: 'Add Foundation to my want list' must not become backlog recommend."""
    from app.nodes.intake import intake_node

    state = await intake_node(
        {
            "phone": "test:e2_add_want",
            "user_msg": "Add Foundation to my want list",
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["add_want"]
    assert state["intent"] == "add_want"
    assert (state.get("entities") or {}).get("title") == "Foundation"


def test_looks_like_provenance_one_liner_shapes():
    from app.paste_import import looks_like_paste_import, looks_like_provenance_one_liner

    assert looks_like_provenance_one_liner(
        "Want:\nProject Hail Mary because Anna recommended it"
    )
    assert looks_like_paste_import(
        "Want:\nMy Local Zine Title — from the bookstore shelf"
    )
    assert looks_like_paste_import(
        "Read:\nBought The Martian after hearing Lex Fridman mention it"
    )
    # Plain chat finish must stay off the paste path
    assert not looks_like_provenance_one_liner("I finished The Martian")
    assert not looks_like_paste_import("I finished The Martian")


@pytest.mark.asyncio
async def test_annotated_one_liner_want_routes_import_and_merges(test_store):
    """C5: Want: Title because X… → import_wants + merge, not bare add_want."""
    from app.action_runner import run_action_plan
    from app.nodes.intake import intake_node

    phone = "test:c5_anna"
    books = await test_store.search_books_by_title_author(
        "Project Hail Mary", None, limit=3
    )
    assert books, "test catalog needs Project Hail Mary"
    book_id = int(books[0]["id"])
    await test_store.add_to_want_list(phone, book_id, want_note="Recommended by Ryan")

    msg = "Want:\nProject Hail Mary because Anna recommended it"
    state = await intake_node(
        {
            "phone": phone,
            "user_msg": msg,
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["import_wants"]
    entries = state["entities"]["import_entries"]
    assert entries and (
        entries[0].get("recommender") == "Anna"
        or "Anna" in (entries[0].get("want_note") or "")
    )

    reply, _ = await run_action_plan(state, test_store)
    assert "Reading Memory" in reply

    wants = await test_store.get_want_list(phone)
    row = next(w for w in wants if "Hail Mary" in (w.get("title") or ""))
    note = row.get("want_note") or ""
    assert "Ryan" in note
    assert "Anna" in note

    events = await test_store.get_reading_events(phone)
    tbr = [e for e in events if e["event_type"] == EVENT_ADDED_TO_TBR]
    assert any(_meta(e).get("source_person") == "Anna" for e in tbr)


@pytest.mark.asyncio
async def test_annotated_one_liner_read_lex_routes_import(test_store):
    from app.action_runner import run_action_plan
    from app.nodes.intake import intake_node

    phone = "test:c5_lex"
    books = await test_store.search_books_by_title_author("The Martian", None, limit=3)
    assert books, "test catalog needs The Martian"
    await test_store.add_to_read_list(phone, int(books[0]["id"]))

    msg = "Read:\nBought The Martian after hearing Lex Fridman mention it"
    state = await intake_node(
        {
            "phone": phone,
            "user_msg": msg,
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["import_reads"]
    reply, _ = await run_action_plan(state, test_store)
    assert "Reading Memory" in reply

    reads = await test_store.get_read_list(phone)
    martian = next(r for r in reads if "Martian" in (r.get("title") or ""))
    note = martian.get("read_note") or ""
    assert "Lex" in note or "Fridman" in note


@pytest.mark.asyncio
async def test_annotated_one_liner_custom_note_saved(test_store):
    from app.action_runner import run_action_plan
    from app.nodes.intake import intake_node

    phone = "test:c5_zine"
    msg = "Want:\nMy Local Zine Title — from the bookstore shelf"
    state = await intake_node(
        {
            "phone": phone,
            "user_msg": msg,
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["import_wants"]
    reply, _ = await run_action_plan(state, test_store)
    assert "Reading Memory" in reply

    wants = await test_store.get_want_list(phone)
    row = next(w for w in wants if "Zine" in (w.get("title") or ""))
    assert "bookstore" in (row.get("want_note") or "").casefold()


@pytest.mark.asyncio
async def test_custom_title_two_not_collapsed_into_title(test_store):
    """Zine Title vs Title Two must stay distinct; note lands on Title Two."""
    from app.action_runner import run_action_plan
    from app.nodes.intake import intake_node

    phone = "test:c5_zine_two"
    await test_store.add_custom_want(phone, "My Local Zine Title", None)

    msg = "Want:\nMy Local Zine Title Two — from the bookstore shelf"
    state = await intake_node(
        {
            "phone": phone,
            "user_msg": msg,
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["import_wants"]
    reply, _ = await run_action_plan(state, test_store)
    assert "Reading Memory" in reply
    assert "already" not in reply.casefold() or "Title Two" in reply

    wants = await test_store.get_want_list(phone)
    titles = {w.get("title") for w in wants}
    assert "My Local Zine Title" in titles
    assert "My Local Zine Title Two" in titles

    first = next(w for w in wants if w.get("title") == "My Local Zine Title")
    second = next(w for w in wants if w.get("title") == "My Local Zine Title Two")
    assert not (first.get("want_note") or "").strip()
    assert "bookstore" in (second.get("want_note") or "").casefold()


@pytest.mark.asyncio
async def test_reimport_same_custom_title_merges_onto_matched_row(test_store):
    """If fuzzy still matches, merge must use the stored title — not the query string."""
    from app.want_list_log import BatchWantEntry, batch_add_wants

    phone = "test:c5_merge_matched"
    await test_store.add_custom_want(phone, "Foundation by Unknown", None)

    result = await batch_add_wants(
        test_store,
        phone,
        entries=[
            BatchWantEntry(
                fragment="Foundation",
                want_note="from the shelf",
            )
        ],
        source="import",
    )
    assert result.already_on_list
    assert result.added == []
    assert result.notes_saved == 1

    wants = await test_store.get_want_list(phone)
    row = next(w for w in wants if "Foundation" in (w.get("title") or ""))
    assert row["title"] == "Foundation by Unknown"
    assert "shelf" in (row.get("want_note") or "").casefold()


@pytest.mark.asyncio
async def test_want_note_merges_onto_read_when_already_finished(test_store):
    """Want paste with a note must not drop when the title is already on read."""
    from app.want_list_log import BatchWantEntry, batch_add_wants

    phone = "test:want_note_on_read"
    books = await test_store.search_books_by_title_author("The Martian", None, limit=3)
    assert books
    book_id = int(books[0]["id"])
    await test_store.add_to_read_list(phone, book_id, read_note="also incredible")

    result = await batch_add_wants(
        test_store,
        phone,
        entries=[
            BatchWantEntry(
                fragment="The Martian",
                want_note="for the flight home",
            )
        ],
        source="import",
    )
    assert result.already_read
    assert result.notes_saved == 1
    assert result.added == []

    reads = await test_store.get_read_list(phone)
    row = next(r for r in reads if "Martian" in (r.get("title") or ""))
    note = row.get("read_note") or ""
    assert "also incredible" in note
    assert "flight home" in note

    from app.want_list_log import format_already_read_on_want_line

    line = format_already_read_on_want_line("The Martian", note_kept=True)
    assert "already read" in line.casefold()
    assert "can't add" in line.casefold()
    assert "kept your note" in line.casefold()


def test_format_already_read_on_want_without_note():
    from app.want_list_log import format_already_read_on_want_line

    line = format_already_read_on_want_line("Dune", note_kept=False)
    assert "already read" in line.casefold()
    assert "can't add" in line.casefold()
    assert "kept your note" not in line.casefold()
