#!/usr/bin/env python3
"""Verify Suite 1 routing: discuss focus, pronoun find_book, pick questions."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from app.discuss_utils import looks_like_discuss_content, should_route_to_discuss
from app.find_book_context import (
    load_find_book_session,
    parse_discuss_pick_ordinal,
    record_discuss_focus,
    record_recommendation_session,
)
from app.find_book_utils import looks_like_find_book_request, resolve_find_book_target
from app.nodes.intake import intake_node
from app.state import AgentState

CTX = """Recent conversation (oldest first):
User: Recommend something vibe-wise like my reads
Bot: 1. The burning page 2. Stories 3. The Book Eaters

Last recommendations (user may say 'add first', 'the second one', or ask about these):
1. id=14483: The burning page
2. id=16679: Stories
3. id=13153: The Book Eaters"""


class FakeStore:
    def __init__(self) -> None:
        self._profile_json: dict = {}
        self._last_recs = [14483, 16679, 13153]
        self._books = {
            14483: {"id": 14483, "title": "The burning page", "author": "Genevieve Cogman"},
            16679: {"id": 16679, "title": "Stories", "author": "Various Authors"},
            13153: {"id": 13153, "title": "The Book Eaters", "author": "Sunyi Dean"},
        }

    async def get_or_create_user(self, phone: str):
        return {"profile_json": dict(self._profile_json)}

    async def update_profile(self, phone: str, profile: dict):
        self._profile_json = dict(profile)

    async def get_last_recommendations(self, phone: str):
        return list(self._last_recs)

    async def get_book_by_id(self, book_id: int):
        return dict(self._books.get(int(book_id)) or {}) or None

    async def get_books_by_ids(self, ids):
        return [dict(self._books[i]) for i in ids if i in self._books]

    async def get_read_list(self, phone: str):
        return []

    async def get_want_list_ids(self, phone: str):
        return []

    async def search_books_by_title_author(self, *args, **kwargs):
        return []


async def _assert_intake(store: FakeStore, msg: str, expected: str) -> None:
    state: AgentState = {
        "phone": "+suite1",
        "user_msg": msg,
        "conversation_context": CTX,
        "parse_fail": False,
        "book_ids_recommended": [],
        "node_timings": {},
    }
    import app.nodes.intake as intake_mod

    intake_mod.store = store
    out = await intake_node(state)
    plan = out.get("action_plan") or []
    assert plan == [expected], f"{msg!r} → {plan}, expected [{expected}]"


async def main() -> None:
    store = FakeStore()
    phone = "+suite1"
    books = await store.get_books_by_ids(store._last_recs)
    await record_recommendation_session(store, phone, store._last_recs)

    await record_discuss_focus(store, phone, books, "tell me more about pick #1 — what kind of book is it?")
    await record_discuss_focus(store, phone, books, "What about pick #2 makes you think I'll like it?")
    session = await load_find_book_session(store, phone)
    assert session["focus_book_id"] == 16679, session

    target = await resolve_find_book_target(store, phone, "Where can I find it?")
    assert target and target.title == "Stories", target

    assert looks_like_find_book_request("Where can I find it?")
    assert not looks_like_find_book_request("Would the second pick work as an audiobook?")
    assert looks_like_discuss_content("Would the second pick work as an audiobook?")
    assert parse_discuss_pick_ordinal("tell me more about book 3") == 3
    assert await should_route_to_discuss(store, phone, "tell me more about book 3", CTX)

    await _assert_intake(store, "Where can I find it?", "find_book")
    await _assert_intake(store, "Would the second pick work as an audiobook?", "discuss")
    await _assert_intake(store, "tell me more about book 3", "discuss")

    print("Suite 1 routing checks passed.")


if __name__ == "__main__":
    asyncio.run(main())
