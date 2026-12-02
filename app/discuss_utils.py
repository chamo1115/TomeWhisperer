"""Detect follow-up questions about recent recommendations (discuss, not help/rec)."""

from __future__ import annotations

from typing import Any, Literal

DiscussIntent = Literal[
    "last_rec",
    "memory_query",
    "compare_backlog",
    "friend_rec_query",
    "justify_prior",
    "reading_profile",
]
DiscussSubmode = Literal[
    "why_saved",
    "who_recommended",
    "what_i_thought",
    "memory_synthesis",
    "why_should_read",
    "dnf_reflect",
    "pick_synthesis",
    "genres_enjoyed",
]


def _normalize_apostrophes(text: str) -> str:
    """Normalize curly quotes so routing patterns match Telegram input."""
    return (
        (text or "")
        .replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )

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
    "can this",
    "would this",
    "would it",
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
    "make me think",
    "reflect on",
    "reflect",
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
    if re.search(
        r"\bwhy\s+did\s+i\s+(?:save|add|stop|start|read|pick|finish|quit|bother|try)\b",
        lower,
    ):
        return False
    if re.search(r"\bwhy\s+should\s+i\s+read\b", lower):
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
        or (
            "adjust" in lower
            and re.search(r"\b(?:recommend(?:ation)?|pick|suggestion|rec)\b", lower)
        )
    )
    if not wants_new_picks:
        return False

    tweak_markers = (
        "adjust",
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
        "short",
        "shorter",
        "longer",
        "light",
        "lighter",
        "educative",
        "educational",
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
    "why do you think i'll like",
    "why do you think i will like",
    "think i'll like",
    "think i will like",
    "explain why",
    "explain to me why",
    "sell me on",
    "persuade me",
)

