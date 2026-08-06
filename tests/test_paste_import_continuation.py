"""Paste continuation must not swallow normal chat after import."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.usefixtures("bind_stores")

from app.action_runner import run_action_plan
from app.nodes.intake import intake_node
from app.paste_import import parse_combined_import as parse_combined
from app.paste_import_session import (
    get_pending_import_section,
    import_expects_want_continuation,
    looks_like_paste_continuation,
)


READ_CHUNK = """\
Books I've finished recently:
Dune (absolutely loved it)
Project Hail Mary (also incredible)
The Elegant Universe (DNF around halfway)"""

WANT_CHUNK = """\
Need to get to:
Hyperion
River of Doubt
Code of Capital because Martin recommended it"""


def test_rec_question_is_not_paste_continuation():
    assert not looks_like_paste_continuation("What should I read next?", "read")


def test_find_book_is_not_paste_continuation():
    assert not looks_like_paste_continuation("Help me find #2", "want")


def test_single_title_line_can_still_continue():
    assert looks_like_paste_continuation(
        "Material World by Ed Conway - bought it and waiting",
        "want",
    )


def test_read_intro_chunk_expects_want_continuation():
    combined = parse_combined(READ_CHUNK)
    assert import_expects_want_continuation(
        READ_CHUNK,
        combined,
        paste_continuation=False,
    )


def test_want_continuation_chunk_does_not_expect_more():
    combined = parse_combined(WANT_CHUNK)
    assert not import_expects_want_continuation(
        WANT_CHUNK,
        combined,
        paste_continuation=True,
    )


def test_combined_paste_does_not_expect_continuation():
    combined = parse_combined(f"{READ_CHUNK}\n\n{WANT_CHUNK}")
    assert combined.is_combined
    assert not import_expects_want_continuation(
        f"{READ_CHUNK}\n\n{WANT_CHUNK}",
        combined,
        paste_continuation=False,
    )


@pytest.mark.asyncio
async def test_split_paste_chunk2_routes_to_import_wants(test_store):
    phone = "+15559999500"
    state1 = await intake_node(
        {
            "phone": phone,
            "user_msg": READ_CHUNK,
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state1["action_plan"] == ["import_reads"]
    assert state1["entities"].get("import_expects_want_continuation") is True

    reply, _ = await run_action_plan({**state1, "stream": None}, test_store)
    assert await get_pending_import_section(test_store, phone) == "read"

    state2 = await intake_node(
        {
            "phone": phone,
            "user_msg": WANT_CHUNK,
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state2["action_plan"] == ["import_wants"]
    assert not state2["entities"].get("import_expects_want_continuation")

    reply, _ = await run_action_plan({**state2, "stream": None}, test_store)
    assert reply is not None
    assert "want list" in reply.lower()
    assert await get_pending_import_section(test_store, phone) is None

    want_rows = await test_store.get_want_list(phone)
    titles = {row.get("title") for row in want_rows}
    assert "Hyperion" in titles or any("Hyperion" in (t or "") for t in titles)


def test_annotated_read_one_liner_does_not_expect_want_continuation():
    msg = "Read:\nBought Circe after hearing Lex Fridman mention it"
    combined = parse_combined(msg)
    assert not import_expects_want_continuation(
        msg, combined, paste_continuation=False
    )


@pytest.mark.asyncio
async def test_plain_multiline_read_list_does_not_expect_want_continuation(test_store):
    msg = "Dune\nThe Martian\nProject Hail Mary"
    combined = parse_combined(msg)
    assert not import_expects_want_continuation(msg, combined, paste_continuation=False)

    state = await intake_node(
        {
            "phone": "+15559999501",
            "user_msg": msg,
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["import_reads"]
    assert not state["entities"].get("import_expects_want_continuation")
