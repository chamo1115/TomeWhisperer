"""Purchase links — off by default; Tavily hook for accurate URLs later."""

from __future__ import annotations

import os
from typing import Any

from app.utils import amazon_link


def purchase_links_enabled() -> bool:
    """True only when we intentionally expose buy-link flows (Tavily or vetted URLs)."""
    return os.getenv("ENABLE_PURCHASE_LINKS", "").lower() in ("1", "true", "yes")


def recommendation_footer_lines() -> list[str]:
    """Hard-coded CTAs appended after recommendations — only supported actions."""
    lines = [
        "Say *add first* (or second/third) if you'd like me to save one to your want list.",
    ]
    if purchase_links_enabled():
        lines.append("Ask me for links if you want somewhere to buy them.")
    return lines


def links_unavailable_reply() -> str:
    return (
        "I can't look up reliable buy links yet — that's still on the roadmap. "
        "Say *add first* (or second/third) if you'd like me to save a pick to your want list."
    )

# Phrases that mean the reader explicitly wants buy / Amazon links
LINK_REQUEST_PHRASES = (
    "link",
    "links",
    "amazon",
    "buy",
    "purchase",
    "where can i get",
    "where to buy",
    "where do i get",
    "order",
    "get a copy",
    "shopping",
    "affiliate",
)


def user_requested_purchase_links(user_msg: str) -> bool:
    if not purchase_links_enabled():
        return False
    lower = user_msg.lower()
    return any(phrase in lower for phrase in LINK_REQUEST_PHRASES)


def user_asked_for_purchase_links(user_msg: str) -> bool:
    """Detect link/buy intent regardless of whether the feature is enabled."""
    lower = user_msg.lower()
    return any(phrase in lower for phrase in LINK_REQUEST_PHRASES)


def is_purchase_link_primary_request(user_msg: str) -> bool:
    """User turn is mainly asking for buy links, not a new recommendation."""
    if not user_asked_for_purchase_links(user_msg):
        return False
    lower = user_msg.lower()
    if any(
        s in lower
        for s in (
            "recommend",
            "suggest",
            "more options",
            "similar to",
            "what should i read",
            "what book should i read",
        )
    ):
        return False
    return True


async def resolve_purchase_links(books: list[dict[str, Any]]) -> dict[int, str]:
    """
    Map book id -> purchase URL.

    TODO (Tavily): Replace placeholder URLs with a Tavily web search per book, e.g.
      query = f"{title} {author} amazon"
      Use top result URL instead of isbn13/template links below.
    Set ENABLE_TAVILY_PURCHASE_LINKS=1 when implemented.
    """
    if os.getenv("ENABLE_TAVILY_PURCHASE_LINKS", "").lower() in ("1", "true", "yes"):
        # Future: from app.integrations.tavily import fetch_amazon_url
        # return await fetch_amazon_urls_for_books(books)
        pass

    return {
        book["id"]: amazon_link(book.get("isbn13"), book.get("title"))
        for book in books
    }


def append_purchase_links_block(books: list[dict[str, Any]], link_by_id: dict[int, str]) -> str:
    lines = ["", "*Where to find them*"]
    for book in books:
        url = link_by_id.get(book["id"], "")
        if url:
            lines.append(f"• *{book['title']}*: {url}")
    return "\n".join(lines)
