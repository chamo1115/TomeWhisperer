"""Reader state Phase 5 — DecisionProfile + justify context."""

from __future__ import annotations

import pytest

from app.memory_retrieve import build_read_context_section_for_discuss
from app.reader_state import (
    PAGE_HEAVY_THRESHOLD,
    assess_justify_fit_warnings,
    build_decision_profile,
    format_decision_profile_for_justify,
)
from tests.conftest import _fake_embedding


@pytest.mark.asyncio
async def test_justify_context_includes_decision_profile(test_store):
    phone = "+phase5"
    await test_store.get_or_create_user(phone)
    async with test_store.connection() as conn:
        await conn.execute(
            """
            INSERT INTO books
                (id, goodreads_id, title, author, isbn13, genres, avg_rating, page_count, description, embedding)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                8801,
                8801,
                "Heavy TBR",
                "Author",
                "9780000008801",
                "fiction",
                4.0,
                900,
                "Long.",
                _fake_embedding(8801),
            ),
        )
        await _insert_finish(conn, 8800, "Prior Epic", 1100)
        await conn.commit()

    await test_store.add_to_read_list(phone, 8800, rating=5, read_note="epic")
    await test_store.add_to_want_list(phone, 8801)
    want_rows = await test_store.get_want_list(phone)
    pick = want_rows[0]

    section = await build_read_context_section_for_discuss(
        test_store,
        phone,
        pick=pick,
        discuss_intent="justify_prior",
        user_msg="why will I like Heavy TBR?",
    )
    assert "DecisionProfile" in section
    assert "Preferred fit anchors" in section
    assert "Honest non-fit" in section or "palate" in section.casefold()


async def _insert_finish(conn, book_id: int, title: str, pages: int) -> None:
    await conn.execute(
        """
        INSERT OR REPLACE INTO books
            (id, goodreads_id, title, author, isbn13, genres, avg_rating, page_count, description, embedding)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            book_id,
            book_id,
            title,
            "Author",
            f"97800000{book_id}",
            "fiction",
            4.5,
            pages,
            "Desc",
            _fake_embedding(book_id),
        ),
    )


def test_build_decision_profile_short_mood():
    state = {
        "trajectory": {"palate_cleanser_suggested": False},
        "persona": {"summary_lines": ["Recent genres (weighted): sf"]},
    }
    profile = build_decision_profile(state, "something short and light please")
    assert profile["prefer_short_reads"] is True


def _heavy_finish_state() -> dict:
    return {
        "trajectory": {
            "palate_cleanser_suggested": True,
            "last_finish_pages": 1100,
            "last_finish_title": "War",
        },
        "persona": {"summary_lines": []},
    }


def test_assess_non_fit_after_heavy_finish():
    profile = build_decision_profile(_heavy_finish_state(), "")
    pick = {"title": "Another Doorstop", "author": "A"}
    catalog = {"page_count": PAGE_HEAVY_THRESHOLD + 100}
    warnings = assess_justify_fit_warnings(pick, catalog, profile)
    assert warnings


def test_format_decision_profile_includes_warnings():
    text = format_decision_profile_for_justify(
        build_decision_profile(_heavy_finish_state(), ""),
        fit_warnings=["stack risk"],
    )
    assert "DecisionProfile" in text
    assert "stack risk" in text
