"""Detect follow-up questions about recent recommendations (discuss, not help/rec)."""

from __future__ import annotations

from typing import Any

# Referring to a pick the bot just made — not asking for a new list.
PRIOR_REC_REFERENCE_PHRASES = (
    "this book",
    "that book",
    "this one",
    "that one",
    "the book you",
    "the one you",
    "this recommendation",
    "that recommendation",
    "your recommendation",
    "the recommendation",
    "this pick",
    "still applicable",
    "still apply",
    "still relevant",
    "you recommended",
    "you suggested",
    "from the list",
    "number 1",
    "number 2",
    "#1",
    "#2",
    "first one",
    "second one",
)

# User wants NEW catalog search on a topic — not Q&A about the last 1–2 picks.
NEW_TOPIC_REC_PHRASES = (
    "are there any books",
    "any books that",
    "any books about",
    "books that talk",
    "books that discuss",
    "books that cover",
    "books that explore",
    "books about how",
    "books about ",
    "books on how",
    "books on ",
    "something about",
    "on the topic",
    "another book",
    "different book",
    "something else",
    "other books",
    "more books",
    "suggest another",
    "recommend something else",
    "another pick",
    "another suggestion",
    "find me books",
    "looking for books",
    "more options",
    "more option",
    "another recommendation",
    "another rec",
    "other options",
    "other option",
    "give me another",
    "one more option",
    "one more pick",
    "different options",
    "something else",
    "any other books",
    "another pick",
    "more picks",
)

DISCUSS_QUESTION_SIGNALS = (
    "does it",
    "does this",
    "is it",
    "is this",
    "will it",
    "would it",
    "can it",
    "tell me more",
    "dive into",
    "go deeper",
    "philosophical",
    "philosophy",
    "just tell",
    "just retell",
    "or does it",
    "what kind of book",
    "how does it",
    "more about",
    "explain",
    "compare",
    "difference between",
    "worth reading",
    "should i read",
    "why did you",
    "why do you",
    "why would you",
    "why this",
    "why that",
    "why these",
    "why those",
    "what tropes",
    "what themes",
    "what qualities",
    "reading profile",
    "align with my",
    "makes you think",
    "think i'll like",
    "think i will like",
    "what about",
)


def looks_like_why_about_recommendations(user_msg: str) -> bool:
    """Follow-up asking for reasoning about picks already made."""
    import re

    lower = user_msg.strip().lower()
    if not lower:
        return False
    if re.match(r"^why\b", lower):
        return True
    return any(
        p in lower
        for p in (
            "why did you recommend",
            "why did you pick",
            "why did you suggest",
            "why did you choose",
            "why recommend",
            "why that one",
            "why this one",
        )
    )


def has_recent_recommendations_in_context(conversation_context: str) -> bool:
    if not conversation_context or conversation_context == "(no prior conversation)":
        return False
    lower = conversation_context.lower()
    return "last recommendations" in lower or "recent conversation" in lower


def refers_to_prior_recommendation(user_msg: str) -> bool:
    lower = user_msg.lower()
    return any(p in lower for p in PRIOR_REC_REFERENCE_PHRASES)


def looks_like_refined_rec_request(user_msg: str) -> bool:
    """
    User wants a fresh catalog search with refined taste — not Q&A about last picks.
    e.g. 'recommend something closer to Siddhartha's narrative approach'
    """
    import re

    lower = user_msg.strip().lower()
    if not re.search(r"\b(recommend(?:ation)?s?|suggest(?:ion)?s?|find me|looking for)\b", lower):
        return False
    if looks_like_why_about_recommendations(user_msg):
        return False
    refine_signals = (
        "closer to",
        "similar to",
        "like the",
        "like my",
        "in the style of",
        "in the vein of",
        "narrative approach",
        "same kind of",
        "something like",
        "more like",
        "same narrative",
        "philosophical depth",
        "philosophical approach",
        "reading experience",
        "same feel",
        "same vibe",
    )
    if any(s in lower for s in refine_signals):
        return True
    if re.search(
        r"\brecommend(?:ation)?\b.{0,120}\b(closer to|similar to|more like|like the|like my|in the style of|in the vein of)\b",
        lower,
    ):
        return True
    return False


