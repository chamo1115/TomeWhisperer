#!/usr/bin/env python3
"""
Streamlit beta dashboard — reads interaction logs from SQLite.

Run: streamlit run scripts/dashboard.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.store import Store

st.set_page_config(page_title="TomeWhisperer Beta", layout="wide")
st.title("TomeWhisperer — Beta dashboard")


@st.cache_resource
def get_store() -> Store:
    return Store()


def _run(coro):
    import asyncio

    return asyncio.run(coro)


store = get_store()
_run(store.init_schema())
metrics = _run(store.get_interaction_metrics())
total = int(metrics.get("total") or 0)

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Total turns", total)
c2.metric("Parse fail %", f"{(metrics.get('parse_fail_rate') or 0) * 100:.1f}")
c3.metric("Avg latency (ms)", int(metrics.get("avg_latency_ms") or 0))
c4.metric("P95 latency (ms)", int(metrics.get("p95_latency_ms") or 0))
c5.metric("User flags", int(metrics.get("feedback_count") or 0))
c6.metric("Weak matches", int(metrics.get("weak_match_count") or 0))

st.caption(f"Discuss guard triggered: {int(metrics.get('discuss_guard_count') or 0)} times")

col_a, col_b = st.columns(2)
with col_a:
    st.subheader("By intent")
    st.bar_chart(metrics.get("by_intent") or {})
with col_b:
    st.subheader("Top action plans")
    plan_counts = metrics.get("by_action_plan") or {}
    st.dataframe(
        [{"action_plan": k, "count": v} for k, v in plan_counts.items()],
        use_container_width=True,
        hide_index=True,
    )

st.divider()
st.subheader("Recent conversations")

phone_filter = st.text_input("Filter by phone (optional)", "")
feedback_only = st.checkbox("Flagged by user only", value=False)
limit = st.slider("Rows", 10, 100, 30)

rows = _run(
    store.list_interactions(
        limit=limit,
        phone=phone_filter.strip() or None,
        feedback_only=feedback_only,
    )
)

for row in rows:
    fb = f" 🚩 {row['user_feedback']}" if row.get("user_feedback") else ""
    tags = []
    if row.get("parse_fail"):
        tags.append("parse_fail")
    if row.get("weak_match"):
        tags.append("weak_match")
    if row.get("discuss_guard_triggered"):
        tags.append("discuss_guard")
    tag_s = f" `{'` `'.join(tags)}`" if tags else ""

    with st.expander(
        f"#{row['id']} {row['user_phone']} — {row['intent']}{fb} ({row.get('latency_ms')} ms)",
        expanded=False,
    ):
        st.markdown(f"**Action plan:** `{row.get('action_plan')}`{tag_s}")
        entities = row.get("entities") or {}
        if entities.get("rec_want"):
            st.markdown(f"**rec_want:** {entities['rec_want']}")
        if entities.get("rec_avoid"):
            st.markdown(f"**rec_avoid:** {entities['rec_avoid']}")
        st.markdown("**User**")
        st.write(row["user_msg"])
        st.markdown("**Bot**")
        st.write(row["bot_msg"])
        if row.get("book_ids_recommended"):
            st.markdown(f"**book_ids:** `{row['book_ids_recommended']}`")
        timings = row.get("node_timings_ms") or {}
        if timings:
            st.markdown(f"**Timings:** `{json.dumps(timings)}`")

st.divider()
st.caption(
    "Data source: SQLite `interactions` table. "
    "Friends can reply *wrong* or *bad rec* to flag the previous turn."
)
