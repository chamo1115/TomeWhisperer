"""M1.696 Phase 2.1–2.2 — whisper routing, resolution, and two-turn sender flow."""

from __future__ import annotations

import pytest

from app.action_runner import run_action_plan
from app.book_whispers import get_book_whisper_by_token
from app.nodes.intake import intake_node
from app.pending_whisper import get_pending_whisper
from app.whisper_share import (
    is_whisper_ambiguous_request,
    looks_like_whisper_request,
    parse_whisper_list_ordinal,
    parse_whisper_ordinal,
    resolve_whisper_target,
)

pytestmark = pytest.mark.usefixtures("bind_stores")

PHONE = "+15559999300"


def test_looks_like_whisper_request_positive():
    assert looks_like_whisper_request("whisper Code of Capital to a friend")
    assert looks_like_whisper_request("send Hyperion to a friend")
    assert looks_like_whisper_request("whisper second to a friend")
    assert looks_like_whisper_request("whisper #2 from my read list")
    assert looks_like_whisper_request("whisper number 2 from my read list")
    assert looks_like_whisper_request("whisper 2 from my want list to a friend")
    assert looks_like_whisper_request("whisper first to a freiend")


def test_normalize_whisper_friend_typo():
    from app.whisper_share import normalize_whisper_message

    assert "to a friend" in normalize_whisper_message("whisper first to a freiend").lower()


def test_looks_like_whisper_request_negative():
    assert not looks_like_whisper_request("Why did I save Code of Capital?")
    assert not looks_like_whisper_request("What should I read next?")
    assert not looks_like_whisper_request("help me find Dune")
    assert not looks_like_whisper_request("list my read list")


def test_parse_whisper_ordinal():
    assert parse_whisper_ordinal("second") == 2
    assert parse_whisper_ordinal("third") == 3
    assert parse_whisper_ordinal("number 2") == 2
    assert parse_whisper_ordinal("#2") == 2
    assert parse_whisper_ordinal("Code of Capital") is None


def test_parse_whisper_list_ordinal_read_list():
    assert parse_whisper_list_ordinal("whisper #2 from my read list") == ("read", 2)
    assert parse_whisper_list_ordinal("whisper number 2 from my read list") == ("read", 2)
    assert parse_whisper_list_ordinal("whisper second from my read list to a friend") == (
        "read",
        2,
    )


@pytest.mark.asyncio
async def test_whisper_third_after_backlog_rec(test_store):
    """Backlog rec picks (custom want rows) must support whisper ordinals."""
    from app.find_book_context import record_backlog_recommendation_session

    picks = [
        {"key": "custom:0", "title": "The Master and Margarita", "author": "Bulgakov"},
        {"key": "custom:1", "title": "The Remains of the Day", "author": "Ishiguro"},
        {"key": "custom:2", "title": "Anna Karenina", "author": "Tolstoy"},
    ]
    await record_backlog_recommendation_session(test_store, PHONE, picks)
    target = await resolve_whisper_target(
        test_store,
        PHONE,
        "whisper third to a friend",
    )
    assert target is not None
    assert target.source == "last_rec"
    assert "Anna Karenina" in target.display_title


@pytest.mark.asyncio
async def test_whisper_third_after_partial_stream_parse(test_store):
    """Numbered-line fallback when stream title matching is incomplete."""
    from app.find_book_context import (
        load_find_book_session,
        record_backlog_recommendation_session,
        reconcile_backlog_stream_picks,
    )

    cleaned = (
        "Here are three picks:\n\n"
        "1. *The Master and Margarita* by Mikhail Bulgakov\n"
        "2. *The Remains of the Day* by Kazuo Ishiguro\n"
        "3. *Anna Karenina* by Leo Tolstoy\n"
    )
    candidates = [
        {"key": "custom:0", "title": "The Master and Margarita", "author": "Bulgakov"},
        {"key": "custom:1", "title": "The Remains of the Day", "author": "Ishiguro"},
        {"key": "custom:2", "title": "Anna Karenina", "author": "Tolstoy"},
    ]
    merged = reconcile_backlog_stream_picks(cleaned, candidates, parsed=[])
    assert len(merged) == 3
    await record_backlog_recommendation_session(test_store, PHONE, merged)
    session = await load_find_book_session(test_store, PHONE)
    assert len(session.get("rec_pick_books") or []) == 3

    target = await resolve_whisper_target(
        test_store,
        PHONE,
        "whisper third to a friend",
    )
    assert target is not None
    assert "Anna Karenina" in target.display_title


