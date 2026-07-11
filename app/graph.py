"""LangGraph agent graph definition."""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Awaitable, Callable
from typing import Literal

from langgraph.graph import END, StateGraph

from app.nodes.intake import intake_node
from app.nodes.recommend import recommend_node
from app.nodes.retrieve import retrieve_node
from app.nodes.update import update_node
from app.state import AgentState
from app.streaming import NullReplyStream, ReplyStream

NodeFn = Callable[[AgentState], Awaitable[AgentState]]


def timed_node(name: str, fn: NodeFn) -> NodeFn:
    """Wrap a graph node to record wall-clock ms in state.node_timings."""

    async def wrapper(state: AgentState) -> AgentState:
        start = time.perf_counter()
        result = await fn(state)
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        timings = dict(state.get("node_timings") or {})
        timings.update(result.get("node_timings") or {})
        timings[name] = elapsed_ms
        return {**result, "node_timings": timings}

    return wrapper


def route_after_intake(state: AgentState) -> Literal["retrieve", "recommend", "update"]:
    if state.get("bot_reply"):
        return "update"
    if "recommend" in state.get("action_plan", []):
        if state.get("recommend_mode") == "backlog":
            return "recommend"
        return "retrieve"
    return "update"


def build_graph():
    graph = StateGraph(AgentState)

    graph.add_node("intake", timed_node("intake", intake_node))
    graph.add_node("retrieve", timed_node("retrieve", retrieve_node))
    graph.add_node("recommend", timed_node("recommend", recommend_node))
    graph.add_node("update", timed_node("update", update_node))

    graph.set_entry_point("intake")
    graph.add_conditional_edges(
        "intake",
        route_after_intake,
        {"retrieve": "retrieve", "recommend": "recommend", "update": "update"},
    )
    graph.add_edge("retrieve", "recommend")
    graph.add_edge("recommend", "update")
    graph.add_edge("update", END)

    return graph.compile()


def format_timings(timings: dict[str, int]) -> str:
    order = ("context", "intake", "retrieve", "recommend", "update", "graph_total", "total")
    parts: list[str] = []
    for key in order:
        if key in timings:
            parts.append(f"{key}={timings[key]}ms")
    for key, ms in timings.items():
        if key not in order:
            parts.append(f"{key}={ms}ms")
    return " ".join(parts)


_last_reply_parse_mode: str | None = None
_last_reply_markup: dict[str, Any] | None = None


def get_last_reply_parse_mode() -> str | None:
    return _last_reply_parse_mode


def get_last_reply_markup() -> dict[str, Any] | None:
    return _last_reply_markup


async def run_agent(
    phone: str,
    user_msg: str,
    stream: ReplyStream | None = None,
) -> str:
    from app.context import build_conversation_context
    from app.observability import detect_feedback, feedback_acknowledgment
    from app.onboarding import normalize_telegram_start
    from app.store import Store

    db = Store()
    await db.init_schema()
    sink = stream if stream is not None else NullReplyStream()
    global _last_reply_parse_mode, _last_reply_markup
    _last_reply_parse_mode = None
    _last_reply_markup = None
    total_start = time.perf_counter()

    user_msg = normalize_telegram_start(user_msg.strip())
    feedback_label = detect_feedback(user_msg)
    if feedback_label:
        flagged_id = await db.flag_last_interaction_feedback(phone, feedback_label)
        ack = feedback_acknowledgment(feedback_label)
        if flagged_id is None:
            ack = (
                "I don't have a previous message to flag yet — "
                "chat with me first, then say *wrong* if something misses the mark."
            )
        latency_ms = int((time.perf_counter() - total_start) * 1000)
        await db.log_interaction(
            phone=phone,
            user_msg=user_msg.strip(),
            intent="feedback",
            bot_msg=ack,
            latency_ms=latency_ms,
            action_plan=["feedback"],
            entities={"feedback_on_id": flagged_id, "feedback_label": feedback_label},
            user_feedback=feedback_label,
        )
        return ack

    ctx_start = time.perf_counter()
    if sink.enabled:
        sink.status("Loading conversation history…")
    conversation_context = await build_conversation_context(db, phone)
    context_ms = int((time.perf_counter() - ctx_start) * 1000)

    graph_start = time.perf_counter()
    graph = build_graph()
    result = await graph.ainvoke(
        {
            "phone": phone,
            "user_msg": user_msg.strip(),
            "conversation_context": conversation_context,
            "parse_fail": False,
            "book_ids_recommended": [],
            "node_timings": {"context": context_ms},
            "stream": sink,
        }
    )
    graph_ms = int((time.perf_counter() - graph_start) * 1000)
    latency_ms = int((time.perf_counter() - total_start) * 1000)

    node_timings = dict(result.get("node_timings") or {})
    node_timings["graph_total"] = graph_ms
    node_timings["total"] = latency_ms

    bot_reply = result.get("bot_reply", "Something went wrong. Try again?")
    _last_reply_parse_mode = result.get("reply_parse_mode")
    _last_reply_markup = result.get("reply_markup")

    if sink.enabled and sink.reply_started and sink.full_reply:
        bot_reply = sink.full_reply

    await db.log_interaction(
        phone=phone,
        user_msg=user_msg.strip(),
        intent=result.get("intent", "help"),
        bot_msg=bot_reply,
        book_ids_recommended=result.get("book_ids_recommended", []),
        latency_ms=latency_ms,
        parse_fail=result.get("parse_fail", False),
        node_timings_ms=node_timings,
        action_plan=result.get("action_plan", []),
        entities=result.get("entities", {}),
        weak_match=bool(result.get("weak_match")),
        discuss_guard_triggered=bool(result.get("discuss_guard_triggered")),
    )

    if os.getenv("LOG_LATENCY", "").lower() in ("1", "true", "yes"):
        print(f"[latency] {format_timings(node_timings)}", file=sys.stderr)

    return bot_reply