_READ_HISTORY_FOR_JUSTIFY = (
    "read before",
    "read list",
    "read books",
    "previous read",
    "given my",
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


def _justify_prior_pick_patterns(user_msg: str) -> tuple[bool, bool]:
    """Pattern-only check — safe to call from memory routing (no cross-module recursion)."""
    import re

    lower = _normalize_apostrophes(user_msg).strip().lower()
    if not lower:
        return False, False
    has_justify = any(s in lower for s in _JUSTIFY_PRIOR_SIGNALS) or (
        "explain" in lower and any(s in lower for s in _READ_HISTORY_FOR_JUSTIFY)
    )
    if not has_justify and re.search(r"\bwhy\s+do\s+you\s+think\b", lower) and re.search(
        r"\blike\b", lower
    ):
        has_justify = True
    # "Why do you think I'll like #3 / number 3?" is justify even without
    # explicit "from my reads" — ordinal + why/like is the survey payoff ask.
    if not has_justify and re.search(r"\bwhy\b", lower) and re.search(
        r"\blike\b", lower
    ):
        if re.search(r"(?:#\s*\d+|number\s+\d+|\border\b)", lower):
            has_justify = True
    uses_read_history = any(s in lower for s in _READ_HISTORY_FOR_JUSTIFY)
    return has_justify, uses_read_history


def looks_like_justify_prior_pick(user_msg: str, conversation_context: str = "") -> bool:
    """
    User wants a persuasive case for an already-recommended pick using read history —
    not a fresh catalog search.
    """
    import re

    if looks_like_alternate_rec_request(user_msg) or looks_like_refined_rec_request(user_msg):
        return False

    lower = user_msg.strip().lower()
    if not lower:
        return False

    has_justify, uses_read_history = _justify_prior_pick_patterns(user_msg)
    has_context = has_recent_recommendations_in_context(conversation_context)

    if has_context and has_justify:
        return True
    if has_context and uses_read_history and "explain" in lower:
        return True
    # Ordinal "why will I like #N?" — treat as justify whenever last picks exist
    # in session (resolve path) or context; also allow without context string when
    # the message itself carries an ordinal (action_runner has last_rec_books).
    from app.find_book_context import parse_discuss_pick_ordinal

    if has_justify and parse_discuss_pick_ordinal(user_msg) is not None:
        if has_context or uses_read_history:
            return True
        # Bare "why do you think I'll like number 3?" after a backlog rec —
        # classify as justify so Preferred fit anchors stay on this path.
        if re.search(r"\bwhy\s+do\s+you\s+think\b", _normalize_apostrophes(lower)):
            return True
    # Without planner context (e.g. taste.py): require both justify + read-history cues
    if not has_context and has_justify and uses_read_history:
        return True

    # Product phrase: "Why do you think I'll like Anathem?" — read-history justify
    # even when the user omits "from my reading history". Must win over memory
    # Synthesis (why-saved / tell-me-more).
    if has_justify and re.search(
        r"\bwhy\s+do\s+you\s+think\b", _normalize_apostrophes(lower)
    ) and re.search(r"\blike\b", lower):
        return True

    return False


def looks_like_alternate_rec_request(user_msg: str) -> bool:
    """User is asking for different/new books (often after rejecting a prior pick)."""
    import re

    from app.memory_retrieve import looks_like_compare_backlog_query, looks_like_memory_discuss_query

    lower = user_msg.strip().lower()
    if not lower:
        return False
    if looks_like_compare_backlog_query(user_msg) or looks_like_memory_discuss_query(user_msg):
        return False
    if lower.startswith("compare"):
        return False

    # "Other books like this one" is a new rec — even though it references the current pick.
    if re.search(r"\b(?:other|another|more|any)\s+books?\b", lower):
        if any(w in lower for w in ("about", "that", "on", "for", "like", "how", "similar")):
            return True
    if any(p in lower for p in NEW_TOPIC_REC_PHRASES):
        return True
    if re.search(r"\bbooks?\s+(?:about|on)\b", lower):
        return True
    if re.search(r"\bbooks?\s+that\s+(?:talk|discuss|cover|explore)\b", lower):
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


def looks_like_discuss_continuation_question(user_msg: str) -> bool:
    """Follow-up Q&A while a discuss thread is still open — not a fresh rec/import."""
    import re

    from app.find_book_utils import looks_like_find_book_request
    from app.list_utils import looks_like_list_request

    if looks_like_find_book_request(user_msg):
        return False

    if looks_like_alternate_rec_request(user_msg):
        return False
    if looks_like_refined_rec_request(user_msg):
        return False
    if looks_like_rec_refinement_request(user_msg):
        return False
    if looks_like_list_request(user_msg):
        return False

    lower = user_msg.strip().lower()
    if not lower:
        return False

    continuation_signals = (
        "can this",
        "can it",
        "would this",
        "would it",
        "does this",
        "does it",
        "is this",
        "is it",
        "will this",
        "will it",
        "which should i",
        "which one should",
        "which biography",
        "which pick",
        "should i choose",
        "should i start",
        "choose first",
        "pick first",
        "start with",
        "why did i even start",
        "why did i start",
        "why did i read",
        "why did i pick",
        "why did i bother",
        "what might i not like",
        "hook me",
        "engaging read",
        "reflect on",
        "make me reflect",
        "make me think",
    )
    if any(s in lower for s in continuation_signals):
        return True

    if "?" in user_msg and re.search(r"\(\s*e\.?\s*g\.?", user_msg, re.I):
        if any(w in lower for w in ("which", "choose", "pick", "start", "should i")):
            return True

    if "?" in user_msg and any(
        w in lower for w in ("this ", "it ", "that ", "the book", "the one")
    ):
        if not re.search(r"\b(?:help me find|where can i|where do i|links for)\b", lower):
            return True

    return False


def looks_like_discuss_content(user_msg: str) -> bool:
    """Message reads like Q&A about an existing pick — without requiring conversation context."""
    from app.find_book_context import parse_discuss_pick_ordinal
    from app.find_book_utils import looks_like_find_book_request
    from app.intent_utils import looks_like_rec_request

    if looks_like_find_book_request(user_msg):
        return False

    if looks_like_saved_book_discuss_query(user_msg):
        return True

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
        from app.find_book_utils import _has_link_intent

        if _has_link_intent(user_msg.lower()):
            return False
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
    from app.pending_whisper import get_pending_whisper

    if await get_pending_whisper(store, phone):
        return False

    from app.find_book_context import load_find_book_session, parse_discuss_pick_ordinal

    session = await load_find_book_session(store, phone)
    pick_books = list(session.get("rec_pick_books") or [])
    ordinal = parse_discuss_pick_ordinal(user_msg)
    if ordinal is not None and pick_books and len(pick_books) >= ordinal:
        lower = user_msg.lower()
        if "tell me more" in lower or looks_like_discuss_pick_question(user_msg):
            return True
    from app.find_book_utils import looks_like_find_book_request
    from app.intent_utils import looks_like_rec_request
    from app.list_utils import looks_like_list_request
    from app.read_log import looks_like_chat_single_log_read
    from app.want_list_log import looks_like_batch_add_want
    from app.read_list_utils import looks_like_remove_read_request
    from app.want_list_utils import looks_like_remove_want_request

    if looks_like_find_book_request(user_msg):
        return False

    if looks_like_list_request(user_msg):
        return False

    from app.memory_retrieve import looks_like_memory_discuss_query

    if looks_like_memory_discuss_query(user_msg):
        return True

    if looks_like_batch_add_want(user_msg, {}):
        return False
    if looks_like_remove_read_request(user_msg):
        return False
    if looks_like_remove_want_request(user_msg):
        return False
    if looks_like_chat_single_log_read(user_msg):
        return False

    want = await store.get_want_list(phone)
    read = await store.get_read_list(phone)
    if match_list_book_in_message(user_msg, want + read) and looks_like_list_book_discuss(
        user_msg
    ):
        return True

    if looks_like_named_title_discuss(user_msg):
        return True

    if looks_like_saved_book_discuss_query(user_msg):
        return True

    if looks_like_rec_request(user_msg):
        return False

    if looks_like_refined_rec_request(user_msg) or looks_like_rec_refinement_request(user_msg):
        return False
    if looks_like_alternate_rec_request(user_msg):
        return False

    discuss_open = bool(
        session.get("discuss_thread_active")
        or session.get("focus_title")
        or session.get("focus_book_id")
    )
    if discuss_open and looks_like_discuss_continuation_question(user_msg):
        return True

    if looks_like_justify_prior_pick(user_msg, conversation_context):
        return True
    if looks_like_why_about_recommendations(user_msg):
        return True
    if looks_like_discuss_pick_question(user_msg):
        return True

    if discuss_open and looks_like_discuss_content(user_msg):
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


def extract_saved_book_from_memory_query(user_msg: str) -> str | None:
    """Title embedded in why-saved / who-recommended / what-I-thought questions."""
    import re

    patterns = (
        r"\bwhy\s+did\s+i\s+(?:save|add|keep|put)\s+(.+?)\??\s*$",
        r"\bwhy\s+is\s+(.+?)\s+(?:on\s+my\s+(?:want|tbr|list|shelf)|here|saved)\b",
        r"\bwhy\s+is\s+(.+?)\s+on\s+my\s+(?:want\s+list|tbr|reading\s+list)\b",
        r"\bwho\s+recommended\s+(.+?)\??\s*$",
        r"\bwho\s+(?:told\s+me\s+(?:about|to\s+read)|suggested)\s+(.+?)\??\s*$",
        r"\bwhat\s+did\s+i\s+think\s+(?:about|of)\s+(.+?)\??\s*$",
        r"\bwhat\s+(?:was|were)\s+my\s+(?:note|notes|thoughts?)\s+(?:on|about|for)\s+(.+?)\??\s*$",
        r"\bwhy\s+should\s+i\s+read\s+(.+?)\??\s*$",
        r"\bwhy\s+do\s+you\s+think\s+i(?:'ll| will)\s+like\s+(.+?)\??\s*$",
        r"\bwhy\s+did\s+i\s+stop\s+reading\s+(.+?)\??\s*$",
        r"\bwhy\s+did\s+i\s+(?:even\s+)?(?:start|read|pick)\s+(.+?)\??\s*$",
    )
    for pat in patterns:
        m = re.search(pat, user_msg.strip(), re.I)
        if m:
            title = m.group(1).strip(" .,;\"'")
            # Drop trailing "to my want list" residue if capture was greedy
            title = re.sub(
                r"\s+(?:to\s+my\s+(?:want|tbr|list).*)$",
                "",
                title,
                flags=re.I,
            ).strip(" .,;\"'")
            if len(title) >= 3:
                return title
    return None


def match_list_book_in_message(
    user_msg: str,
    list_rows: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Best matching read/want row when the user names a saved title."""
    from app.list_match_utils import normalize_title_key, title_matches_query

    if not user_msg or not list_rows:
        return None

    msg_key = normalize_title_key(user_msg)

    best: dict[str, Any] | None = None
    best_len = 0
    for row in list_rows:
        title = (row.get("title") or "").strip()
        if len(title) < 3:
            continue
        title_key = normalize_title_key(title)
        if len(title_key) >= 4 and title_key in msg_key and len(title) > best_len:
            best = row
            best_len = len(title)
            continue
        if title_matches_query(user_msg, title) and len(title) > best_len:
            best = row
            best_len = len(title)
    if best:
        return best

    named = extract_named_book_for_discuss(user_msg) or extract_saved_book_from_memory_query(
        user_msg
    )
    if named:
        for row in list_rows:
            if title_matches_query(named, row.get("title") or ""):
                return row
    return None


def classify_discuss_intent(user_msg: str) -> DiscussIntent:
    """Route discuss to last recommendations vs saved memory vs backlog compare."""
    from app.find_book_context import parse_discuss_pick_ordinal
    from app.memory_retrieve import (
        looks_like_compare_backlog_query,
        looks_like_friend_rec_query,
        looks_like_memory_discuss_query,
        looks_like_reading_profile_query,
    )

    if looks_like_reading_profile_query(user_msg):
        return "reading_profile"
    if looks_like_compare_backlog_query(user_msg):
        return "compare_backlog"
    if looks_like_friend_rec_query(user_msg):
        return "friend_rec_query"
    if looks_like_justify_prior_pick(user_msg):
        return "justify_prior"
    if parse_discuss_pick_ordinal(user_msg):
        return "last_rec"
    if looks_like_memory_discuss_query(user_msg):
        return "memory_query"
    if looks_like_saved_book_discuss_query(user_msg):
        return "memory_query"
    if refers_to_prior_recommendation(user_msg):
        return "last_rec"
    return "last_rec"


def classify_discuss_submode(user_msg: str, discuss_intent: DiscussIntent) -> DiscussSubmode | None:
    """Prompt sub-mode within discuss_intent (Phase B — synthesis vs why-saved)."""
    import re

    lower = _normalize_apostrophes(user_msg).strip().lower()
    if not lower:
        return None

    if discuss_intent == "reading_profile":
        return "genres_enjoyed"

    if discuss_intent == "memory_query":
        # Book-centric "who recommended X?" (not "what did Maya recommend?").
        if re.search(
            r"\bwho\s+(?:recommended|suggested|told\s+me\s+(?:about|to\s+read))\b",
            lower,
        ):
            return "who_recommended"
        if re.search(
            r"\bwhat\s+did\s+i\s+think\s+(?:about|of)\b",
            lower,
        ) or re.search(
            r"\bwhat\s+(?:was|were)\s+my\s+(?:note|notes|thoughts?)\b",
            lower,
        ):
            return "what_i_thought"
        if re.search(r"\bwhy\s+did\s+i\s+(?:save|add|keep|put)\b", lower):
            return "why_saved"
        if re.search(
            r"\bwhy\s+is\s+(?:this|it|.+?)\s+(?:here|on\s+my\s+(?:want|tbr|list|shelf)|saved)\b",
            lower,
        ) or re.search(r"\bwhy\s+is\s+this\s+here\b", lower):
            return "why_saved"
        if re.search(r"\bwhy\s+should\s+i\s+read\b", lower):
            return "why_should_read"
        if re.search(
            r"\bwhy\s+did\s+i\s+(?:even\s+)?(?:start|read|pick|choose|bother|try|stop|quit)\b",
            lower,
        ) or re.search(r"\bwhy\s+did\s+i\s+stop\s+reading\b", lower):
            return "dnf_reflect"
        if re.search(r"\bwhy\s+(?:didn't|did not|couldn't|could not)\s+(?:i\s+)?finish\b", lower):
            return "dnf_reflect"
        return "memory_synthesis"

    if discuss_intent == "compare_backlog":
        return "memory_synthesis"

    if discuss_intent == "last_rec":
        return "pick_synthesis"

    return None


async def list_row_to_discuss_book(
    store: Any,
    phone: str,
    row: dict[str, Any],
) -> dict[str, Any]:
    """Build a discuss payload from a want/read list row."""
    from app.memory_retrieve import build_memory_context_for_book

    book_id = row.get("id")
    memory_block = await build_memory_context_for_book(store, phone, row)

    if book_id is not None and int(book_id) > 0:
        full = await store.get_book_by_id(
            int(book_id),
            phone=phone,
            prefer_title=str(row.get("title") or "") or None,
        )
        if full:
            desc = (full.get("description") or full.get("llm_pitch_snippet") or "").strip()[:650]
            if memory_block:
                desc = (
                    f"{memory_block}\n\n## Catalog (About this book)\n{desc}"
                    if desc
                    else memory_block
                )
            return {
                "id": full["id"],
                "title": full["title"],
                "author": full.get("author") or row.get("author") or "Unknown",
                "description": desc,
                "genres": full.get("genres") or "",
            }

    no_catalog_note = (
        "(No catalog entry on file — answer from the saved note only; "
        "do not invent catalog blurbs or plot details.)"
    )
    if memory_block:
        desc = f"{memory_block}\n\n{no_catalog_note}"
    else:
        desc = f"Saved on your list — no notes yet.\n\n{no_catalog_note}"
    return {
        "id": book_id if book_id is not None else -1,
        "title": row.get("title") or "Unknown",
        "author": row.get("author") or "Unknown",
        "description": desc,
        "genres": "",
    }


async def resolve_discuss_books(
    store: Any,
    phone: str,
    user_msg: str,
    *,
    last_rec_books: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Discuss context: last rec ordinals, memory query, compare backlog, or named list book."""
    from app.find_book_context import parse_discuss_pick_ordinal
    from app.list_match_utils import normalize_title_key, title_matches_query
    from app.memory_retrieve import resolve_compare_backlog_rows

    intent = classify_discuss_intent(user_msg)
    ordinal = parse_discuss_pick_ordinal(user_msg)

    if intent == "compare_backlog":
        compare_rows = await resolve_compare_backlog_rows(store, phone, user_msg)
        if len(compare_rows) >= 2:
            books = []
            for row in compare_rows:
                books.append(await list_row_to_discuss_book(store, phone, row))
            return books

    if intent == "friend_rec_query":
        from app.memory_retrieve import resolve_friend_rec_discuss_books

        return await resolve_friend_rec_discuss_books(store, phone, user_msg)

    if looks_like_justify_prior_pick(user_msg) and last_rec_books:
        from app.find_book_context import load_find_book_session

        if ordinal is not None:
            idx = ordinal - 1
            if 0 <= idx < len(last_rec_books):
                return [last_rec_books[idx]]

        session = await load_find_book_session(store, phone)
        focus = (session.get("focus_title") or "").strip()
        if focus:
            for book in last_rec_books:
                if title_matches_query(focus, book.get("title") or ""):
                    return [book]

        want = await store.get_want_list(phone)
        read = await store.get_read_list(phone)
        named_row = match_list_book_in_message(user_msg, want)
        if named_row is None:
            named_row = match_list_book_in_message(user_msg, read)
        if named_row:
            # Prefer last-rec copy when the named shelf title was also a pick
            # (richer rec context). Otherwise justify the shelf book itself —
            # NEVER fall through to last_rec[0] (e.g. Anathem) for
            # "Will I like The Solitaire Mystery?" on Want.
            for book in last_rec_books:
                if title_matches_query(named_row.get("title") or "", book.get("title") or ""):
                    return [book]
            return [await list_row_to_discuss_book(store, phone, named_row)]

        import re

        # Pronoun / bare justify after a rec list → first last-rec pick.
        if re.search(r"\b(?:this|that|it)\b", user_msg, re.I):
            return [last_rec_books[0]]
        return [last_rec_books[0]]

    # justify_prior with a named shelf title and no last-rec session
    if looks_like_justify_prior_pick(user_msg):
        want = await store.get_want_list(phone)
        read = await store.get_read_list(phone)
        named_row = match_list_book_in_message(user_msg, want)
        if named_row is None:
            named_row = match_list_book_in_message(user_msg, read)
        if named_row:
            return [await list_row_to_discuss_book(store, phone, named_row)]

    want = await store.get_want_list(phone)
    read = await store.get_read_list(phone)
    list_row = match_list_book_in_message(user_msg, want)
    if list_row is None:
        list_row = match_list_book_in_message(user_msg, read)

    if list_row and looks_like_list_book_discuss(user_msg):
        return [await list_row_to_discuss_book(store, phone, list_row)]

    if last_rec_books and ordinal is not None:
        idx = ordinal - 1
        if 0 <= idx < len(last_rec_books):
            return [last_rec_books[idx]]

    if last_rec_books:
        msg_key = normalize_title_key(user_msg)
        for book in last_rec_books:
            title = (book.get("title") or "").strip()
            title_key = normalize_title_key(title)
            if len(title_key) >= 4 and title_key in msg_key:
                return [book]
        named = extract_named_book_for_search(user_msg) or extract_saved_book_from_memory_query(
            user_msg
        )
        if named:
            for book in last_rec_books:
                if title_matches_query(named, book.get("title") or ""):
                    return [book]

    if intent == "memory_query":
        from app.memory_retrieve import resolve_memory_discuss_row

        memory_row = await resolve_memory_discuss_row(store, phone, user_msg)
        if memory_row:
            return [await list_row_to_discuss_book(store, phone, memory_row)]

    if intent == "last_rec" and last_rec_books:
        return last_rec_books

    if list_row:
        return [await list_row_to_discuss_book(store, phone, list_row)]

    if looks_like_named_title_discuss(user_msg):
        named = extract_named_book_for_search(user_msg)
        if named:
            from app.book_match import pick_best_match

            matches = await store.search_books_by_title_author(named, None, limit=8)
            if matches:
                best = pick_best_match(named, None, matches)
                if best:
                    return [best]
            return [
                {
                    "id": -1,
                    "title": named,
                    "author": "Unknown",
                    "description": f"Discussing *{named}* — not in your saved lists yet.",
                    "genres": "",
                }
            ]

    # Card Discuss / active thread: keep answering about the focused shelf book
    # even when the follow-up omits the title ("what are the themes?").
    from app.find_book_context import load_find_book_session

    session = await load_find_book_session(store, phone)
    focus_title = (session.get("focus_title") or "").strip()
    focus_id = session.get("focus_book_id")
    if session.get("discuss_thread_active") or focus_title or focus_id:
        focus_row = None
        if focus_id is not None:
            try:
                fid = int(focus_id)
            except (TypeError, ValueError):
                fid = None
            if fid is not None and fid > 0:
                for row in want + read:
                    if row.get("id") is not None and int(row["id"]) == fid:
                        focus_row = row
                        break
        if focus_row is None and focus_title:
            for row in want + read:
                if title_matches_query(focus_title, row.get("title") or ""):
                    focus_row = row
                    break
        if focus_row is not None:
            return [await list_row_to_discuss_book(store, phone, focus_row)]
        if focus_title:
            return [
                {
                    "id": int(focus_id) if focus_id is not None else -1,
                    "title": focus_title,
                    "author": "Unknown",
                    "description": f"Discussing *{focus_title}*.",
                    "genres": "",
                }
            ]

    return []


def looks_like_list_book_discuss(user_msg: str) -> bool:
    """Discuss a named title — not a fresh rec or list command."""
    from app.intent_utils import looks_like_discuss_request
    from app.memory_retrieve import looks_like_memory_discuss_query

    if looks_like_memory_discuss_query(user_msg):
        return True
    if looks_like_saved_book_discuss_query(user_msg):
        return True
    if extract_named_book_for_search(user_msg):
        return True
    if looks_like_discuss_request(user_msg):
        return True
    return looks_like_discuss_content(user_msg)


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


def extract_named_book_for_discuss(user_msg: str) -> str | None:
    """Title from discuss-style questions — stops at sentence boundaries."""
    import re

    if looks_like_why_about_recommendations(user_msg):
        return None

    patterns = (
        r"\btell me more about\s+(.+?)(?:\.\s+|\?\s*|$)",
        r"\btell me about\s+(.+?)(?:\.\s+|\?\s*|$)",
        r"\bdiscuss\s+(.+?)(?:\.\s+|\?\s*|$)",
        r"\bwhy should i read\s+(.+?)(?:\.\s+|\?\s*|$)",
    )
    for pat in patterns:
        m = re.search(pat, user_msg.strip(), re.IGNORECASE)
        if m:
            topic = m.group(1).strip(" .,;\"'")
            if 3 <= len(topic) <= 80:
                return topic
    return extract_named_book_for_search(user_msg)


def looks_like_saved_book_discuss_query(user_msg: str) -> bool:
    """Discuss a named title on the shelf — not a fresh catalog rec."""
    import re

    from app.memory_retrieve import looks_like_memory_discuss_query

    lower = user_msg.lower().strip()
    if not lower:
        return False
    if looks_like_memory_discuss_query(user_msg):
        return True
    named = extract_named_book_for_discuss(user_msg)
    if not named:
        return False
    if re.search(r"\btell me more about\b", lower):
        return True
    if re.search(r"\btell me about\b", lower) and "?" in user_msg:
        return True
    if re.search(r"\bwhy is this a good next book\b", lower):
        return True
    if re.search(r"\bgood next book for me\b", lower):
        return True
    if re.search(r"\bwhy should i read\b", lower):
        return True
    if re.search(r"\bworth (?:reading|my time)\b", lower):
        return True
    from app.intent_utils import looks_like_discuss_request

    if looks_like_discuss_request(user_msg):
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


def looks_like_named_title_discuss(user_msg: str) -> bool:
    """User names a specific title to discuss — not a open-ended topic rec."""
    import re

    if not re.search(r"\b(?:tell me more about|tell me about|discuss)\s+", user_msg, re.I):
        return False
    topic = extract_named_book_for_discuss(user_msg)
    if not topic or len(topic) < 3 or len(topic) > 80:
        return False
    if re.match(r"^books?\s+(?:about|on)\b", topic, re.I):
        return False
    return True


def redirect_discuss_to_recommend_topic(
    user_msg: str,
    allowed_books: list[dict],
) -> str | None:
    """
    When discuss would hallucinate about a title not in last recommendations,
    return a rec_want topic for catalog search instead.
    """
    from app.find_book_context import parse_discuss_pick_ordinal
    from app.memory_retrieve import looks_like_memory_discuss_query

    if parse_discuss_pick_ordinal(user_msg):
        return None
    if looks_like_named_title_discuss(user_msg):
        return None
    if looks_like_discuss_content(user_msg):
        return None
    if looks_like_memory_discuss_query(user_msg):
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
    from app.intent_utils import looks_like_rec_request
    from app.list_utils import looks_like_list_request

    if looks_like_rec_request(user_msg):
        if "recommend" not in actions:
            actions = ["recommend", *actions]
        return [a for a in actions if a != "discuss"] or ["recommend"]

    if looks_like_compound_log_and_recommend(user_msg):
        merged = set(actions or [])
        merged.add("recommend")
        merged.add("log_read")
        merged.discard("discuss")
        from app.actions import prioritize_actions

        return prioritize_actions(list(merged))

    from app.memory_retrieve import looks_like_memory_discuss_query

    if looks_like_memory_discuss_query(user_msg):
        return ["discuss"]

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