def test_parse_whisper_list_ordinal():
    assert parse_whisper_list_ordinal("whisper #2 from my want list to a friend") == ("want", 2)
    assert parse_whisper_list_ordinal("whisper second from my read list to a friend") == ("read", 2)
    assert parse_whisper_list_ordinal("whisper Dune to a friend") is None


@pytest.mark.asyncio
async def test_resolve_read_list_ordinal_by_number(test_store):
    """Read list ordinal — same # / number / word forms as want list."""
    await test_store.add_custom_read(PHONE, "First Read", "Author A")
    await test_store.add_custom_read(PHONE, "Energy and Civilization: A History", "Vaclav Smil")
    rows = await test_store.get_read_list(PHONE)
    assert len(rows) >= 2

    target = await resolve_whisper_target(
        test_store,
        PHONE,
        "whisper number 2 from my read list",
    )
    assert target is not None
    assert target.source == "read_list"
    assert target.display_title == rows[1]["title"]


@pytest.mark.asyncio
async def test_intake_whisper_read_list_not_list_display(test_store):
    from app.nodes.intake import intake_node

    await test_store.add_to_read_list(PHONE, 3)
    state = await intake_node(
        {
            "phone": PHONE,
            "user_msg": "whisper number 2 from my read list",
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["whisper"]
    assert state["intent"] == "whisper"


@pytest.mark.asyncio
async def test_whisper_read_list_two_turn_by_title(test_store):
    await test_store.add_to_read_list(PHONE, 3)

    reply1, _ = await run_action_plan(
        {
            "phone": PHONE,
            "user_msg": "whisper Dune to a friend",
            "action_plan": ["whisper"],
            "entities": {},
            "read_list": [],
        },
        test_store,
    )
    assert "Dune" in reply1
    assert "What would you like to tell them" in reply1

    reply2, _ = await run_action_plan(
        {
            "phone": PHONE,
            "user_msg": "the desert politics are unforgettable",
            "action_plan": ["whisper"],
            "entities": {"whisper_note": "the desert politics are unforgettable"},
            "read_list": [],
        },
        test_store,
    )
    assert "**Whisper saved**" in reply2


@pytest.mark.asyncio
async def test_resolve_want_list_ordinal_w007(test_store):
    """W007 — whisper #2 from my want list."""
    await test_store.add_custom_want(PHONE, "First Want", "Author A")
    await test_store.add_custom_want(PHONE, "Second Want", "Author B")
    rows = await test_store.get_want_list(PHONE)
    assert len(rows) >= 2

    target = await resolve_whisper_target(
        test_store,
        PHONE,
        "whisper #2 from my want list to a friend",
    )
    assert target is not None
    assert target.source == "want_list"
    assert target.display_title == rows[1]["title"]


@pytest.mark.asyncio
async def test_resolve_conversation_focus_w008(test_store):
    """W008 — whisper this to a friend after discuss focus."""
    from app.find_book_context import set_list_discuss_focus

    await set_list_discuss_focus(test_store, PHONE, title="Hyperion")
    target = await resolve_whisper_target(
        test_store,
        PHONE,
        "whisper this to a friend",
    )
    assert target is not None
    assert target.source == "conversation_focus"
    assert target.display_title == "Hyperion"


def test_is_whisper_ambiguous_w009():
    assert is_whisper_ambiguous_request("whisper a book to a friend")
    assert not is_whisper_ambiguous_request("whisper Dune to a friend")


@pytest.mark.asyncio
async def test_whisper_clarifier_w009_no_pending(test_store):
    """W009 — ambiguous target → clarifier, no pending_whisper."""
    reply, _ = await run_action_plan(
        {
            "phone": PHONE,
            "user_msg": "whisper a book to a friend",
            "action_plan": ["whisper"],
            "entities": {},
            "read_list": [],
        },
        test_store,
    )
    assert "Which book" in reply
    assert await get_pending_whisper(test_store, PHONE) is None


@pytest.mark.asyncio
async def test_whisper_conversation_focus_two_turn(test_store):
    from app.find_book_context import set_list_discuss_focus

    await test_store.add_to_read_list(PHONE, 3)
    await set_list_discuss_focus(test_store, PHONE, title="Dune", book_id=3)

    reply1, _ = await run_action_plan(
        {
            "phone": PHONE,
            "user_msg": "whisper this to a friend",
            "action_plan": ["whisper"],
            "entities": {},
            "read_list": [],
        },
        test_store,
    )
    assert "Dune" in reply1
    pending = await get_pending_whisper(test_store, PHONE)
    assert pending is not None
    assert pending["source"] == "conversation_focus"


@pytest.mark.asyncio
async def test_resolve_want_list_title(test_store):
    await test_store.add_custom_want(PHONE, "Code of Capital", "Katharina Pistor")
    target = await resolve_whisper_target(
        test_store,
        PHONE,
        "whisper Code of Capital to a friend",
    )
    assert target is not None
    assert target.source == "want_list"
    assert target.display_title == "Code of Capital"


@pytest.mark.asyncio
async def test_resolve_read_list_title(test_store):
    await test_store.add_to_read_list(PHONE, 3)
    target = await resolve_whisper_target(
        test_store,
        PHONE,
        "whisper Dune to a friend",
    )
    assert target is not None
    assert target.source == "read_list"
    assert target.display_title == "Dune"
    assert target.book_id == 3


@pytest.mark.asyncio
async def test_resolve_last_rec_ordinal(test_store):
    await test_store.log_interaction(
        phone=PHONE,
        user_msg="recommend",
        intent="rec",
        bot_msg="recs",
        book_ids_recommended=[3, 4, 2],
    )
    target = await resolve_whisper_target(
        test_store,
        PHONE,
        "whisper second to a friend",
    )
    assert target is not None
    assert target.source == "last_rec"
    assert target.display_title == "The Hitchhiker's Guide to the Galaxy"
    assert target.book_id == 4


@pytest.mark.asyncio
async def test_resolve_explicit_title_without_list_membership(test_store):
    target = await resolve_whisper_target(
        test_store,
        PHONE,
        "whisper Code of Capital by Katharina Pistor to a friend",
    )
    assert target is not None
    assert target.custom_title == "Code of Capital"
    assert target.custom_author == "Katharina Pistor"
    assert target.source == "catalog"
    assert target.book_id is None


@pytest.mark.asyncio
async def test_resolve_vague_whisper_returns_none(test_store):
    target = await resolve_whisper_target(
        test_store,
        PHONE,
        "whisper a book to a friend",
    )
    assert target is None


@pytest.mark.asyncio
async def test_resolve_obscure_title_accepts_explicit_name(test_store):
    target = await resolve_whisper_target(
        test_store,
        PHONE,
        "whisper Obscure Unknown Title to a friend",
    )
    assert target is not None
    assert target.custom_title == "Obscure Unknown Title"


@pytest.mark.asyncio
async def test_intake_routes_whisper_request(test_store):
    await test_store.add_custom_want(PHONE, "Code of Capital")
    state = await intake_node(
        {
            "phone": PHONE,
            "user_msg": "whisper Code of Capital to a friend",
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["whisper"]
    assert state["intent"] == "whisper"


@pytest.mark.asyncio
async def test_intake_routes_pending_whisper_note(test_store):
    from app.pending_whisper import set_pending_whisper

    await set_pending_whisper(
        test_store,
        PHONE,
        {
            "book_id": None,
            "custom_title": "Code of Capital",
            "custom_author": None,
            "source": "want_list",
            "display_title": "Code of Capital",
            "display_author": None,
        },
    )
    state = await intake_node(
        {
            "phone": PHONE,
            "user_msg": "the legal framing blew my mind",
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["whisper"]
    assert state["entities"]["whisper_note"] == "the legal framing blew my mind"


@pytest.mark.asyncio
async def test_whisper_two_turn_flow_want_list(test_store):
    await test_store.add_custom_want(PHONE, "Code of Capital", "Katharina Pistor")

    reply1, _ = await run_action_plan(
        {
            "phone": PHONE,
            "user_msg": "whisper Code of Capital to a friend",
            "action_plan": ["whisper"],
            "entities": {},
            "read_list": [],
        },
        test_store,
    )
    assert "Code of Capital" in reply1
    assert "What would you like to tell them" in reply1
    pending = await get_pending_whisper(test_store, PHONE)
    assert pending is not None
    assert pending["display_title"] == "Code of Capital"

    reply2, _ = await run_action_plan(
        {
            "phone": PHONE,
            "user_msg": "the legal framing blew my mind",
            "action_plan": ["whisper"],
            "entities": {"whisper_note": "the legal framing blew my mind"},
            "read_list": [],
        },
        test_store,
    )
    assert "**Whisper saved**" in reply2
    assert await get_pending_whisper(test_store, PHONE) is None

    async with test_store.connection() as conn:
        cur = await conn.execute(
            "SELECT whisper_token, custom_title, source, sender_note FROM book_whispers WHERE sender_user_id = ?",
            (PHONE,),
        )
        row = await cur.fetchone()
    assert row is not None
    assert row["custom_title"] == "Code of Capital"
    assert row["source"] == "want_list"
    assert row["sender_note"] == "the legal framing blew my mind"
    loaded = await get_book_whisper_by_token(test_store, row["whisper_token"])
    assert loaded is not None


@pytest.mark.asyncio
async def test_whisper_two_turn_flow_read_list(test_store):
    await test_store.add_to_read_list(PHONE, 3)

    await run_action_plan(
        {
            "phone": PHONE,
            "user_msg": "whisper Dune to a friend",
            "action_plan": ["whisper"],
            "entities": {},
            "read_list": [],
        },
        test_store,
    )
    reply, _ = await run_action_plan(
        {
            "phone": PHONE,
            "user_msg": "the desert politics are unforgettable",
            "action_plan": ["whisper"],
            "entities": {"whisper_note": "the desert politics are unforgettable"},
            "read_list": [],
        },
        test_store,
    )
    assert "Dune" in reply

    async with test_store.connection() as conn:
        cur = await conn.execute(
            "SELECT book_id, source FROM book_whispers WHERE sender_user_id = ?",
            (PHONE,),
        )
        row = await cur.fetchone()
    assert row["book_id"] == 3
    assert row["source"] == "read_list"


@pytest.mark.asyncio
async def test_whisper_two_turn_flow_last_rec_ordinal(test_store):
    await test_store.log_interaction(
        phone=PHONE,
        user_msg="recommend",
        intent="rec",
        bot_msg="recs",
        book_ids_recommended=[3, 4, 2],
    )

    await run_action_plan(
        {
            "phone": PHONE,
            "user_msg": "whisper second to a friend",
            "action_plan": ["whisper"],
            "entities": {},
            "read_list": [],
        },
        test_store,
    )
    pending = await get_pending_whisper(test_store, PHONE)
    assert pending["book_id"] == 4

    reply, _ = await run_action_plan(
        {
            "phone": PHONE,
            "user_msg": "absurdist space comedy at its best",
            "action_plan": ["whisper"],
            "entities": {"whisper_note": "absurdist space comedy at its best"},
            "read_list": [],
        },
        test_store,
    )
    assert "Hitchhiker" in reply or "**Whisper saved**" in reply


@pytest.mark.asyncio
async def test_whisper_rejects_short_note_keeps_pending(test_store):
    await test_store.add_custom_want(PHONE, "Code of Capital")

    await run_action_plan(
        {
            "phone": PHONE,
            "user_msg": "whisper Code of Capital to a friend",
            "action_plan": ["whisper"],
            "entities": {},
            "read_list": [],
        },
        test_store,
    )

    reply, _ = await run_action_plan(
        {
            "phone": PHONE,
            "user_msg": "too short",
            "action_plan": ["whisper"],
            "entities": {"whisper_note": "too short"},
            "read_list": [],
        },
        test_store,
    )
    assert "at least a few words" in reply.lower()
    assert await get_pending_whisper(test_store, PHONE) is not None


@pytest.mark.asyncio
async def test_whisper_unresolved_title_friendly_error(test_store):
    reply, _ = await run_action_plan(
        {
            "phone": PHONE,
            "user_msg": "whisper this to a friend",
            "action_plan": ["whisper"],
            "entities": {},
            "read_list": [],
        },
        test_store,
    )
    assert "couldn't tell" in reply.lower()
    assert await get_pending_whisper(test_store, PHONE) is None


@pytest.mark.asyncio
async def test_whisper_friend_typo_routes_and_completes(test_store):
    """freiend typo must still enter whisper + pending_whisper, not discuss/add_want."""
    from app.find_book_context import record_backlog_recommendation_session
    from app.nodes.intake import intake_node

    picks = [
        {"key": "custom:0", "title": "The Remains of the Day", "author": "Ishiguro"},
        {"key": "custom:1", "title": "Anna Karenina", "author": "Tolstoy"},
    ]
    await record_backlog_recommendation_session(test_store, PHONE, picks)
    await test_store.add_custom_want(PHONE, "The Remains of the Day", "Ishiguro")

    state = await intake_node(
        {
            "phone": PHONE,
            "user_msg": "whisper first to a freiend",
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["whisper"]

    reply1, _ = await run_action_plan(
        {**state, "read_list": []},
        test_store,
    )
    assert "Remains of the Day" in reply1
    assert await get_pending_whisper(test_store, PHONE) is not None

    note_state = await intake_node(
        {
            "phone": PHONE,
            "user_msg": "we should read this together!",
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert note_state["action_plan"] == ["whisper"]
    assert note_state["entities"]["whisper_note"] == "we should read this together!"

    reply2, _ = await run_action_plan(
        {**note_state, "read_list": []},
        test_store,
    )
    assert "**Whisper saved**" in reply2
    assert "already on your want list" not in reply2.lower()


@pytest.mark.asyncio
async def test_pending_whisper_rejects_rec_query(test_store):
    from app.pending_whisper import resolve_pending_whisper_note, set_pending_whisper

    await set_pending_whisper(
        test_store,
        PHONE,
        {
            "book_id": None,
            "custom_title": "Energy and Civilization",
            "custom_author": None,
            "source": "read_list",
            "display_title": "Energy and Civilization",
            "display_author": None,
        },
    )
    pending = await get_pending_whisper(test_store, PHONE)
    assert resolve_pending_whisper_note("what should be my next read?", pending) is None


@pytest.mark.asyncio
async def test_whisper_this_after_discuss_ordinal(test_store):
    from app.find_book_context import (
        get_last_recommendation_books,
        load_find_book_session,
        record_backlog_recommendation_session,
        record_discuss_focus,
    )
    from app.nodes.intake import intake_node

    picks = [
        {"key": "custom:0", "title": "The Remains of the Day", "author": "Ishiguro"},
        {"key": "custom:1", "title": "Anna Karenina", "author": "Tolstoy"},
        {"key": "custom:2", "title": "The Master and Margarita", "author": "Bulgakov"},
    ]
    await record_backlog_recommendation_session(test_store, PHONE, picks)
    books = await get_last_recommendation_books(test_store, PHONE)
    await record_discuss_focus(test_store, PHONE, [books[2]], "tell me more about #3")
    session = await load_find_book_session(test_store, PHONE)
    assert "Master and Margarita" in (session.get("focus_title") or "")

    state = await intake_node(
        {
            "phone": PHONE,
            "user_msg": "whisper this to a friend",
            "conversation_context": "",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["whisper"]
    reply, _ = await run_action_plan({**state, "read_list": []}, test_store)
    assert "Master and Margarita" in reply


@pytest.mark.asyncio
async def test_whisper_number_12_from_read_list_context(test_store):
    from app.list_display import list_page_profile_update

    titles = [
        "Dune",
        "Foundation",
        "Neuromancer",
        "Snow Crash",
        "Hyperion",
        "Ender's Game",
        "The Left Hand of Darkness",
        "Ringworld",
        "Childhood's End",
        "The Dispossessed",
        "Starship Troopers",
        "The Forever War",
    ]
    for title in titles:
        await test_store.add_custom_read(PHONE, title, "Author A")

    await test_store.update_profile(PHONE, list_page_profile_update("read", 1))

    target = await resolve_whisper_target(
        test_store,
        PHONE,
        "whisper number 12 to friend",
    )
    assert target is not None
    rows = await test_store.get_read_list(PHONE)
    assert target.display_title == rows[11]["title"]
    assert target.source == "read_list"
    assert target.display_title.lower() != "number 12"


def test_parse_whisper_ordinal_accepts_list_page_ordinals():
    assert parse_whisper_ordinal("number 12") == 12
    assert parse_whisper_ordinal("12") == 12


@pytest.mark.asyncio
async def test_whisper_number_ordinal_not_literal_title(test_store):
    """Out-of-range ordinals must not become a custom title like 'number 12'."""
    target = await resolve_whisper_target(
        test_store,
        PHONE,
        "whisper number 12 to friend",
    )
    assert target is None


@pytest.mark.asyncio
async def test_pending_whisper_accepts_note_with_recommend_word(test_store):
    from app.nodes.intake import intake_node
    from app.pending_whisper import set_pending_whisper

    await set_pending_whisper(
        test_store,
        PHONE,
        {
            "book_id": None,
            "custom_title": "The Lean Startup",
            "custom_author": "Eric Ries",
            "source": "read_list",
            "display_title": "The Lean Startup",
            "display_author": "Eric Ries",
        },
    )
    state = await intake_node(
        {
            "phone": PHONE,
            "user_msg": "Great for founders — I highly recommend it for early stage teams",
            "conversation_context": "recent discuss about startups",
            "parse_fail": False,
            "book_ids_recommended": [],
        }
    )
    assert state["action_plan"] == ["whisper"]
    assert "highly recommend" in state["entities"]["whisper_note"]


def test_whisper_note_saved_reply_includes_book_author_and_choose_friend():
    from app.whisper_share import whisper_note_saved_reply

    reply = whisper_note_saved_reply(
        display_title="Dune",
        display_author="Frank Herbert",
        note="The spice must flow everywhere in this epic",
        telegram=True,
    )
    assert "**Whisper saved**" in reply
    assert "*Dune* by *Frank Herbert*" in reply
    assert "The spice must flow" in reply
    assert "**Choose friend**" in reply


def test_whisper_note_saved_reply_truncates_long_notes():
    from app.whisper_share import whisper_note_saved_reply

    long_note = " ".join(["word"] * 40)
    reply = whisper_note_saved_reply(
        display_title="Hyperion",
        note=long_note,
        telegram=True,
    )
    assert reply.count("word") == 28
    assert "…" in reply


def test_whisper_sender_confirmation_copy_3c():
    from app.whisper_share import (
        whisper_cold_handoff_reply,
        whisper_sender_cold_dm_confirmation,
        whisper_sender_cold_share_confirmation,
        whisper_sender_warm_confirmation,
    )

    warm = whisper_sender_warm_confirmation(
        friend_label="Simon",
        title="Brave New World",
        author="Aldous Huxley",
    )
    assert "*Simon*" in warm
    assert "*Brave New World*" in warm
    assert "TomeWhisperer chat" in warm

    cold_dm = whisper_sender_cold_dm_confirmation(
        friend_label="Fabio",
        title="Art of War",
    )
    assert "*Fabio*" in cold_dm
    assert "**Send to Fabio**" in cold_dm
    assert "*Art of War*" in cold_dm

    from app.whisper_share import whisper_cold_dm_button_text

    assert whisper_cold_dm_button_text("Fabio") == "DM Fabio"

    cold_share = whisper_sender_cold_share_confirmation(
        friend_label="Sam",
        title="Project Hail Mary",
        author="Andy Weir",
    )
    assert "**Share whisper**" in cold_share
    assert "*Project Hail Mary* by *Andy Weir*" in cold_share

    handoff = whisper_cold_handoff_reply(friend_label="Fabio")
    assert "*Fabio*" in handoff
    assert "tap below" in handoff.lower()

