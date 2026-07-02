"""M1.68 Phase 7 — chat log_read read_note capture."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.graph import run_agent
from app.llm import PlanOut
from app.read_log import extract_read_note_from_message, resolve_log_read_metadata

pytestmark = pytest.mark.usefixtures("bind_stores")

PHONE = "+15559999300"


@pytest.mark.parametrize(
    "msg,title,expected",
    [
        (
            "I loved Project Hail Mary because the humor",
            "Project Hail Mary",
            "the humor",
        ),
        (
            "I loved The Martian for its scientific accuracy",
            "The Martian",
            "scientific accuracy",
        ),
        (
            "I finished Dune — great worldbuilding",
            "Dune",
            "great worldbuilding",
        ),
        (
            "DNF'd The Martian, too slow for me",
            "The Martian",
            "too slow for me",
        ),
        (
            "I finished The Martian, loved it",
            "The Martian",
            None,
        ),
        ("I finished Dune", "Dune", None),
        (
            "I finished Dune. What should I read next?",
            "Dune",
            None,
        ),
        (
            "I finished The Martian, recommend similar sci-fi",
            "The Martian",
            None,
        ),
    ],
)
def test_extract_read_note_from_message(msg, title, expected):
    assert extract_read_note_from_message(msg, title=title) == expected


def test_resolve_log_read_metadata_sentiment_and_note():
    rating, note = resolve_log_read_metadata(
        "I finished The Martian, loved it",
        {"title": "The Martian", "sentiment": "loved"},
        title="The Martian",
    )
    assert rating == 5
    assert note is None


def test_resolve_log_read_metadata_rating_from_note_text():
    rating, note = resolve_log_read_metadata(
        "DNF'd The Martian, too slow",
        {"title": "The Martian"},
        title="The Martian",
    )
    assert note == "too slow"
    assert rating == 2


@pytest.mark.parametrize(
    "msg,expected",
    [
        ("I loved Project Hail Mary because the humor", "Project Hail Mary"),
        ("Loved Dune", "Dune"),
        ("I finished The Martian, I loved it", "The Martian"),
        ("I finished the Martian, loved it", "The Martian"),
        ("DNF'd The Martian, too slow", "The Martian"),
        ("dnf The last book in the universe was too boring", "The last book in the universe"),
        (
            "I did not finish The last book in the universe because it dragged",
            "The last book in the universe",
        ),
    ],
)
def test_infer_finished_title_loved_and_dnf(msg, expected):
    from app.read_log import infer_finished_title

    assert infer_finished_title(msg).lower() == expected.lower()


def test_martian_loved_it_not_multi_book():
    from app.multi_book_log import extract_book_titles_from_message, looks_like_multi_book_log

    msg = "I finished the Martian, I loved it"
    titles = extract_book_titles_from_message(msg)
    assert len(titles) == 1
    assert "martian" in titles[0].lower()
    assert not looks_like_multi_book_log(msg, {})


@pytest.mark.asyncio
async def test_martian_loved_it_single_log_and_one_event(test_store):
    """Comma sentiment must not create a phantom second book or event."""
    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        mock_plan.return_value = (
            PlanOut(
                actions=["log_read"],
                entities={
                    "title": "I finished the Martian, I loved it",
                    "multiple_books": True,
                    "book_titles": ["The Martian", "I loved it"],
                },
            ),
            False,
        )
        reply = await run_agent(
            "+15559999313",
            "I finished the Martian, I loved it",
        )

    assert "All 2 books" not in reply
    reads = await test_store.get_read_list("+15559999313")
    titles = [r["title"] for r in reads]
    assert "I loved it" not in titles
    assert any("martian" in t.lower() for t in titles)
    assert any(r.get("rating") == 5 for r in reads)
    events = await test_store.get_reading_events("+15559999313")
    assert len(events) == 1
    assert events[0]["event_type"] == "finished"
    assert "martian" in (events[0].get("custom_title") or "").lower()


@pytest.mark.asyncio
async def test_dnf_martian_comma_note_not_paste_split(test_store):
    """Comma after DNF title is a note, not a second book."""
    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        mock_plan.return_value = (PlanOut(actions=["import_reads"], entities={}), False)
        reply = await run_agent(
            "+15559999312",
            "I did not finish The Martian, too slow for me",
        )

    assert "Too Slow For Me" not in reply
    assert "Martian" in reply
    reads = await test_store.get_read_list("+15559999312")
    assert len(reads) == 1
    assert reads[0]["title"] == "The Martian"
    assert reads[0]["read_note"] == "too slow for me"
    assert reads[0]["rating"] == 2


def test_looks_like_paste_import_rejects_dnf_chat_log():
    from app.paste_import import looks_like_paste_import
    from app.read_log import infer_finished_title, looks_like_chat_single_log_read

    msg = "I did not finish The Martian, too slow for me"
    assert looks_like_chat_single_log_read(msg)
    assert infer_finished_title(msg) == "The Martian"
    assert not looks_like_paste_import(msg)


def test_apply_chat_log_read_routing_overrides_wrong_recommend():
    from app.read_log import apply_chat_log_read_routing

    msg = "I loved Project Hail Mary because the humor"
    plan, entities, applied = apply_chat_log_read_routing(
        msg,
        ["recommend"],
        {"title": msg, "rec_query": msg},
    )
    assert applied is True
    assert plan == ["log_read"]
    assert entities["title"] == "Project Hail Mary"
    assert entities["finished_book"]["title"] == "Project Hail Mary"
    assert entities["sentiment"] == "loved"


def test_finished_book_entities_rejects_planner_whole_message():
    from app.action_runner import _finished_book_entities

    msg = "dnf The last book in the universe was too boring"
    entities = _finished_book_entities(
        {
            "title": msg,
            "finished_book": {"title": msg, "author": None},
        },
        msg,
    )
    assert entities["title"] == "The last book in the universe"


@pytest.mark.asyncio
async def test_log_read_because_clause_planner_misroute(test_store):
    """Planner returning recommend must not block loved+because log_read."""
    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        mock_plan.return_value = (
            PlanOut(
                actions=["recommend"],
                entities={"title": "I loved Project Hail Mary because the humor"},
            ),
            False,
        )
        reply = await run_agent(
            "+15559999310",
            "I loved Project Hail Mary because the humor",
        )

    assert "Project Hail Mary" in reply
    reads = await test_store.get_read_list("+15559999310")
    assert len(reads) == 1
    assert reads[0]["title"] == "Project Hail Mary"
    assert reads[0]["read_note"] == "the humor"
    assert reads[0]["rating"] == 5


@pytest.mark.asyncio
async def test_log_read_plain_finish_no_note(test_store):
    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        mock_plan.return_value = (
            PlanOut(actions=["log_read"], entities={"title": "Dune", "author": "Frank Herbert"}),
            False,
        )
        reply = await run_agent(PHONE, "I finished Dune")

    assert "Dune" in reply
    reads = await test_store.get_read_list(PHONE)
    assert len(reads) == 1
    assert reads[0]["read_note"] is None
    assert reads[0]["rating"] is None


@pytest.mark.asyncio
async def test_log_read_em_dash_catalog_book(test_store):
    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        mock_plan.return_value = (
            PlanOut(actions=["log_read"], entities={"title": "Dune", "author": "Frank Herbert"}),
            False,
        )
        await run_agent(PHONE, "I finished Dune — incredible worldbuilding")

    reads = await test_store.get_read_list(PHONE)
    assert len(reads) == 1
    assert reads[0]["title"] == "Dune"
    assert reads[0]["read_note"] == "incredible worldbuilding"
    assert reads[0]["rating"] == 5


@pytest.mark.asyncio
async def test_log_read_em_dash_note_custom_book(test_store):
    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        mock_plan.return_value = (
            PlanOut(actions=["log_read"], entities={"title": "Obscure Indie Novel"}),
            False,
        )
        reply = await run_agent(
            PHONE,
            "I finished Obscure Indie Novel — unforgettable ending",
        )

    assert "Obscure Indie Novel" in reply
    reads = await test_store.get_read_list(PHONE)
    assert len(reads) == 1
    assert reads[0]["read_note"] == "unforgettable ending"


@pytest.mark.asyncio
async def test_log_read_comma_sentiment_persisted(test_store):
    with patch("app.nodes.intake.plan_turn", new_callable=AsyncMock) as mock_plan:
        mock_plan.return_value = (
            PlanOut(
                actions=["log_read"],
                entities={
                    "title": "The Martian",
                    "author": "Andy Weir",
                    "sentiment": "loved",
                },
            ),
            False,
        )
        await run_agent(PHONE, "I finished The Martian, loved it")

    reads = await test_store.get_read_list(PHONE)
    assert reads[0]["read_note"] is None
    assert reads[0]["rating"] == 5
