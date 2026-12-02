"""M1.7a Phase 1 — backlog-first recommend routing and memory retrieve."""

from __future__ import annotations

from dataclasses import asdict
from unittest.mock import AsyncMock, patch

import pytest

pytestmark = pytest.mark.usefixtures("bind_stores")

from app.actions import infer_actions_from_message
from app.graph import route_after_intake
from app.llm import BacklogPickNote, BacklogRecommendOut, build_backlog_fallback_out
from app.memory_retrieve import (
    BacklogCandidate,
    build_evidence_bundle,
    fetch_backlog_candidates,
    infer_recommend_mode,
    looks_like_backlog_rec_request,
    looks_like_memory_discuss_query,
)
from app.nodes.intake import intake_node
from app.nodes.recommend import recommend_node
from app.store import Store


# --- Routing heuristics (E1 gold scenarios) ---


def test_r001_what_should_i_read_next_is_recommend_only():
    actions = infer_actions_from_message("What should I read next?", {})
    assert actions == ["recommend"]


def test_r002_unread_list_backlog_is_recommend_not_list():
    msg = "I'm exhausted — something light from my unread list"
    assert looks_like_backlog_rec_request(msg)
    assert infer_actions_from_message(msg, {}) == ["recommend"]


def test_r006_compare_want_list_is_discuss_not_list():
    msg = "Compare the two books on my want list about Russia"
    assert looks_like_memory_discuss_query(msg)
    assert infer_actions_from_message(msg, {}) == ["discuss"]


def test_r003_explicit_discovery_routes_catalog():
    ctx = "Want list >= 5."
    mode = infer_recommend_mode(
        "Recommend something new in sci-fi I haven't heard of",
        ctx,
        ["recommend"],
        want_count=5,
    )
    assert mode == "catalog"


def test_r004_read_history_routes_read_history():
    mode = infer_recommend_mode(
        "Use my list of read books to recommend new ones.",
        "",
        ["recommend"],
        want_count=10,
    )
    assert mode == "read_history"


def test_r001_backlog_mode_with_want_count():
    ctx = "User has 12 want-list titles with notes."
    mode = infer_recommend_mode(
        "What should I read next?",
        ctx,
        ["recommend"],
        want_count=12,
    )
    assert mode == "backlog"


def test_small_tbr_vague_rec_uses_backlog():
    mode = infer_recommend_mode(
        "What should I read next?",
        "",
        ["recommend"],
        want_count=2,
    )
    assert mode == "backlog"


def test_empty_tbr_vague_rec_stays_catalog():
    mode = infer_recommend_mode(
        "What should I read next?",
        "",
        ["recommend"],
        want_count=0,
    )
    assert mode == "catalog"


def test_discuss_mode_for_memory_query():
    mode = infer_recommend_mode(
        "Why did I save East of Eden?",
        "",
        ["discuss"],
    )
    assert mode == "discuss"


def test_compound_log_and_mood_rec_update():
    from app.compound_actions import looks_like_compound_log_and_recommend

    msg = (
        "I just finished reading brothers karamazov. It's very lengthy and deep "
        "so I want a short read that helps me learn a skill. "
        "Can you update the recommendation list based on this mood?"
    )
    assert looks_like_compound_log_and_recommend(msg)


def test_compound_karamazov_wanted_something_shorter():
    from app.compound_actions import (
        extract_log_titles_for_compound,
        looks_like_compound_log_and_recommend,
        split_log_clause,
    )

    msg = "I finished brothers karamazov and wanted something shorter"
    assert looks_like_compound_log_and_recommend(msg)
    assert split_log_clause(msg) == "I finished brothers karamazov"
    assert extract_log_titles_for_compound(msg) == ["brothers karamazov"]


# --- Evidence bundle ---


def test_build_evidence_bundle_uses_want_note():
    candidate = BacklogCandidate(
        key="book:1",
        book_id=1,
        title="Dune",
        author="Frank Herbert",
        want_note="Epic politics — save for vacation",
    )
    lines = build_evidence_bundle(candidate)
    assert any("Epic politics" in line for line in lines)


# --- Graph routing ---


def test_route_after_intake_backlog_skips_retrieve():
    state = {"action_plan": ["recommend"], "recommend_mode": "backlog"}
    assert route_after_intake(state) == "recommend"


def test_route_after_intake_catalog_goes_retrieve():
    state = {"action_plan": ["recommend"], "recommend_mode": "catalog"}
    assert route_after_intake(state) == "retrieve"


# --- Integration: backlog path skips catalog retrieve ---


async def _seed_want_list(store: Store, phone: str, book_ids: list[int], notes: dict[int, str] | None = None):
    notes = notes or {}
    for book_id in book_ids:
        await store.add_to_want_list(phone, book_id, want_note=notes.get(book_id))


