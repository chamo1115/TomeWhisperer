"""Agent reply markup: Choose friend replaces jobs bar; Open card stays follow-up."""

from __future__ import annotations

from app.moment_nav import main_jobs_keyboard
from app.telegram_handlers import _agent_reply_markups
from app.telegram_keyboards import whisper_choose_friend_keyboard


def test_choose_friend_replaces_jobs_bar():
    primary, follow = _agent_reply_markups(whisper_choose_friend_keyboard())
    assert primary["keyboard"][0][0]["text"] == "Choose friend"
    assert follow is None


def test_open_card_keeps_jobs_then_inline():
    inline = {"inline_keyboard": [[{"text": "Open card", "callback_data": "bc:open:i1"}]]}
    primary, follow = _agent_reply_markups(inline)
    assert primary == main_jobs_keyboard()
    assert follow == inline


def test_plain_reply_uses_jobs_bar():
    primary, follow = _agent_reply_markups(None)
    assert primary == main_jobs_keyboard()
    assert follow is None
