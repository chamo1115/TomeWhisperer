"""Build conversation context for multi-turn LLM calls."""

from __future__ import annotations

from app.store import Store


async def build_conversation_context(store: Store, phone: str, *, limit: int = 6) -> str:
    """Format recent turns + last recommendations for intent/rec/discuss prompts."""
    from app.pending import get_pending_log_read

    interactions = await store.get_recent_interactions(phone, limit=limit)
    last_rec_ids = await store.get_last_recommendations(phone)
    last_rec_books = await store.get_books_by_ids(last_rec_ids) if last_rec_ids else []
    pending = await get_pending_log_read(store, phone)

    parts: list[str] = []

    if pending:
        title = pending.get("title", "")
        authors = ", ".join(
            c.get("author", "") for c in (pending.get("candidates") or [])[:5] if c.get("author")
        )
        parts.append(
            f"PENDING log_read: Waiting for the user to confirm which edition of *{title}* "
            f"they read. Likely authors in catalog: {authors or 'unknown'}. "
            "If the user's message is an author name (or picks one), use action log_read with "
            f"title={title!r} and that author — NOT help."
        )
        parts.append("")

    if interactions:
        parts.append("Recent conversation (oldest first):")
        for turn in interactions:
            parts.append(f"User: {turn['user_msg']}")
            bot_preview = (turn["bot_msg"] or "").strip()
            if len(bot_preview) > 600:
                bot_preview = bot_preview[:600] + "…"
            parts.append(f"Bot: {bot_preview}")

    if last_rec_books:
        parts.append("")
        parts.append("Last recommendations (user may say 'add first', 'the second one', or ask about these):")
        for i, book in enumerate(last_rec_books, 1):
            desc = (book.get("description") or "")[:120]
            parts.append(
                f"{i}. id={book['id']}: {book['title']} by {book['author']}"
                + (f" — {desc}" if desc else "")
            )

    return "\n".join(parts) if parts else "(no prior conversation)"


async def build_recommend_context(store: Store, phone: str, *, limit: int = 4) -> str:
    """Short recent turns for the recommend LLM — no id= blocks the model tends to echo."""
    interactions = await store.get_recent_interactions(phone, limit=limit)
    if not interactions:
        return ""
    parts = ["Recent conversation (oldest first):"]
    for turn in interactions:
        parts.append(f"User: {turn['user_msg']}")
        bot_preview = (turn["bot_msg"] or "").strip()
        if len(bot_preview) > 400:
            bot_preview = bot_preview[:400] + "…"
        parts.append(f"Bot: {bot_preview}")
    return "\n".join(parts)