def looks_like_rec_refinement_request(user_msg: str) -> bool:
    """
    User tweaks the last rec ask (more/less X) and wants NEW catalog picks — not discuss.
    e.g. 'Can you give me a recommendation that is more psychologically driven?'
    """
    import re

    lower = user_msg.strip().lower()
    if not lower:
        return False
    if looks_like_why_about_recommendations(user_msg):
        return False
    if looks_like_justify_prior_pick(user_msg):
        return False

    wants_new_picks = bool(
        re.search(
            r"\b(recommend(?:ation)?s?|suggest(?:ion)?s?|more options|more picks|more books|give me)\b",
            lower,
        )
    )
    if not wants_new_picks:
        return False

    tweak_markers = (
        "more ",
        "less ",
        "different",
        "another",
        "other options",
        "other books",
        "psychologically",
        "psychological",
        "romance",
        "historical",
        "survival",
        "sci-fi",
        "science fiction",
        "driven",
        "focused",
        "emphasis",
        "instead",
        "rather than",
        "in that vein",
        "same vein",
        "closer to",
        "similar to",
    )
    return any(m in lower for m in tweak_markers)


def extract_refined_rec_want(user_msg: str) -> str | None:
    """Build rec_want from a refined recommendation request."""
    if not looks_like_refined_rec_request(user_msg):
        return None
    text = user_msg.strip()
    if len(text) > 400:
        text = text[:400].rsplit(" ", 1)[0]
    return text


_JUSTIFY_PRIOR_SIGNALS = (
    "make a case",
    "make the case",
    "convince me",
    "why will i like",
    "why i will like",
    "why would i like",
    "explain why",
    "explain to me why",
    "sell me on",
    "persuade me",
)

_READ_HISTORY_FOR_JUSTIFY = (
    "read before",
    "read list",
    "i've read",
    "i have read",
    "my reading",
    "books i've read",
    "books i have read",
    "books that i've read",
    "books that i have read",
    "use the books",
    "using my",
    "from my reads",
    "what i've read",
    "what i have read",
)


def looks_like_justify_prior_pick(user_msg: str, conversation_context: str = "") -> bool:
    """
    User wants a persuasive case for an already-recommended pick using read history —
    not a fresh catalog search.
    """
    if looks_like_alternate_rec_request(user_msg) or looks_like_refined_rec_request(user_msg):
        return False

    lower = user_msg.strip().lower()
    if not lower:
        return False

    has_context = has_recent_recommendations_in_context(conversation_context)
    has_justify = any(s in lower for s in _JUSTIFY_PRIOR_SIGNALS) or (
        "explain" in lower and any(s in lower for s in _READ_HISTORY_FOR_JUSTIFY)
    )
    uses_read_history = any(s in lower for s in _READ_HISTORY_FOR_JUSTIFY)

    if has_context and has_justify:
        return True
    if has_context and uses_read_history and "explain" in lower:
        return True
    # Without planner context (e.g. taste.py): require both justify + read-history cues
    if not has_context and has_justify and uses_read_history:
        return True

    return False


def looks_like_alternate_rec_request(user_msg: str) -> bool:
    """User is asking for different/new books (often after rejecting a prior pick)."""
    import re

    lower = user_msg.strip().lower()
    if not lower:
        return False

    # "Other books like this one" is a new rec — even though it references the current pick.
    if re.search(r"\b(?:other|another|more|any)\s+books?\b", lower):
        if any(w in lower for w in ("about", "that", "on", "for", "like", "how", "similar")):
            return True
    if any(p in lower for p in NEW_TOPIC_REC_PHRASES):
        return True
    if re.search(
        r"\bbooks?\b.*\b(about|on|that (?:talk|discuss|cover|explore))\b",
        lower,
    ):
        return True

    if refers_to_prior_recommendation(user_msg):
        return False
    if re.search(r"\bthis book\b", lower):
        return False
    if any(
        p in lower
        for p in (
            "not super interesting",
            "not that interesting",
            "not very interesting",
            "doesn't interest",
            "does not interest",
            "not interested in",
        )
    ):
        if "book" in lower or "read" in lower:
            return True
    return False


