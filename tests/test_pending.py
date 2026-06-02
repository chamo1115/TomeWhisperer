"""Tests for pending log_read / author disambiguation."""

import pytest

from app.pending import resolve_pending_author_reply

pytestmark = pytest.mark.usefixtures("bind_stores")


PENDING_SAPIENS = {
    "title": "Sapiens",
    "candidates": [
        {
            "id": 99,
            "title": "Sapiens: A Brief History of Humankind",
            "author": "Yuval Noah Harari",
        },
        {
            "id": 100,
            "title": "Sapiens. De animales a dioses",
            "author": "Yuval Noah Harari",
        },
    ],
}


def test_resolve_author_name():
    resolved = resolve_pending_author_reply("Yuval Noah Harari", PENDING_SAPIENS)
    assert resolved is not None
    assert resolved["title"] == "Sapiens"
    assert resolved["author"] == "Yuval Noah Harari"
    assert resolved.get("book_id") == 99


def test_resolve_does_not_trigger_on_new_rec():
    assert resolve_pending_author_reply("Recommend sci-fi books", PENDING_SAPIENS) is None


@pytest.mark.asyncio
async def test_pending_author_completes_log_read(test_store):
    from unittest.mock import AsyncMock, patch

    from app.graph import run_agent
    from app.pending import get_pending_log_read, set_pending_log_read

    phone = "+15559999001"
    await set_pending_log_read(
        test_store,
        phone,
        "Sapiens",
        PENDING_SAPIENS["candidates"],
    )
    assert await get_pending_log_read(test_store, phone) is not None

    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        mock_plan.return_value = (None, True)  # planner would fail; pending path must still work
        reply = await run_agent(phone, "Yuval Noah Harari")

    assert "Sapiens" in reply
    assert "TomeWhisperer" not in reply  # not help text
    assert await get_pending_log_read(test_store, phone) is None
    read = await test_store.get_read_list(phone)
    assert any("Sapiens" in b["title"] for b in read)
