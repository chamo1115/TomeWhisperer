"""Telegram reply / inline keyboard builders (M1.696 Phase 3a)."""

from __future__ import annotations

from typing import Any

# request_id for KeyboardButtonRequestUsers — must match users_shared handler.
WHISPER_CHOOSE_FRIEND_REQUEST_ID = 696_001


def inline_keyboard(rows: list[list[dict[str, Any]]]) -> dict[str, Any]:
    return {"inline_keyboard": rows}


def inline_button(text: str, *, callback_data: str) -> dict[str, str]:
    return {"text": text, "callback_data": callback_data}


def whisper_choose_friend_keyboard() -> dict[str, Any]:
    """One-tap contact picker — recipient chosen at send time, not typed."""
    return {
        "keyboard": [
            [
                {
                    "text": "Choose friend",
                    "request_users": {
                        "request_id": WHISPER_CHOOSE_FRIEND_REQUEST_ID,
                        "user_is_bot": False,
                        "max_quantity": 1,
                        "request_name": True,
                        "request_username": True,
                    },
                }
            ]
        ],
        "resize_keyboard": True,
        "one_time_keyboard": True,
    }


def remove_keyboard() -> dict[str, Any]:
    return {"remove_keyboard": True}
