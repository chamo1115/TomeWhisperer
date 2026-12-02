"""Book card — started reading / DNF / status keyboard (M1.71.2)."""

from __future__ import annotations

import pytest

from app.book_card import BookCardRef, book_card_status_keyboard, status_label_for
from app.book_card_actions import (
    apply_status_clear_reading,
    apply_status_dnf,
    apply_status_started_reading,
    resolve_card_list_status,
)
from app.reading_sessions import fetch_currently_reading
from tests.test_backlog_rank import _insert_book


def test_status_keyboard_want_includes_started():
    ref = BookCardRef(kind="id", book_id=7)
    kb = str(book_card_status_keyboard(ref, status="want"))
    assert "Started reading" in kb
    assert "Mark as Finished" in kb
    assert "Put on Want" not in kb


def test_status_keyboard_reading_includes_dnf_and_back():
    ref = BookCardRef(kind="id", book_id=7)
    kb = str(book_card_status_keyboard(ref, status="reading"))
    assert "Did not finish" in kb
    assert "Back to TBR only" in kb
    assert "Started reading" not in kb


def test_status_label_reading():
    assert status_label_for("reading") == "Currently reading"


@pytest.mark.asyncio
async def test_card_status_actions_flow(test_store):
    phone = "+card-reading"
    await test_store.get_or_create_user(phone)
    async with test_store.connection() as conn:
        await _insert_book(conn, 771, "Card Flow Book", "Author", 300, "fiction")
        await conn.commit()
    await test_store.add_to_want_list(phone, 771)
    want_rows = await test_store.get_want_list(phone)
    row = want_rows[0]

    assert await resolve_card_list_status(test_store, phone, row) == "want"
    await apply_status_started_reading(test_store, phone, row)
    assert await resolve_card_list_status(test_store, phone, row) == "reading"
    assert len(await fetch_currently_reading(test_store, phone)) == 1

    await apply_status_clear_reading(test_store, phone, row)
    assert await resolve_card_list_status(test_store, phone, row) == "want"
    assert await fetch_currently_reading(test_store, phone) == []

    await apply_status_started_reading(test_store, phone, row)
    await apply_status_dnf(test_store, phone, row)
    assert await resolve_card_list_status(test_store, phone, row) == "read"
    assert await test_store.is_on_read_list(phone, 771)


@pytest.mark.asyncio
async def test_cleared_started_closes_session(test_store):
    phone = "+card-clear"
    await test_store.get_or_create_user(phone)
    async with test_store.connection() as conn:
        await _insert_book(conn, 772, "Pause Me", "Author", 200, "fiction")
        await conn.commit()
    await test_store.add_to_want_list(phone, 772)
    row = (await test_store.get_want_list(phone))[0]
    from app.reading_sessions import record_started_reading

    await record_started_reading(test_store, phone, book_id=772, title="Pause Me")
    await apply_status_clear_reading(test_store, phone, row)
    assert await fetch_currently_reading(test_store, phone) == []
