"""Logging a finished book should promote the existing want-list row."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.usefixtures("bind_stores")

from app.store import Store


@pytest.mark.asyncio
async def test_promote_custom_want_preserves_title_and_author(test_store):
    phone = "+15559999100"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(
        phone,
        "The Brothers Karamazov",
        "Fyodor Dostoevsky",
        want_note="Long Russian classic for winter",
    )

    want_row = await test_store.find_want_list_row(phone, "Brothers Karamazov")
    assert want_row is not None
    assert want_row["title"] == "The Brothers Karamazov"

    added, removed, title, author = await test_store.promote_want_row_to_read(
        phone,
        want_row,
        rating=5,
    )
    assert added is True
    assert removed is True
    assert title == "The Brothers Karamazov"
    assert "Dostoevsky" in author

    read_list = await test_store.get_read_list(phone)
    assert any(r["title"] == "The Brothers Karamazov" for r in read_list)
    want_list = await test_store.get_want_list(phone)
    assert not any("Karamazov" in (w.get("title") or "") for w in want_list)
