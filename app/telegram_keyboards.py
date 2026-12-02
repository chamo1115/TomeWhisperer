"""Telegram reply / inline keyboard builders (M1.696 Phase 3a).

Button colors (`style=primary|success|danger`) were added in Bot API 9.4
(2026-02-09). Older Telegram mobile apps silently ignore `style` and show every
inline button the same. Prefer text markers when contrast must work everywhere.

To experiment with colors yourself, change the ``style=`` argument on callers
(e.g. ``app/my_books.py`` → ``_STYLE_CHROME``) or pass ``style=`` here.
"""

from __future__ import annotations

from typing import Any, Literal

# request_id for KeyboardButtonRequestUsers — must match users_shared handler.
WHISPER_CHOOSE_FRIEND_REQUEST_ID = 696_001

ButtonStyle = Literal["primary", "success", "danger"]


def inline_keyboard(rows: list[list[dict[str, Any]]]) -> dict[str, Any]:
    return {"inline_keyboard": rows}


def inline_button(
    text: str,
    *,
    callback_data: str,
    style: ButtonStyle | None = None,
) -> dict[str, Any]:
    """Build an inline button.

    ``style`` (optional): ``\"primary\"`` (blue), ``\"success\"`` (green),
    ``\"danger\"`` (red). Omitted = default/neutral. Only visible on clients
    that support Bot API 9.4+ button colors.
    """
    btn: dict[str, Any] = {"text": text, "callback_data": callback_data}
    if style is not None:
        btn["style"] = style
    return btn


def whisper_choose_friend_keyboard() -> dict[str, Any]:
    """One-tap contact picker — replaces the jobs bar until a friend is picked."""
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
        # Explicitly non-persistent so Telegram clients swap away from the jobs bar.
        "is_persistent": False,
        "one_time_keyboard": True,
    }


def remove_keyboard() -> dict[str, Any]:
    return {"remove_keyboard": True}
