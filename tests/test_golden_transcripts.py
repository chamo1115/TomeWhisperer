"""
Golden routing cases from real beta conversations.
Tests heuristics only (no Ollama) — fast regression guard for intake routing.
"""

from __future__ import annotations

import pytest

from app.actions import infer_actions_from_message
from app.discuss_utils import looks_like_discuss_followup
from app.intent_utils import looks_like_new_rec_request
from app.taste import wants_rec_from_reading_history

CTX_REC = """Recent conversation:
User: recommend from my reads
Bot: 1. *Homo Deus* ...

Last recommendations:
1. id=10: Homo Deus
2. id=11: The Hunting Apes
"""


@pytest.mark.parametrize(
    "msg,expected_actions,expect_discuss",
    [
        ("Use my list of read books to recommend new ones.", ["recommend"], False),
        ("I finished The Martian, loved it", ["log_read"], False),
        ("List my read books", ["list"], False),
        ("add first", ["add_want"], False),
        ("Can you recommend something like Dune?", ["recommend"], False),
        (
            "The second one. How many pages does it have?",
            ["discuss"],
            True,
        ),
        (
            "Does this book dive into philosophy or just retell the stories?",
            ["discuss"],
            True,
        ),
        (
            "Are there any books that talk about how energy sources shaped human evolution?",
            ["recommend"],
            False,
        ),
        ("help", ["help"], False),
    ],
)
def test_golden_routing(msg, expected_actions, expect_discuss):
    actions = infer_actions_from_message(msg, {}, conversation_context=CTX_REC)
    assert actions == expected_actions
    assert looks_like_discuss_followup(msg, CTX_REC) is expect_discuss


def test_golden_read_history_rec():
    msg = "Use my list of read books to recommend new ones."
    assert wants_rec_from_reading_history(msg)
    assert looks_like_new_rec_request(msg)