def looks_like_discuss_pick_question(user_msg: str) -> bool:
    """Question about a numbered pick — not a request for acquisition links."""
    from app.find_book_context import parse_discuss_pick_ordinal
    from app.find_book_utils import _has_link_intent
    from app.intent_utils import looks_like_add_want_request
    from app.list_utils import looks_like_list_request
    from app.read_list_utils import looks_like_remove_read_request
    from app.want_list_utils import looks_like_remove_want_request

    lower = user_msg.strip().lower()
    if looks_like_list_request(user_msg):
        return False
    if looks_like_add_want_request(user_msg):
        return False
    if looks_like_remove_want_request(user_msg) or looks_like_remove_read_request(user_msg):
        return False

    ordinal = parse_discuss_pick_ordinal(user_msg)
    if ordinal is None:
        return False

    if _has_link_intent(lower):
        return False
    if looks_like_alternate_rec_request(user_msg):
        return False
    if looks_like_refined_rec_request(user_msg) or looks_like_rec_refinement_request(user_msg):
        return False

    question_signals = (
        "?",
        "would ",
        "will ",
        "does ",
        "is ",
        "tell me more",
        "what kind",
        "what about",
        "why ",
        "how ",
        "work as",
        "available as",
        "good as",
        "audiobook",
        "audio book",
        "ebook",
        "e-book",
        "paperback",
        "hardcover",
        "makes you think",
        "think i'll like",
        "think i will like",
    )
    return any(s in lower for s in question_signals)


def looks_like_discuss_content(user_msg: str) -> bool:
    """Message reads like Q&A about an existing pick — without requiring conversation context."""
    from app.find_book_context import parse_discuss_pick_ordinal
    from app.intent_utils import looks_like_rec_request

    if looks_like_rec_request(user_msg):
        return False

    lower = user_msg.strip().lower()
    if not lower:
        return False

    if looks_like_alternate_rec_request(user_msg):
        return False

    if looks_like_refined_rec_request(user_msg):
        return False

    if looks_like_rec_refinement_request(user_msg):
        return False

    if looks_like_discuss_pick_question(user_msg):
        return True

    if looks_like_justify_prior_pick(user_msg):
        return True

    if looks_like_why_about_recommendations(user_msg):
        return True

    if refers_to_prior_recommendation(user_msg):
        return True

    if any(s in lower for s in DISCUSS_QUESTION_SIGNALS):
        if "?" in user_msg or lower.startswith(("does ", "is ", "will ", "would ", "can ", "what ")):
            return True
        if "tell me more" in lower:
            if parse_discuss_pick_ordinal(user_msg) or refers_to_prior_recommendation(user_msg):
                return True

    if parse_discuss_pick_ordinal(user_msg) and "tell me more" in lower:
        return True

    if "?" in user_msg and len(user_msg) < 320:
        if any(w in lower for w in ("it ", "this ", "that ", "the book", "the one")):
            return True

    return False


def looks_like_discuss_followup(user_msg: str, conversation_context: str = "") -> bool:
    """
    True when the user is asking about a book already recommended, not requesting new picks.
    """
    if not has_recent_recommendations_in_context(conversation_context):
        return False
    return looks_like_discuss_content(user_msg)


async def should_route_to_discuss(
    store: Any,
    phone: str,
    user_msg: str,
    conversation_context: str,
) -> bool:
    """
    Stay on discuss across multi-turn Q&A until the user explicitly asks for another route.
    """
    from app.find_book_context import load_find_book_session, parse_discuss_pick_ordinal
    from app.intent_utils import looks_like_rec_request
    from app.list_utils import looks_like_list_request
    from app.want_list_log import looks_like_batch_add_want
    from app.read_list_utils import looks_like_remove_read_request
    from app.want_list_utils import looks_like_remove_want_request

    if looks_like_rec_request(user_msg):
        return False

    if looks_like_list_request(user_msg):
        return False
    if looks_like_batch_add_want(user_msg, {}):
        return False
    if looks_like_remove_read_request(user_msg):
        return False
    if looks_like_remove_want_request(user_msg):
        return False
    if looks_like_refined_rec_request(user_msg) or looks_like_rec_refinement_request(user_msg):
        return False
    if looks_like_alternate_rec_request(user_msg):
        return False

    if looks_like_justify_prior_pick(user_msg, conversation_context):
        return True
    if looks_like_why_about_recommendations(user_msg):
        return True
    if looks_like_discuss_pick_question(user_msg):
        return True

    session = await load_find_book_session(store, phone)
    if session.get("focus_book_id") and looks_like_discuss_content(user_msg):
        return True

    if has_recent_recommendations_in_context(conversation_context) and looks_like_discuss_content(
        user_msg
    ):
        return True

    if parse_discuss_pick_ordinal(user_msg) and has_recent_recommendations_in_context(
        conversation_context
    ):
        return True

    return False


