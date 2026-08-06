"""M1.91 Phase D — confirm UX + capture regression guards."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.usefixtures("bind_stores")

from app.onboarding import format_import_confirmation, import_confirmation_follow_up
from app.paste_import_session import import_expects_want_continuation
from app.paste_import import parse_combined_import


def test_d5_shared_follow_up_on_want_and_read():
    want = format_import_confirmation(count=1, list_type="want")
    read = format_import_confirmation(count=1, list_type="read")
    follow = import_confirmation_follow_up()
    assert follow in want
    assert follow in read
    assert "You can paste want or read lists anytime." in follow
    assert "**What would you like to do next?**" in follow


def test_d7_note_only_copy_shape():
    text = format_import_confirmation(
        count=0,
        list_type="want",
        parsed_count=1,
        skipped_count=1,
        notes_count=1,
        skipped_titles=["Project Hail Mary"],
    )
    assert "only saved personal notes on 1 book" in text
    assert "nothing new added" not in text
    assert import_confirmation_follow_up() in text


@pytest.mark.asyncio
async def test_d5_d6_read_import_always_shows_menu(test_store):
    from app.action_runner import run_action_plan
    from app.nodes.intake import intake_node

    phone = "test:phase_d_menu"
    # Split-shaped read chunk still expects want continuation, but menu stays.
    msg = (
        "Books I've finished recently:\n"
        "Dune (absolutely loved it)\n"
        "The Martian (also incredible)"
    )
    state = await intake_node(
        {
            "phone": phone,
            "user_msg": msg,
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["import_reads"]
    assert state["entities"].get("import_expects_want_continuation") is True
    reply, _ = await run_action_plan(state, test_store)
    assert "What would you like to do next?" in reply
    assert "You can paste want or read lists anytime." in reply
    assert "want-to-read" in reply.casefold()
    assert "~90" in reply


@pytest.mark.asyncio
async def test_d8_annotated_one_liner_confirm_family(test_store):
    from app.action_runner import run_action_plan
    from app.nodes.intake import intake_node

    phone = "test:phase_d_c5"
    msg = "Want:\nProject Hail Mary because Anna recommended it"
    state = await intake_node(
        {
            "phone": phone,
            "user_msg": msg,
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["import_wants"]
    reply, _ = await run_action_plan(state, test_store)
    assert "Reading Memory" in reply
    assert "What would you like to do next?" in reply
    wants = await test_store.get_want_list(phone)
    row = next(w for w in wants if "Hail Mary" in (w.get("title") or ""))
    assert "Anna" in (row.get("want_note") or "")


@pytest.mark.asyncio
async def test_d9_unannotated_short_chat_stays_short(test_store):
    from app.action_runner import run_action_plan
    from app.nodes.intake import intake_node

    phone = "test:phase_d_short"
    msg = "I just finished reading The Martian"
    state = await intake_node(
        {
            "phone": phone,
            "user_msg": msg,
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["log_read"]
    reply, _ = await run_action_plan(state, test_store)
    assert "Reading Memory" not in reply or "already" in reply.casefold()
    assert "What would you like to do next?" not in reply


def test_d6_provenance_one_liner_skips_split_window():
    msg = "Read:\nBought The Martian after hearing Lex Fridman mention it"
    combined = parse_combined_import(msg)
    assert not import_expects_want_continuation(
        msg, combined, paste_continuation=False
    )
