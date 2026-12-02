"""M1.73.3/.4 — multi-friend evidence join + attribution."""

from __future__ import annotations

import pytest

from app.book_whispers import create_book_whisper
from app.discuss_utils import list_row_to_discuss_book
from app.memory_retrieve import (
    build_memory_context_for_book,
    get_friend_whispers_for_book,
)
from app.prompts import get_discuss_system
from app.whisper_redeem import redeem_whisper

pytestmark = pytest.mark.usefixtures("bind_stores")


@pytest.mark.asyncio
async def test_multi_friend_whispers_join_when_want_is_catalog_id(test_store):
    """Custom-title whisper rows must attach after want resolves to catalog id."""
    phone = "tg:m173_multi"
    title = "Anathem Multi Join"
    # Three whispers without book_id (custom title path).
    for sender_id, name, note in (
        ("tg:f-a", "Maya", "world-building for weeks"),
        ("tg:f-b", "Jordan", "start on a long flight"),
        ("tg:f-c", "Priya", "reminds me of last year"),
    ):
        row = await create_book_whisper(
            test_store,
            sender_user_id=sender_id,
            sender_display_name=name,
            sender_note=note,
            source="want_list",
            custom_title=title,
            custom_author="Neal Stephenson",
        )
        await redeem_whisper(test_store, row["whisper_token"], recipient_phone=phone)

    want = await test_store.get_want_list(phone)
    row = next(r for r in want if title.lower() in (r.get("title") or "").lower())
    # Simulate catalog resolve: same title, numeric id on the discuss row.
    catalogish = dict(row)
    if catalogish.get("id") is None:
        # Force the lookup path that previously dropped custom_title friends.
        catalogish["id"] = 999001
        catalogish["title"] = title

    friends = await get_friend_whispers_for_book(
        test_store,
        phone,
        book_id=int(catalogish["id"]) if catalogish.get("id") else None,
        title=title,
    )
    assert len(friends) >= 3
    names = {f["sender_name"] for f in friends}
    assert {"Maya", "Jordan", "Priya"} <= names

    ctx = await build_memory_context_for_book(test_store, phone, catalogish)
    assert "Maya" in ctx and "Jordan" in ctx and "Priya" in ctx
    assert "world-building for weeks" in ctx
    assert "start on a long flight" in ctx
    # Whisper text copied into want_note must not become "Your note".
    assert "Your note" not in ctx


@pytest.mark.asyncio
async def test_discuss_payload_includes_all_friends(test_store):
    phone = "tg:m173_payload"
    title = "Payload Multi Friend Book"
    for sender_id, name, note in (
        ("tg:p-a", "Maya", "note one from maya"),
        ("tg:p-b", "Jordan", "note two from jordan"),
    ):
        row = await create_book_whisper(
            test_store,
            sender_user_id=sender_id,
            sender_display_name=name,
            sender_note=note,
            source="want_list",
            custom_title=title,
        )
        await redeem_whisper(test_store, row["whisper_token"], recipient_phone=phone)

    want = await test_store.get_want_list(phone)
    row = next(r for r in want if title.lower() in (r.get("title") or "").lower())
    book = await list_row_to_discuss_book(test_store, phone, row)
    desc = book["description"]
    assert "Maya" in desc and "Jordan" in desc
    assert "note one from maya" in desc
    assert "Your note" not in desc


def test_why_and_who_prompts_require_section_order():
    why = get_discuss_system("memory_query", discuss_submode="why_saved")
    assert "Synthesis" in why
    assert "About this book" in why
    who = get_discuss_system("memory_query", discuss_submode="who_recommended")
    assert "Synthesis" in who
    assert "each provided their own reason" in who.lower()  # forbidden in instructions
    thought = get_discuss_system("memory_query", discuss_submode="what_i_thought")
    assert "Synthesis" in thought
    assert thought.index("Synthesis") < thought.index("Memory (raw)")
    synth = get_discuss_system("memory_query", discuss_submode="memory_synthesis")
    assert "You were drawn" in synth or "were drawn" in synth.lower()


