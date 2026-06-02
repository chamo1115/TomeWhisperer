"""Tests for beta observability helpers."""

from app.observability import (
    apply_discuss_guard,
    assess_weak_match,
    detect_feedback,
    discuss_reply_has_foreign_titles,
)
from app.discuss_utils import looks_like_alternate_rec_request, looks_like_discuss_followup
from app.actions import infer_actions_from_message
from app.intent_utils import looks_like_new_rec_request

CTX = """Recent conversation:
Bot: 1. *The Hunting Apes* by Craig B. Stanford

Last recommendations:
1. id=1: The Hunting Apes by Craig B. Stanford
"""


def test_detect_feedback_wrong():
    assert detect_feedback("wrong") == "wrong"
    assert detect_feedback("bad rec") == "wrong"
    assert detect_feedback("recommend sci-fi") is None


def test_weak_match_energy_topic():
    candidates = [
        {
            "title": "Catching Fire",
            "author": "Wrangham",
            "genres": "science",
            "description": "Cooking and fire in human evolution.",
        },
    ]
    weak, _ = assess_weak_match(
        "Books about how energy sources shaped human evolution",
        candidates,
    )
    assert weak is True


def test_weak_match_strong_hit():
    candidates = [
        {
            "title": "Energy and Civilization",
            "author": "Smil",
            "description": "History of energy sources and human societies.",
            "genres": "history",
        },
    ]
    weak, _ = assess_weak_match("Books about energy sources", candidates)
    assert weak is False


def test_discuss_guard_foreign_titles():
    reply = (
        'Sure! Try **"The Story of the Human Body"** by Lieberman '
        'and **"Catching Fire"** by Wrangham.'
    )
    allowed = [{"title": "The Hunting Apes", "author": "Stanford"}]
    triggered, foreign = discuss_reply_has_foreign_titles(reply, allowed)
    assert triggered is True
    assert foreign


def test_apply_discuss_guard_replaces():
    reply = 'Try **"Catching Fire"** by Wrangham for cooking.'
    allowed = [{"title": "Homo Deus", "author": "Harari"}]
    out, triggered = apply_discuss_guard(reply, allowed)
    assert triggered is True
    assert "catalog" in out.lower()


def test_energy_followup_routes_recommend():
    msg = (
        "hmm not super interesting. Are there any books that talk about "
        "how energy sources shaped human evolution?"
    )
    assert looks_like_alternate_rec_request(msg)
    assert looks_like_new_rec_request(msg)
    assert not looks_like_discuss_followup(msg, CTX)
    assert infer_actions_from_message(msg, {}, conversation_context=CTX) == ["recommend"]
