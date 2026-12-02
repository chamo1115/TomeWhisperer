"""Pinned Telegram routes — explicit product actions without planner routing.

| Source | Entry | Execution |
|--------|-------|-----------|
| Jobs bar **What next?** | ``run_what_next_turn`` | ``recommend`` (backlog); intake pin; no discuss |
| Card **Memory** | ``telegram_card_adapter`` | discuss, memory / why_saved |
| Card **Will I like** / **What I thought** | ``telegram_card_adapter`` | justify_prior / memory_query |
| Card **Who recommended** | ``telegram_card_adapter`` | memory_query / who_recommended |
| Card **Discuss** | ``start_card_discuss_thread`` | session focus only; chat follow-up uses discuss heuristics |
| Card **Find** | ``find_reply_for_row`` | deterministic |
| Card **Whisper** | ``set_pending_whisper`` | state machine |
| Free-text chat | ``run_agent`` | heuristics + ``plan_turn`` |

Chrome / CLI keep ``run_agent`` for NL; Telegram buttons should prefer rows above.
"""

from __future__ import annotations

from typing import Any, Literal

from app.moment_nav import what_next_agent_message
from app.streaming import ReplyStream

PinnedJobsRoute = Literal["what_next"]
PinnedCardDiscuss = Literal["memory", "will_like", "what_i_thought", "who_recommended"]


def is_what_next_pinned_message(user_msg: str) -> bool:
    """Jobs bar /whatnext sends this exact decide utterance (not free-form chat)."""
    canonical = what_next_agent_message().strip().casefold()
    return (user_msg or "").strip().casefold() == canonical


async def prepare_what_next_pinned(store: Any, phone: str) -> None:
    """Clear discuss-thread hijack before a backlog recommend turn."""
    from app.find_book_context import pause_discuss_thread
    from app.reader_state import get_reader_state

    await pause_discuss_thread(store, phone)
    await get_reader_state(store, phone)


async def run_what_next_turn(
    phone: str,
    stream: ReplyStream | None = None,
) -> str:
    """Pinned Job 2 — backlog recommend without planner mis-route."""
    from app.graph import run_agent
    from app.store import Store

    store = Store()
    await store.init_schema()
    await prepare_what_next_pinned(store, phone)
    return await run_agent(phone, what_next_agent_message(), stream=stream)


def pinned_card_discuss_actions() -> frozenset[str]:
    return frozenset({"memory", "will_like", "what_i_thought", "who_recommended"})