@pytest.mark.asyncio
async def test_named_why_saved_does_not_fall_back_to_latest_read(test_store):
    """'Why did I save Anathem?' must not resolve to an unrelated latest read."""
    from app.discuss_utils import resolve_discuss_books
    from app.memory_retrieve import resolve_memory_discuss_row

    phone = "tg:m173_named"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_read(phone, "Foundation", "Asimov", rating=5, read_note="loved it")
    await test_store.add_custom_want(
        phone, "Anathem Named", "Neal Stephenson", want_note="friend tip"
    )
    row = await resolve_memory_discuss_row(
        test_store, phone, "Why did I save Anathem Named?"
    )
    assert row is not None
    assert "Anathem" in (row.get("title") or "")
    books = await resolve_discuss_books(test_store, phone, "Why did I save Anathem Named?")
    assert len(books) == 1
    assert "Anathem" in books[0]["title"]
    assert "Foundation" not in books[0]["title"]


@pytest.mark.asyncio
async def test_want_list_includes_cross_catalog_orphan_ids(test_store, monkeypatch):
    """Want rows pointing at the alt catalog table must still appear in get_want_list."""
    from app.catalog_config import BOOKS_TABLE_GOODREADS, BOOKS_TABLE_OPENLIBRARY

    phone = "tg:m173_orphan"
    await test_store.get_or_create_user(phone)
    # Insert into books_ol even if active catalog is books (or vice versa).
    async with test_store.connection() as conn:
        await conn.execute(
            f"""
            INSERT OR REPLACE INTO {BOOKS_TABLE_OPENLIBRARY}
                (id, ol_work_key, title, author, description, embedding)
            VALUES (9100147, '/works/OL-m173-orphan', 'Orphan Anathem',
                    'Neal Stephenson', 'monks and math', X'00')
            """
        )
        await conn.execute(
            """
            INSERT OR REPLACE INTO want_list (user_phone, book_id, want_note)
            VALUES (?, 9100147, 'The world-building will stick with you for weeks')
            """,
            (phone,),
        )
        await conn.commit()

    monkeypatch.setenv("CATALOG_SOURCE", "goodreads")
    assert test_store._books_tbl() == BOOKS_TABLE_GOODREADS
    want = await test_store.get_want_list(phone)
    titles = {(r.get("title") or "") for r in want}
    assert "Orphan Anathem" in titles
    row = next(r for r in want if r.get("title") == "Orphan Anathem")
    assert row["id"] == 9100147
    book = await test_store.get_book_by_id(9100147)
    assert book is not None
    assert book["title"] == "Orphan Anathem"


def test_ensure_memory_raw_lists_all_friends_not_catalog():
    from app.memory_retrieve import ensure_memory_raw_section

    desc = (
        "## Raw memory\n"
        "Friend recommendations (attribute each to the named friend — NOT the user):\n"
        '- *Maya* (whisper): "world-building for weeks"\n'
        '- *Jordan* (whisper): "long flight"\n'
        '- *Priya* (whisper): "loved last year"\n\n'
        "## Catalog (About this book)\n"
        "A dense philosophical SF novel about monks. It explores parallel worlds."
    )
    books = [{"title": "Anathem", "description": desc}]
    bad = (
        "**Memory (raw)**\n"
        '- *Maya* said: "world-building for weeks"\n'
        '- *Maya* said: "world-building for weeks"\n'
        '- *Jordan* said: "long flight"\n\n'
        "**Synthesis**\n"
        'You were drawn to the world-building for weeks. '
        "Each provided their own reason for suggesting this book.\n\n"
        "**About this book**\nMonks in math."
    )
    fixed = ensure_memory_raw_section(bad, books, discuss_submode="why_saved")
    assert "**Synthesis**" in fixed
    assert "**About this book**" in fixed
    assert "*Maya*" in fixed and "*Jordan*" in fixed and "*Priya*" in fixed
    mem = fixed.split("**Synthesis**")[0]
    assert mem.count("world-building for weeks") == 1
    assert mem.count("long flight") == 1
    assert mem.count("loved last year") == 1
    assert "dense philosophical" not in mem.lower()
    assert "You were drawn" not in fixed
    assert "each provided their own reason" not in fixed.lower()
    # About must survive assembly
    about = fixed.split("**About this book**")[1]
    assert about.strip()
    # M1.73b: Synthesis names friends with narrative angles — not "3 friends" count filler
    syn = fixed.split("**Synthesis**")[1].split("**About")[0]
    assert "3 friends" not in syn.lower()
    assert "pointed you here" not in syn.lower()
    assert "Maya" in syn and "Jordan" in syn and "Priya" in syn


