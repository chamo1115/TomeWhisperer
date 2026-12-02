"""Purchase / find_book link feature flags and legacy helpers."""

from __future__ import annotations

import os
from typing import Any

from app.acquisition_links import (
    BookAcquisitionTarget,
    format_find_book_reply,
    target_from_book_dict,
)
from app.utils import amazon_link

FIND_BOOK_FOOTER_HINT = (
    "Say help me find [title] anytime for Libby, Kindle, and audiobook links "
    "(or where can I get #1 after a recommendation)."
)


async def recommendation_footer_lines_for_user(
    store: Any,
    phone: str,
    *,
    pick_count: int = 0,
    from_want_list: bool = False,
) -> list[str]:
    from app.find_book_context import recommendation_find_book_footer_extras

    extras = await recommendation_find_book_footer_extras(
        store, phone, pick_count=pick_count
    )
    return recommendation_footer_lines(
        extras=extras or None,
        from_want_list=from_want_list,
        pick_count=pick_count,
    )


def find_book_enabled() -> bool:
    """On by default for prototype; set ENABLE_FIND_BOOK=0 to disable."""
    raw = os.getenv("ENABLE_FIND_BOOK")
    if raw is not None:
        return raw.strip().lower() not in ("0", "false", "no")
    legacy = os.getenv("ENABLE_PURCHASE_LINKS")
    if legacy is not None:
        return legacy.strip().lower() in ("1", "true", "yes")
    return True


def purchase_links_enabled() -> bool:
    """Alias for find_book — acquisition is on-demand via find_book only."""
    return find_book_enabled()


def recommendation_footer_lines(
    *,
    extras: list[str] | None = None,
    from_want_list: bool = False,
    pick_count: int = 0,
) -> list[str]:
    if from_want_list:
        if pick_count <= 1:
            discuss = "say which pick you'd like to discuss."
        elif pick_count == 2:
            discuss = (
                "say which number you'd like to discuss, or ask me to compare the two picks."
            )
        else:
            discuss = (
                "say which number you'd like to discuss, or ask me to compare two picks."
            )
        lines = [
            f"These are already on your want list — {discuss}",
        ]
    else:
        lines = [
            "Say add first (or second/third) if you'd like me to save one to your want list.",
        ]
    if find_book_enabled():
        lines.append(FIND_BOOK_FOOTER_HINT)
    if extras:
        lines.extend(extras)
    return lines


def links_unavailable_reply() -> str:
    return (
        "Finding books isn't available right now — set ENABLE_FIND_BOOK=1 to turn it on. "
        "Say *add first* if you'd like me to save a pick to your want list."
    )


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
    "help me find",
    "help finding",
    "on libby",
    "on kindle",
    "on audible",
)


def user_requested_purchase_links(user_msg: str) -> bool:
    """Legacy name — true when user wants find_book."""
    if not find_book_enabled():
        return False
    from app.find_book_utils import looks_like_find_book_request

    return looks_like_find_book_request(user_msg)


def user_asked_for_purchase_links(user_msg: str) -> bool:
    from app.find_book_utils import looks_like_find_book_request

    return looks_like_find_book_request(user_msg)


def is_purchase_link_primary_request(user_msg: str) -> bool:
    """User turn is mainly asking where to get a book, not a new recommendation."""
    from app.find_book_utils import looks_like_find_book_request
    from app.intent_utils import looks_like_new_rec_request

    if not looks_like_find_book_request(user_msg):
        return False
    if looks_like_new_rec_request(user_msg):
        return False
    return True


async def resolve_purchase_links(books: list[dict[str, Any]]) -> dict[int, str]:
    """Legacy Amazon-only map — prefer format_find_book_reply for find_book route."""
    return {
        book["id"]: amazon_link(book.get("isbn13"), book.get("title"))
        for book in books
    }


def append_purchase_links_block(books: list[dict[str, Any]], link_by_id: dict[int, str]) -> str:
    """Legacy block formatter — not used on recommend path."""
    lines = ["", "*Where to find them*"]
    for book in books:
        url = link_by_id.get(book["id"], "")
        if url:
            lines.append(f"• *{book['title']}*: {url}")
    return "\n".join(lines)


def format_find_book_for_book(book: dict[str, Any], *, in_catalog: bool = True) -> str:
    target = target_from_book_dict(book, in_catalog=in_catalog)
    return format_find_book_reply(target)


def format_find_book_for_target(target: BookAcquisitionTarget) -> str:
    return format_find_book_reply(target)