@pytest.mark.asyncio
async def test_intake_sets_backlog_mode(test_store):
    phone = "+15559999107"
    await test_store.get_or_create_user(phone)
    await _seed_want_list(
        test_store,
        phone,
        [1, 2, 3, 4],
        notes={1: "Light read for tired nights"},
    )

    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        from app.llm import PlanOut

        mock_plan.return_value = (
            PlanOut(actions=["recommend"], entities={}),
            False,
        )
        state = await intake_node(
            {
                "phone": phone,
                "user_msg": "What should I read next?",
                "conversation_context": "",
                "parse_fail": False,
                "book_ids_recommended": [],
            }
        )

    assert state["action_plan"] == ["recommend"]
    assert state["recommend_mode"] == "backlog"


@pytest.mark.asyncio
async def test_backlog_recommend_skips_retrieve_node(test_store):
    phone = "+15559999108"
    await test_store.get_or_create_user(phone)
    await _seed_want_list(test_store, phone, [1, 2, 3])

    intake_state = {
        "phone": phone,
        "user_msg": "What should I read next?",
        "action_plan": ["recommend"],
        "recommend_mode": "backlog",
        "entities": {},
        "read_list": [],
        "want_list": [1, 2, 3],
        "parse_fail": False,
        "book_ids_recommended": [],
    }

    assert route_after_intake(intake_state) == "recommend"

    fallback = build_backlog_fallback_out(
        [asdict(c) for c in await fetch_backlog_candidates(test_store, phone)],
        pick_max=2,
    )
    with patch(
        "app.nodes.recommend.recommend_backlog_books",
        new_callable=AsyncMock,
        return_value=(fallback, False),
    ):
        rec_state = await recommend_node(intake_state)

    assert rec_state["recommend_mode"] == "backlog"
    assert len(rec_state["backlog_candidates"]) == 3
    assert rec_state["backlog_llm_out"] is not None
    assert len(rec_state["book_ids_recommended"]) == 2
    assert set(rec_state["book_ids_recommended"]).issubset({1, 2, 3})


@pytest.mark.asyncio
async def test_explicit_new_book_stays_catalog(test_store):
    phone = "+15559999109"
    await test_store.get_or_create_user(phone)
    await _seed_want_list(test_store, phone, [1, 2, 3, 4, 5])

    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        from app.llm import PlanOut

        mock_plan.return_value = (
            PlanOut(actions=["recommend"], entities={}),
            False,
        )
        state = await intake_node(
            {
                "phone": phone,
                "user_msg": "Recommend something new in sci-fi I haven't heard of",
                "conversation_context": "",
                "parse_fail": False,
                "book_ids_recommended": [],
            }
        )

    assert state["recommend_mode"] == "catalog"
    assert route_after_intake(state) == "retrieve"


@pytest.mark.asyncio
async def test_backlog_fallback_cites_evidence_or_missing_note(test_store):
    phone = "+15559999110"
    await test_store.get_or_create_user(phone)
    await _seed_want_list(
        test_store,
        phone,
        [1, 2],
        notes={1: "Beach read — funny not grim"},
    )
    candidates = [asdict(c) for c in await fetch_backlog_candidates(test_store, phone)]
    out = build_backlog_fallback_out(candidates, pick_max=2)
    assert isinstance(out, BacklogRecommendOut)
    notes_text = " ".join(n.blurb for n in out.pick_notes)
    assert "Beach read" in notes_text or "note on this one yet" in notes_text


def test_backlog_pick_note_model():
    note = BacklogPickNote(
        candidate_key="book:3",
        blurb="Cozy short read you saved for a light night.",
    )
    assert note.candidate_key == "book:3"


@pytest.mark.parametrize(
    "msg",
    [
        "recommend my next book",
        "can you recommend from my want list?",
        "pick something from my TBR",
        "help me choose my next read",
    ],
)
def test_cli_phrases_default_to_backlog_with_populated_tbr(msg: str):
    assert infer_recommend_mode(msg, "", ["recommend"], want_count=13) == "backlog"


def test_next_read_backlog_with_single_tbr_item():
    assert (
        infer_recommend_mode("please recommend my next read", "", ["recommend"], want_count=1)
        == "backlog"
    )


def test_want_list_phrase_not_read_history():
    from app.taste import wants_rec_from_reading_history

    msg = "can you recommend from my want list?"
    assert not wants_rec_from_reading_history(msg)
    assert infer_recommend_mode(msg, "", ["recommend"], want_count=13) == "backlog"


def test_like_dune_stays_catalog_even_with_tbr(msg: str = "Can you recommend something like Dune?"):
    assert infer_recommend_mode(msg, "Cold start, empty want list.", ["recommend"], want_count=0) == "catalog"
    assert infer_recommend_mode(msg, "", ["recommend"], want_count=13) == "catalog"