def test_why_synthesis_augments_single_friend_when_three_on_file():
    from app.memory_retrieve import ensure_memory_raw_section

    desc = (
        "## Raw memory\n"
        'Your note (the user wrote this): "my own denseness reason"\n'
        "Friend recommendations (attribute each to the named friend — NOT the user):\n"
        '- *Maya* (whisper): "world-building for weeks"\n'
        '- *Jordan* (whisper): "long flight"\n'
        '- *Priya* (whisper): "loved last year"\n\n'
        "## Catalog (About this book)\n"
        "A dense philosophical SF novel about monks."
    )
    books = [{"title": "Anathem", "description": desc}]
    llm = (
        "**Synthesis**\n"
        "You saved Anathem for denseness, and Maya recommended it for the world-building.\n\n"
        "**About this book**\nMonks."
    )
    fixed = ensure_memory_raw_section(llm, books, discuss_submode="why_saved")
    syn = fixed.split("**Synthesis**")[1].split("**About")[0]
    assert "3 friends" not in syn.lower()
    assert "pointed you here" not in syn.lower()
    # Keep the good weave; augment missing friends
    assert "denseness" in syn.lower()
    assert "Maya" in syn
    assert "Jordan" in syn and "Priya" in syn
    assert "Also:" in syn or "Jordan" in syn
    assert "my own denseness reason" in fixed.split("**Synthesis**")[0]


def test_ensure_memory_preserves_sections_when_llm_omits_headers():
    from app.memory_retrieve import ensure_memory_raw_section

    desc = (
        "## Raw memory\n"
        "Friend recommendations (attribute each to the named friend — NOT the user):\n"
        '- *Maya* (whisper): "world-building for weeks"\n'
        '- *Jordan* (whisper): "long flight"\n'
        '- *Priya* (whisper): "loved last year"\n\n'
        "## Catalog (About this book)\n"
        "A dense philosophical SF novel about monks."
    )
    books = [{"title": "Anathem", "description": desc}]
    # No section headers — old bug ate Synthesis/About entirely.
    blob = (
        'Maya said world-building for weeks. Jordan said long flight. '
        "Priya said loved last year. Three friends recommended Anathem."
    )
    fixed = ensure_memory_raw_section(blob, books, discuss_submode="why_saved")
    assert "**Memory (raw)**" in fixed
    assert "**Synthesis**" in fixed
    assert "**About this book**" in fixed
    assert "dense philosophical" in fixed.lower()
    mem = fixed.split("**Synthesis**")[0]
    assert mem.count("world-building for weeks") == 1


@pytest.mark.asyncio
async def test_build_memory_context_dedupes_friend_events(test_store):
    """Event history must not re-echo whisper text already listed under friends."""
    phone = "tg:m173_dedupe"
    title = "Dedupe Event Book"
    row = await create_book_whisper(
        test_store,
        sender_user_id="tg:d-a",
        sender_display_name="Maya",
        sender_note="unique whisper for dedupe test xyz",
        source="want_list",
        custom_title=title,
    )
    await redeem_whisper(test_store, row["whisper_token"], recipient_phone=phone)
    want = await test_store.get_want_list(phone)
    wrow = next(r for r in want if title.lower() in (r.get("title") or "").lower())
    ctx = await build_memory_context_for_book(test_store, phone, wrow)
    assert ctx.count("unique whisper for dedupe test xyz") == 1
