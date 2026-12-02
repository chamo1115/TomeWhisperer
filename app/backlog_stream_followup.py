"""Stream closing lines for backlog recommendations."""

from __future__ import annotations

import re

from app.backlog_postprocess import default_backlog_follow_up


def normalize_backlog_stream_follow_up(text: str, *, pick_count: int) -> str:
    """Ensure backlog stream ends with a pick-count-aware question (not add-to-want)."""
    from app.recommend_notes import strip_llm_follow_up

    text = strip_llm_follow_up(text or "")
    follow = default_backlog_follow_up(pick_count)
    if follow.lower() not in (text or "").lower():
        text = text.rstrip() + "\n\n" + follow
    text = re.sub(
        r"(?im)^want me to tell you more about either pick\?\s*$",
        follow,
        text,
    )
    return text
