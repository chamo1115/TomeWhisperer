"""Strip Memory-template headers from conversational discuss replies."""

from __future__ import annotations

import re


def strip_memory_template_headers(
    reply: str,
    *,
    discuss_intent: str,
    discuss_submode: str | None = None,
) -> str:
    """Remove **Synthesis** / **About** blocks when the turn is pick Q&A, not Memory."""
    if discuss_intent == "memory_query":
        return (reply or "").strip()
    text = (reply or "").strip()
    if not text:
        return text
    if discuss_intent not in ("last_rec", "justify_prior", "compare_backlog"):
        return text
    # Drop leading Memory-style section header + optional blank line.
    text = re.sub(r"^\s*\*\*Synthesis\*\*\s*\n?", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^\s*\*\*About this book\*\*\s*\n?", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^\s*\*\*About\*\*\s*\n?", "", text, flags=re.IGNORECASE)
    # If the model appended a raw-memory footer, strip from that header onward.
    text = re.sub(
        r"\n\s*\*\*Memory \(raw\)\*\*[\s\S]*$",
        "",
        text,
        flags=re.IGNORECASE,
    )
    return text.strip()
