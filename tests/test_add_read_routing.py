"""Regression: explicit add-to-read-list routing."""

from __future__ import annotations

import pytest

from app.intent_utils import looks_like_add_read_request
from app.nodes.intake import intake_node
from app.read_log import extract_add_read_title

pytestmark = pytest.mark.usefixtures("bind_stores")

PHONE = "+15559999400"


def test_looks_like_add_read_request():
    assert looks_like_add_read_request("please add Dune to my read list")
    assert looks_like_add_read_request("add The Martian to my read list")
    assert not looks_like_add_read_request("add first")
    assert not looks_like_add_read_request("please add Code of Capital to my want list")


def test_extract_add_read_title():
    title, author = extract_add_read_title("please add Dune to my read list")
    assert title == "Dune"
    assert author is None
    title, author = extract_add_read_title("add Dune by Frank Herbert to my read list")
    assert title == "Dune"
    assert author == "Frank Herbert"


@pytest.mark.asyncio
async def test_intake_routes_add_dune_to_read_list(test_store):
    state = await intake_node(
        {
            "phone": PHONE,
            "user_msg": "please add Dune to my read list",
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["log_read"]
    assert state["intent"] == "add_read"
    assert state["entities"]["title"] == "Dune"
