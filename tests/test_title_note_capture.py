"""WS-B — Title capture must confirm save before note prompt; orphan notes must not hit agent."""

from __future__ import annotations

import pytest

from app.pending_title_note import (
    clear_pending_title_note,
    find_row_after_title_capture,
    format_orphan_title_note_message,
    format_title_add_failed_message,
    get_pending_title_note,
    resolve_row_for_pending_note,
    set_pending_title_note,
)


def test_failure_messages_are_actionable():
    assert "couldn't save" in format_title_add_failed_message().lower()
    assert "don't have that save" in format_orphan_title_note_message().lower()


@pytest.mark.asyncio
async def test_find_row_after_title_capture_want(test_store):
    phone = "+15559999310"
    await test_store.add_custom_want(phone, "Klara and the Sun", "Kazuo Ishiguro")
    row = await find_row_after_title_capture(
        test_store,
        phone,
        display_title="Klara and the Sun",
        author="Kazuo Ishiguro",
        destination="want",
    )
    assert row is not None
    assert "Klara" in (row.get("title") or "")


@pytest.mark.asyncio
async def test_find_row_after_title_capture_missing(test_store):
    phone = "+15559999311"
    await test_store.get_or_create_user(phone)
    row = await find_row_after_title_capture(
        test_store,
        phone,
        display_title="Not On Shelf",
        author=None,
        destination="want",
    )
    assert row is None


@pytest.mark.asyncio
async def test_resolve_row_orphan_pending_clears(test_store):
    phone = "+15559999312"
    await test_store.add_custom_want(phone, "The Client", "John Grisham")
    await set_pending_title_note(
        test_store,
        phone,
        title="The Client",
        author="John Grisham",
    )
    pending = await get_pending_title_note(test_store, phone)
    assert pending is not None
    # Remove row so note wait is orphaned
    async with test_store.connection() as conn:
        await conn.execute(
            "DELETE FROM want_list_custom WHERE user_phone = ? AND title LIKE ?",
            (phone, "%Client%"),
        )
        await conn.commit()
    row = await resolve_row_for_pending_note(test_store, phone, pending)
    assert row is None
    await clear_pending_title_note(test_store, phone)
    assert await get_pending_title_note(test_store, phone) is None
