"""Agent state definition for LangGraph."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from app.llm import RecommendOut

Intent = Literal[
    "rec",
    "add_read",
    "add_want",
    "list",
    "help",
    "discuss",
    "find_book",
    "whisper",
    "welcome",
]


class AgentState(TypedDict, total=False):
    phone: str
    user_msg: str
    conversation_context: str
    action_plan: list[str]
    intent: Intent
    entities: dict[str, Any]
    read_list: list[dict[str, Any]]
    want_list: list[int]
    candidate_books: list[dict[str, Any]]
    llm_out: RecommendOut | None
    bot_reply: str
    parse_fail: bool
    latency_ms: int
    book_ids_recommended: list[int]
    node_timings: dict[str, int]
    read_taste_summary: str
    stream: Any  # ReplyStream | None — optional live output sink
    weak_match: bool
    discuss_guard_triggered: bool
    streamed_recommend: bool
    stream_rerendered: bool
    retrieve_query_blob: str
    rec_query_source: str
    query_led: bool
    rerank_locked: bool
    recall_candidates: list[dict[str, Any]]
    reply_parse_mode: str | None
    reply_markup: dict[str, Any] | None
    recommend_mode: str | None
    backlog_candidates: list[dict[str, Any]]
    backlog_llm_out: Any | None
