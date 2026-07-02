"""Read list ↔ want list mutual exclusion."""

import pytest

from app.list_sync import ReadLogOutcome, format_single_read_reply


@pytest.mark.asyncio
async def test_read_removes_from_want(test_store):
    phone = "+15559990001"
    await test_store.get_or_create_user(phone)
    await test_store.add_to_want_list(phone, 1)
    assert await test_store.get_want_list(phone)

    added, removed = await test_store.add_to_read_list(phone, 1, rating=5)
    assert added is True
    assert removed is True
    assert not await test_store.get_want_list(phone)


@pytest.mark.asyncio
async def test_want_rejects_book_on_read_list(test_store):
    phone = "+15559990002"
    await test_store.get_or_create_user(phone)
    await test_store.add_to_read_list(phone, 1)

    status = await test_store.add_to_want_list(phone, 1)
    assert status == "on_read_list"
    assert not await test_store.get_want_list(phone)


@pytest.mark.asyncio
async def test_prune_want_when_listing(test_store):
    phone = "+15559990003"
    await test_store.get_or_create_user(phone)
    async with test_store.connection() as conn:
        await conn.execute(
            "INSERT INTO read_list (user_phone, book_id, finished_at) VALUES (?, ?, ?)",
            (phone, 1, "2026-01-01"),
        )
        await conn.execute(
            "INSERT INTO want_list (user_phone, book_id) VALUES (?, ?)",
            (phone, 1),
        )
        await conn.commit()

    want = await test_store.get_want_list(phone)
    assert want == []


def test_read_log_message_when_removed_from_want():
    msg = format_single_read_reply(
        "Siddhartha",
        "Hermann Hesse",
        outcome=ReadLogOutcome(newly_added=True, removed_from_want=True),
        only_log=True,
    )
    assert "removed it from your want list" in msg


def test_read_log_only_log_nudges_recommend_not_find():
    msg = format_single_read_reply(
        "The Martian",
        "Andy Weir",
        outcome=ReadLogOutcome(newly_added=True),
        only_log=True,
    )
    assert "what should i read next" in msg.lower()
    assert "find next" not in msg.lower()


@pytest.mark.asyncio
async def test_read_removes_want_by_title_not_only_id(test_store):
    """Different catalog editions of the same title should not stay on want list."""
    from tests.conftest import _fake_embedding

    phone = "+15559990004"
    await test_store.get_or_create_user(phone)
    async with test_store.connection() as conn:
        await conn.execute(
            """
            INSERT INTO books
                (id, goodreads_id, title, author, isbn13, genres, avg_rating, page_count, description, embedding)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                5,
                5,
                "The Book Thief",
                "Markus Zusak",
                "9780375831003",
                "historical-fiction",
                4.4,
                552,
                "Liesel steals books in Nazi Germany.",
                _fake_embedding(5),
            ),
        )
        await conn.execute(
            """
            INSERT INTO books
                (id, goodreads_id, title, author, isbn13, genres, avg_rating, page_count, description, embedding)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                6,
                6,
                "The Book Thief",
                "Markus Zusak",
                "9783758522138",
                "historical-fiction",
                4.3,
                550,
                "Another edition of The Book Thief.",
                _fake_embedding(6),
            ),
        )
        await conn.commit()

    await test_store.add_to_want_list(phone, 5)
    assert len(await test_store.get_want_list(phone)) == 1

    added, removed = await test_store.add_to_read_list(phone, 6, rating=5)
    assert added is True
    assert removed is True
    assert await test_store.get_want_list(phone) == []


def test_single_read_reply_dnf_only_log():
    msg = format_single_read_reply(
        "Angela's Ashes",
        "Frank McCourt",
        outcome=ReadLogOutcome(newly_added=True, dnf=True),
        only_log=True,
        rating=2,
    )
    assert "didn't finish" in msg.lower()


def test_custom_read_reply_dnf():
    from app.list_sync import format_custom_read_reply

    msg = format_custom_read_reply("Angela's Ashes", rating=2)
    assert "didn't finish" in msg.lower()
    assert "Angela's Ashes" in msg
