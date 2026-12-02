"""Batch remove and duplicate list behavior."""

import pytest

from app.actions import infer_actions_from_message
from app.discuss_utils import looks_like_discuss_followup
from app.list_remove_utils import extract_remove_titles
from app.multi_book_log import looks_like_multi_book_log
from app.observability import assess_weak_match, is_generic_taste_rec_want

CTX_WITH_RECS = """Recent conversation (oldest first):
User: recommend something
Bot: 1. *Sapiens* by Yuval Noah Harari

Last recommendations (user may say 'add first', 'the second one', or ask about these):
1. id=1: Sapiens by Yuval Noah Harari"""


def test_extract_batch_remove_titles():
    msg = "Delete Dune, God Emperor of Dune, and The Martian from my read list"
    titles = extract_remove_titles(msg)
    assert len(titles) == 3
    assert "Dune" in titles[0] or titles[0] == "Dune"
    assert "God Emperor" in titles[1]
    assert "Martian" in titles[2]


def test_batch_delete_not_multi_book_log():
    msg = "Delete Dune, God Emperor of Dune, and The Martian from my read list"
    assert not looks_like_multi_book_log(msg, {})
    actions = infer_actions_from_message(msg, {})
    assert actions == ["remove_read"]
    assert "log_read" not in actions


def test_why_routes_to_discuss():
    msg = "Why did you recommend the first one?"
    assert looks_like_discuss_followup(msg, CTX_WITH_RECS)
    actions = infer_actions_from_message(msg, {}, conversation_context=CTX_WITH_RECS)
    assert actions == ["discuss"]


def test_can_you_also_add_batch_want_not_read_log():
    from app.intent_utils import looks_like_add_want_request
    from app.multi_book_log import looks_like_multi_book_log
    from app.title_list_parse import parse_title_list_from_add_message

    msg = "can you also add The Martian and Harry Potter #1 to my wants list?"
    assert looks_like_add_want_request(msg)
    assert not looks_like_multi_book_log(msg, {})
    titles = parse_title_list_from_add_message(msg)
    assert titles == ["The Martian", "Harry Potter #1"]
    actions = infer_actions_from_message(msg, {})
    assert "log_read" not in actions
    assert actions == ["add_want"]


def test_add_martian_to_wants_list_not_list():
    msg = "add The Martian to my wants list"
    from app.list_utils import looks_like_list_request

    assert not looks_like_list_request(msg)
    actions = infer_actions_from_message(msg, {})
    assert actions == ["add_want"]


def test_case_insensitive_delete_match():
    from app.list_match_utils import title_matches_query

    assert title_matches_query("call me ishmal", "Call Me Ishmael")
    assert title_matches_query("Call me Ishmael", "Call Me Ishmael")
    assert title_matches_query("CALL ME ISHMAEL", "Call Me Ishmael")
    assert title_matches_query("Angels and Demons", "Angels & Demons")


def test_title_match_rejects_distinct_subtitle_books():
    from app.list_match_utils import title_matches_query

    assert not title_matches_query("Deep Learning", "Understanding Deep Learning")
    assert not title_matches_query("Understanding Deep Learning", "Deep Learning")
    assert not title_matches_query("Dune", "Dune Messiah")
    assert not title_matches_query(
        "My Local Zine Title Two", "My Local Zine Title"
    )
    assert not title_matches_query(
        "My Local Zine Title", "My Local Zine Title Two"
    )
    assert title_matches_query("Foundation", "Foundation by Unknown")


def test_generic_rec_want_not_weak_match():
    rec_want = "New book recommendations informed by the user's read history and taste"
    assert is_generic_taste_rec_want(rec_want)
    weak, reason = assess_weak_match(
        rec_want,
        [{"title": "Sapiens", "author": "Harari", "genres": "history", "description": "human history"}],
    )
    assert not weak
    assert reason in ("generic_rec_want", "taste_or_refinement")


def test_extract_remove_custom_want_title():
    from app.want_list_utils import infer_remove_want_entities

    entities = infer_remove_want_entities(
        "Please remove Code of Capital from my wants list",
        {},
    )
    assert entities.get("title") == "Code of Capital"


@pytest.mark.asyncio
async def test_remove_custom_want_by_title(test_store):
    from app.action_runner import run_action_plan

    phone = "+15559999500"
    await test_store.add_custom_want(phone, "Code of Capital", "Katharina Pistor")

    reply, _ = await run_action_plan(
        {
            "phone": phone,
            "user_msg": "Please remove Code of Capital from my wants list",
            "action_plan": ["remove_want"],
            "entities": {},
            "read_list": [],
        },
        test_store,
    )
    assert "Removed" in reply
    assert "Code of Capital" in reply
    want = await test_store.get_want_list(phone)
    assert not want
