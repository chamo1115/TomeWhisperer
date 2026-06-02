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
    return {**state, "bot_reply": bot_reply, **observability}
