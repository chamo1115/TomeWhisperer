"""Pending uncertain import titles — confirm with *add Title*."""

from __future__ import annotations

import pytest

from app.action_runner import run_action_plan
from app.book_match import pick_exact_title_match, pick_best_match
from app.nodes.intake import intake_node
from app.pending import (
    get_pending_uncertain_wants,
    merge_pending_uncertain_wants,
    resolve_pending_uncertain_want_reply,
)
from app.paste_import import parse_combined_import, import_entries_to_dicts

pytestmark = pytest.mark.usefixtures("bind_stores")


def test_pick_exact_title_match_prefers_hyperion_not_fall():
    matches = [
        {"id": 1, "title": "The Fall of Hyperion", "author": "Dan Simmons"},
        {"id": 2, "title": "Hyperion", "author": "Dan Simmons"},
    ]
    exact = pick_exact_title_match("Hyperion", matches)
    assert exact is not None
    assert exact["title"] == "Hyperion"
    best = pick_best_match("Hyperion", matches)
    assert best is not None
    assert "Fall" not in best["title"] or best["title"] == "Hyperion"


def test_resolve_pending_uncertain_add_hyperion():
    pending = [{"fragment": "Hyperion", "want_note": None}]
    resolved = resolve_pending_uncertain_want_reply("add Hyperion", pending)
    assert resolved is not None
    assert resolved[0]["fragment"] == "Hyperion"


@pytest.mark.asyncio
async def test_intake_routes_add_hyperion_to_pending_confirm(test_store):
    phone = "+15559999200"
    await merge_pending_uncertain_wants(
        test_store,
        phone,
        [{"fragment": "Hyperion", "want_note": None}],
    )
    state = await intake_node(
        {
            "phone": phone,
            "user_msg": "add Hyperion",
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["add_want"]
    assert state["entities"]["pending_want_entries"][0]["fragment"] == "Hyperion"


@pytest.mark.asyncio
async def test_import_then_confirm_uncertain_want_exact_title(test_store, monkeypatch):
    phone = "+15559999201"
    msg = (
        "Books to read\n"
        "Dune\n"
        "Maybe Hyperion?"
    )
    combined = parse_combined_import(msg)
    assert combined.uncertain_entries
    uncertain = import_entries_to_dicts(combined.uncertain_entries, for_want=True)

    await run_action_plan(
        {
            "phone": phone,
            "user_msg": msg,
            "action_plan": ["import_wants"],
            "entities": {
                "import_titles": [e["fragment"] for e in import_entries_to_dicts(combined.want_entries, for_want=True)],
                "import_entries": import_entries_to_dicts(combined.want_entries, for_want=True),
                "import_uncertain_entries": uncertain,
                "import_truncated": False,
                "import_target": "want",
            },
            "read_list": [],
        },
        test_store,
    )
    pending = await get_pending_uncertain_wants(test_store, phone)
    assert any(row["fragment"] == "Hyperion" for row in pending)

    fall_id = 99991
    hyperion_id = 99992

    async def fake_search(title, author=None, limit=8):
        if title.lower() == "hyperion":
            return [
                {"id": fall_id, "title": "The Fall of Hyperion", "author": "Dan Simmons"},
                {"id": hyperion_id, "title": "Hyperion", "author": "Dan Simmons"},
            ]
        return []

    monkeypatch.setattr(test_store, "search_books_by_title_author", fake_search)

    reply, _ = await run_action_plan(
        {
            "phone": phone,
            "user_msg": "add Hyperion",
            "action_plan": ["add_want"],
            "entities": {"pending_want_entries": pending},
            "read_list": [],
        },
        test_store,
    )
    assert "Fall of Hyperion" not in reply
    assert "Hyperion" in reply
    want_ids = await test_store.get_want_list_ids(phone)
    assert hyperion_id in want_ids
    assert fall_id not in want_ids
    pending_after = await get_pending_uncertain_wants(test_store, phone)
    assert not any(row["fragment"] == "Hyperion" for row in pending_after)
