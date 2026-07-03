"""Custom ↔ catalog dedupe when adding to read and want lists."""

from __future__ import annotations

import pytest

from app.action_runner import run_action_plan

pytestmark = pytest.mark.usefixtures("bind_stores")

PHONE = "+15559999600"


@pytest.mark.asyncio
async def test_add_catalog_read_upgrades_matching_custom_row(test_store):
    await test_store.add_custom_read(PHONE, "Dune", "Unknown", read_note="from import")

    added, _ = await test_store.add_to_read_list(PHONE, 3)
    assert added is True

    read_list = await test_store.get_read_list(PHONE)
    assert len(read_list) == 1
    assert read_list[0]["id"] == 3
    assert read_list[0]["title"] == "Dune"
    assert read_list[0]["author"] == "Frank Herbert"
    assert read_list[0].get("read_note") == "from import"


@pytest.mark.asyncio
async def test_add_catalog_read_cleans_custom_when_already_on_catalog(test_store):
    await test_store.add_custom_read(PHONE, "Dune", None)
    await test_store.add_to_read_list(PHONE, 3)

    added, _ = await test_store.add_to_read_list(PHONE, 3)
    assert added is False

    read_list = await test_store.get_read_list(PHONE)
    assert len(read_list) == 1
    assert read_list[0]["id"] == 3


@pytest.mark.asyncio
async def test_log_read_add_dune_upgrades_custom_via_intake(test_store):
    await test_store.add_custom_read(PHONE, "Dune", "Unknown")

    reply, _ = await run_action_plan(
        {
            "phone": PHONE,
            "user_msg": "please add Dune to my read list",
            "action_plan": ["log_read"],
            "entities": {
                "title": "Dune",
                "finished_book": {"title": "Dune", "author": None},
            },
            "read_list": [],
        },
        test_store,
    )
    assert "Dune" in reply

    read_list = await test_store.get_read_list(PHONE)
    assert len(read_list) == 1
    assert read_list[0]["id"] == 3
    assert read_list[0]["author"] == "Frank Herbert"


@pytest.mark.asyncio
async def test_add_catalog_want_upgrades_matching_custom_row(test_store):
    await test_store.add_custom_want(
        PHONE,
        "Dune",
        "Unknown",
        want_note="Martin recommended",
    )

    status = await test_store.add_to_want_list(PHONE, 3)
    assert status == "added"

    want_list = await test_store.get_want_list(PHONE)
    assert len(want_list) == 1
    assert want_list[0]["id"] == 3
    assert want_list[0]["title"] == "Dune"
    assert want_list[0].get("want_note") == "Martin recommended"


@pytest.mark.asyncio
async def test_add_custom_want_upgrades_to_catalog_when_match_exists(test_store):
    added = await test_store.add_custom_want(PHONE, "Dune", "Frank Herbert")
    assert added is True

    want_list = await test_store.get_want_list(PHONE)
    assert len(want_list) == 1
    assert want_list[0]["id"] == 3
    assert want_list[0]["title"] == "Dune"


@pytest.mark.asyncio
async def test_add_custom_read_upgrades_to_catalog_when_match_exists(test_store):
    added = await test_store.add_custom_read(PHONE, "Dune")
    assert added is True

    read_list = await test_store.get_read_list(PHONE)
    assert len(read_list) == 1
    assert read_list[0]["id"] == 3
    assert read_list[0]["author"] == "Frank Herbert"
