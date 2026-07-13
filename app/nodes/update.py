"""Update node: execute action plan and format reply."""

from __future__ import annotations

from app.action_runner import run_action_plan
from app.state import AgentState
from app.store import Store

store = Store()


async def update_node(state: AgentState) -> AgentState:
    if state.get("bot_reply"):
        return state

    bot_reply, observability = await run_action_plan(state, store)
    out: AgentState = {**state, "bot_reply": bot_reply, **observability}
    if state.get("reply_parse_mode"):
        out["reply_parse_mode"] = state["reply_parse_mode"]
    if state.get("reply_markup"):
        out["reply_markup"] = state["reply_markup"]
    return out
