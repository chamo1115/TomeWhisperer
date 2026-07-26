"""Keyword fallbacks when the intent LLM misclassifies or fails to parse."""

from __future__ import annotations

from app.list_utils import looks_like_list_request, resolve_list_target
from app.read_log import _message_mentions_finished_book

REC_PHRASES = (
    "recommend me",
    "recommend a",
    "recommend something",
    "recommend similar",
    "can you recommend",
    "could you recommend",
    "please recommend",
    "suggest",
    "suggestion",
    "what should i read",
    "what can i read",
    "what to read",
    "find me a book",
    "find me something",
    "best options",
    "good options",
    "similar to",
    "similar book",
    "something like",
    "recommend a similar",
    "recommend similar",
    "based on my taste",
    "based on my previous",
    "based on what i",
    "next book",
    "next best read",
    "next best book",
    "my next best",
    "give me my next",
    "pick for me",
    "help me choose",
    "recommendation list",
    "update the recommendation",
    "update my recommendation",
    "based on this mood",
    "based on my mood",
    "are there any books",
    "any books that",
    "any books about",
    "books that talk",
    "books about",
)

ADD_WANT_PHRASES = (
    "add first",
    "add second",
    "add third",
    "add to want",
    "add to my want",
    "add to wants",
    "save to want",
    "save the first",
    "save to my want",
)

DISCUSS_PHRASES = (
    "why did you",
    "why do you",
    "why would you",
    "why did you recommend",
    "why that one",
    "why this one",
    "tell me more about",
    "tell me about",
    "tell me more",
    "compare ",
    "what did you think",
    "does this book",
    "does that book",
    "does it dive",
    "does it just",
    "is this book",
    "still applicable",
    "still apply",
    "go deeper",
    "dive into",
    "philosophical aspect",
)


def looks_like_new_rec_request(user_msg: str) -> bool:
    """User wants fresh picks — not Q&A about the last recommendation."""
    from app.discuss_utils import refers_to_prior_recommendation
    from app.memory_retrieve import looks_like_backlog_rec_request, looks_like_vague_rec_request
    from app.taste import _looks_like_list_display, wants_rec_from_reading_history

    from app.discuss_utils import looks_like_alternate_rec_request, looks_like_refined_rec_request

    from app.memory_retrieve import looks_like_memory_discuss_query

    if _looks_like_list_display(user_msg.lower().strip()):
        return False

    if looks_like_memory_discuss_query(user_msg):
        return False

    from app.memory_retrieve import (
        looks_like_compare_backlog_query,
        looks_like_friend_rec_query,
        looks_like_reading_profile_query,
    )

    # "Which books did Elena recommend?" must list friend whispers — not TBR rec.
    if looks_like_friend_rec_query(user_msg):
        return False
    if looks_like_compare_backlog_query(user_msg):
        return False
    if looks_like_reading_profile_query(user_msg):
        return False

    from app.discuss_utils import looks_like_saved_book_discuss_query

    if looks_like_saved_book_discuss_query(user_msg):
        return False

    if (
        wants_rec_from_reading_history(user_msg)
        or looks_like_alternate_rec_request(user_msg)
        or looks_like_refined_rec_request(user_msg)
        or looks_like_backlog_rec_request(user_msg)
        or looks_like_vague_rec_request(user_msg)
    ):
        return True

    msg = user_msg.lower()
    import re

    if re.search(r"\b(update|refresh|redo|revise)\b.{0,50}\b(recommendation|picks|list)\b", msg):
        return True
    if re.search(r"\brecommendation list\b", msg) and re.search(
        r"\b(update|refresh|based on)\b", msg
    ):
        return True
    if re.search(r"\bbased on (?:this|my) mood\b", msg) and "recommend" in msg:
        return True

    if refers_to_prior_recommendation(user_msg):
        return False
    if "this recommendation" in msg or "your recommendation" in msg or "that recommendation" in msg:
        return False
    if msg.strip().startswith(("is this ", "is that ", "does this ", "does that ", "will this ")):
        return False
    if re.search(r"\brecommend\b", msg):
        return True
    return any(p in msg for p in REC_PHRASES)


def looks_like_rec_request(user_msg: str) -> bool:
    return looks_like_new_rec_request(user_msg)


def looks_like_add_read_request(user_msg: str) -> bool:
    """Explicit add-to-read-list phrasing (not 'I finished X' or ordinals)."""
    import re

    msg = user_msg.lower().strip()
    if re.search(
        r"\badd\s+(?:the\s+)?(?:first|second|third|fourth|\d+(?:st|nd|rd|th)?)\b", msg
    ):
        return False
    if re.search(r"\b(?:add|save|put|log)\b", msg) and re.search(
        r"\b(?:read\s+list|my\s+read|finished\s+list|books?\s+i'?ve?\s+read)\b", msg
    ):
        if not re.search(r"\bwant\b", msg):
            return True
    if re.search(r"\b(?:add|save|log)\b.+\bto\s+(?:my\s+)?(?:read(?:\s+list)?|finished)\b", msg):
        return True
    return False


def looks_like_add_want_request(user_msg: str) -> bool:
    import re

    from app.memory_retrieve import looks_like_memory_discuss_query

    if looks_like_memory_discuss_query(user_msg):
        return False

    msg = user_msg.lower().strip()
    if any(p in msg for p in ADD_WANT_PHRASES):
        return True
    if re.search(r"\b(add|save)\b", msg) and re.search(
        r"\b(want|wants|to-read|to read|saved|tbr|wishlist)\b", msg
    ):
        return True
    if re.search(r"\b(?:add|save|put)\b", msg) and re.search(
        r"\b(?:want\s+list|want\s+to\s+read|to[\s-]?read\s+list|tbr|wishlist)\b", msg
    ):
        return True
    if re.search(r"\b(?:add|save)\s+(?:the\s+book\s+)?", msg):
        return True
    if re.search(r"\badd\b.+\bto\s+(?:my\s+)?(?:want|wants)\b", msg):
        return True
    return False


def looks_like_discuss_request(user_msg: str) -> bool:
    msg = user_msg.lower()
    return any(p in msg for p in DISCUSS_PHRASES)


def apply_keyword_intent(user_msg: str, intent: str, entities: dict) -> tuple[str, dict, bool]:
    """
    Override weak LLM intent labels using explicit phrases.
    Returns (intent, entities, parse_fail_cleared).
    """
    entities = dict(entities or {})

    if looks_like_list_request(user_msg):
        if entities.get("list_target") not in ("read", "want", "both"):
            entities["list_target"] = resolve_list_target(user_msg, entities)
        return "list", entities, True

    if looks_like_add_want_request(user_msg):
        return "add_want", entities, True

    if looks_like_discuss_request(user_msg):
        return "discuss", entities, True

    # Rec beats add_read when user finished a book AND asks for picks in one message
    if looks_like_rec_request(user_msg):
        return "rec", entities, True

    if _message_mentions_finished_book(user_msg):
        return "add_read", entities, True

    if user_msg.lower().strip() in {"help", "?"}:
        return "help", entities, True

    return intent, entities, False
