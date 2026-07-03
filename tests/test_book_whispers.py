"""M1.696 Phase 1 — book_whispers + friend_recommendations data layer."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from app.book_whispers import (
    compute_whisper_expires_at,
    create_book_whisper,
    generate_whisper_token,
    get_book_whisper_by_token,
    is_whisper_expired,
    is_whisper_redeemable,
    is_whisper_redeemed,
    mark_whisper_redeemed,
)

SENDER = "tg:111"
RECIPIENT = "tg:222"


@pytest.mark.asyncio
async def test_book_whispers_and_friend_recommendations_tables_exist(test_store):
    async with test_store.connection() as conn:
        for table in ("book_whispers", "friend_recommendations"):
            cur = await conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                (table,),
            )
            assert await cur.fetchone() is not None


def test_generate_whisper_token_is_url_safe_and_unique():
    a = generate_whisper_token()
    b = generate_whisper_token()
    assert a != b
    assert " " not in a
    assert len(a) >= 16


@pytest.mark.asyncio
async def test_create_and_lookup_catalog_whisper(test_store):
    token = generate_whisper_token()
    row = await create_book_whisper(
        test_store,
        sender_user_id=SENDER,
        sender_display_name="Alex",
        sender_note="you will love the nested stories",
        source="last_rec",
        book_id=1,
        whisper_token=token,
    )
    assert row["whisper_token"] == token
    assert row["book_id"] == 1
    assert row["source"] == "last_rec"
    assert row["sender_note"] == "you will love the nested stories"
    assert row["redeemed_at"] is None

    loaded = await get_book_whisper_by_token(test_store, token)
    assert loaded is not None
    assert loaded["id"] == row["id"]
    assert loaded["sender_display_name"] == "Alex"


@pytest.mark.asyncio
async def test_create_custom_title_whisper_without_book_id(test_store):
    row = await create_book_whisper(
        test_store,
        sender_user_id=SENDER,
        sender_display_name="Alex",
        sender_note="Martin said best econ book ever",
        source="want_list",
        custom_title="Code of Capital",
        custom_author="Katharina Pistor",
    )
    assert row["book_id"] is None
    assert row["custom_title"] == "Code of Capital"
    assert row["custom_author"] == "Katharina Pistor"
    assert row["source"] == "want_list"


@pytest.mark.asyncio
async def test_create_whisper_rejects_short_note(test_store):
    with pytest.raises(ValueError, match="at least 3 words"):
        await create_book_whisper(
            test_store,
            sender_user_id=SENDER,
            sender_display_name="Alex",
            sender_note="too short",
            source="read_list",
            custom_title="Dune",
        )


@pytest.mark.asyncio
async def test_create_whisper_requires_book_reference(test_store):
    with pytest.raises(ValueError, match="book_id or custom_title"):
        await create_book_whisper(
            test_store,
            sender_user_id=SENDER,
            sender_display_name="Alex",
            sender_note="great book you should read",
            source="catalog",
        )


@pytest.mark.asyncio
async def test_expired_whisper_detected(test_store):
    created = datetime.utcnow() - timedelta(days=31)
    expires = compute_whisper_expires_at(created_at=created, ttl_days=30)
    row = await create_book_whisper(
        test_store,
        sender_user_id=SENDER,
        sender_display_name="Alex",
        sender_note="great book you should read",
        source="want_list",
        custom_title="Hyperion",
        created_at=created.isoformat(),
        expires_at=expires,
    )
    assert is_whisper_expired(row)
    assert not is_whisper_redeemable(row)


@pytest.mark.asyncio
async def test_mark_whisper_redeemed(test_store):
    row = await create_book_whisper(
        test_store,
        sender_user_id=SENDER,
        sender_display_name="Alex",
        sender_note="great book you should read",
        source="want_list",
        custom_title="Hyperion",
    )
    assert not is_whisper_redeemed(row)

    redeemed = await mark_whisper_redeemed(
        test_store,
        row["whisper_token"],
        redeemed_by_user_id=RECIPIENT,
    )
    assert redeemed is not None
    assert redeemed["redeemed_by_user_id"] == RECIPIENT
    assert redeemed["redeemed_at"] is not None
    assert is_whisper_redeemed(redeemed)
    assert not is_whisper_redeemable(redeemed)

    reloaded = await get_book_whisper_by_token(test_store, row["whisper_token"])
    assert reloaded is not None
    assert reloaded["redeemed_by_user_id"] == RECIPIENT


@pytest.mark.asyncio
async def test_get_whisper_by_token_missing_returns_none(test_store):
    assert await get_book_whisper_by_token(test_store, "nonexistent-token") is None
    assert await get_book_whisper_by_token(test_store, "") is None