def _normalize_title_key(title: str) -> str:
    import re

    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def _title_in_allowed(title: str, allowed_books: list[dict]) -> bool:
    norm = _normalize_title_key(title)
    if len(norm) < 3:
        return False
    for book in allowed_books:
        allowed = _normalize_title_key(str(book.get("title") or ""))
        if not allowed:
            continue
        if norm in allowed or allowed in norm:
            return True
    return False


def extract_named_book_for_search(user_msg: str) -> str | None:
    """Title the user names when asking about a book outside the last rec set."""
    import re

    if looks_like_why_about_recommendations(user_msg):
        return None

    patterns = (
        r"\babout\s+(.+?)(?:\?|$)",
        r"\blike\s+(.+?)(?:\?|$)",
        r"\bcompare(?:d)?\s+to\s+(.+?)(?:\?|$)",
        r"\bbooks?\s+about\s+(.+?)(?:\?|$)",
        r"\bbooks?\s+on\s+(.+?)(?:\?|$)",
        r"\b(?:tell me about|discuss)\s+(.+?)(?:\?|$)",
    )
    for pat in patterns:
        m = re.search(pat, user_msg.strip(), re.IGNORECASE)
        if m:
            topic = m.group(1).strip(" .,;\"'")
            if 3 <= len(topic) <= 80:
                return topic
    return None


def redirect_discuss_to_recommend_topic(
    user_msg: str,
    allowed_books: list[dict],
) -> str | None:
    """
    When discuss would hallucinate about a title not in last recommendations,
    return a rec_want topic for catalog search instead.
    """
    from app.find_book_context import parse_discuss_pick_ordinal

    if parse_discuss_pick_ordinal(user_msg):
        return None

    topic = extract_named_book_for_search(user_msg)
    if not topic:
        return None
    if _title_in_allowed(topic, allowed_books):
        return None
    return f"Books about {topic} or similar to {topic}"


def apply_discuss_override(
    user_msg: str,
    conversation_context: str,
    actions: list[str],
) -> list[str]:
    """Force discuss-only when user is clearly continuing the last recommendation thread."""
    from app.compound_actions import looks_like_compound_log_and_recommend
    from app.list_utils import looks_like_list_request

    if looks_like_compound_log_and_recommend(user_msg):
        merged = set(actions or [])
        merged.add("recommend")
        merged.add("log_read")
        merged.discard("discuss")
        from app.actions import prioritize_actions

        return prioritize_actions(list(merged))

    if looks_like_list_request(user_msg):
        blocked = {
            "help",
            "discuss",
            "recommend",
            "add_want",
            "log_read",
            "remove_want",
            "remove_read",
        }
        kept = [a for a in actions if a not in blocked]
        if "list" not in kept:
            kept.insert(0, "list")
        return ["list"] if "list" in kept else ["list"]

    if looks_like_justify_prior_pick(user_msg, conversation_context):
        return ["discuss"]

    if looks_like_rec_refinement_request(user_msg):
        if "recommend" not in actions:
            actions = ["recommend", *actions]
        return [a for a in actions if a != "discuss"] or ["recommend"]

    if looks_like_refined_rec_request(user_msg):
        if "recommend" not in actions:
            actions = ["recommend", *actions]
        return [a for a in actions if a != "discuss"] or ["recommend"]

    if looks_like_alternate_rec_request(user_msg):
        if "recommend" not in actions:
            actions = ["recommend", *actions]
        return [a for a in actions if a != "discuss"] or ["recommend"]

    if looks_like_why_about_recommendations(user_msg):
        return ["discuss"]

    from app.discuss_utils import looks_like_discuss_pick_question

    if looks_like_discuss_pick_question(user_msg):
        return ["discuss"]

    if not looks_like_discuss_followup(user_msg, conversation_context):
        return actions
    # Drop help/recommend/list — this turn is Q&A about existing picks
    blocked = {
        "help",
        "recommend",
        "list",
        "add_want",
        "log_read",
        "remove_want",
        "remove_read",
    }
    kept = [a for a in actions if a not in blocked]
    if "discuss" not in kept:
        kept.insert(0, "discuss")
    return ["discuss"] if "discuss" in kept else ["discuss"]
