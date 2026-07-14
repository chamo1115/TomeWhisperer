"""Beta observability: feedback detection, weak-match scoring, discuss reply guard."""

from __future__ import annotations

import re
from typing import Any

# Words too generic to require in catalog text for a "strong" match.
_STOPWORDS = frozenset(
    {
        "about",
        "books",
        "book",
        "their",
        "there",
        "these",
        "those",
        "would",
        "should",
        "could",
        "based",
        "history",
        "reading",
        "recommend",
        "recommendations",
        "something",
        "similar",
        "different",
        "informed",
        "taste",
        "reader",
        "user",
        "want",
        "avoid",
        "exclude",
        "new",
        "next",
        "pick",
        "picks",
        "human",
        "evolution",
        "sources",
        "shaped",
    }
)

FEEDBACK_WRONG = frozenset(
    {
        "wrong",
        "bad rec",
        "bad recommendation",
        "bad reply",
        "that's wrong",
        "thats wrong",
        "not helpful",
        "missed the point",
        "off topic",
    }
)


def detect_feedback(user_msg: str) -> str | None:
    """Return feedback label if the user is flagging the previous bot turn."""
    lower = user_msg.strip().lower()
    if not lower:
        return None
    if lower in FEEDBACK_WRONG:
        return "wrong"
    if lower.startswith("wrong ") or lower.startswith("bad rec"):
        return "wrong"
    return None


def feedback_acknowledgment(label: str) -> str:
    if label == "wrong":
        return (
            "Thanks — I've flagged my last reply so I can review it. "
            "What should I have done differently? You can also rephrase your ask "
            "and I'll try again."
        )
    return "Thanks for the feedback — I've noted it."


def _keywords_from_rec_want(rec_want: str | None) -> list[str]:
    if not rec_want:
        return []
    text = rec_want.lower()
    if text.startswith("books about "):
        text = text[len("books about ") :]
    tokens = re.findall(r"[a-z]{4,}", text)
    return [t for t in tokens if t not in _STOPWORDS][:12]


def is_generic_taste_rec_want(rec_want: str | None) -> bool:
    """Broad 'based on my reads' asks — not a niche topic that needs a disclaimer."""
    if not rec_want:
        return True
    lower = rec_want.lower()
    generic_markers = (
        "read history",
        "reading taste",
        "reading history",
        "informed by the user",
        "based on their read",
        "next book",
        "new book recommendations",
        "different picks than the last",
        "closest related titles",
        "what do you recommend",
        "next best read",
    )
    return any(m in lower for m in generic_markers)


def is_taste_or_refinement_rec_want(
    rec_want: str | None,
    user_msg: str = "",
) -> bool:
    """
    Nuanced taste / contrast asks (less X, like Y, finished Z) — keyword match on
    catalog blurbs is meaningless; never treat as a failed topic search.
    """
    combined = f"{rec_want or ''} {user_msg}".lower()
    if not combined.strip():
        return False
    markers = (
        "less ",
        "more ",
        "similar",
        "same historical",
        "same feel",
        "same vibe",
        "like ",
        "finished reading",
        "just finished",
        "just read",
        "read next",
        "next best",
        "but i want",
        "keeps the",
        "historical component",
        "mythological",
        "based on my",
        "from my read",
        "in the style of",
        "in the vein of",
    )
    if any(m in combined for m in markers):
        return True
    if re.search(r"\b(?:less|more)\s+\w+", combined):
        return True
    return False


def assess_weak_match(
    rec_want: str | None,
    candidates: list[dict[str, Any]],
    *,
    user_msg: str = "",
    min_keyword_hits: int = 2,
) -> tuple[bool, str]:
    """
    True when no candidate description/genres strongly reflect rec_want keywords.
    Used for analytics only — not for user-facing apologies on taste-based asks.
    Returns (is_weak, reason_for_logs).
    """
    if is_generic_taste_rec_want(rec_want):
        return False, "generic_rec_want"
    if is_taste_or_refinement_rec_want(rec_want, user_msg):
        return False, "taste_or_refinement"
    keywords = _keywords_from_rec_want(rec_want)
    if not keywords or not candidates:
        return False, ""

    best_hits = 0
    for book in candidates[:12]:
        text = " ".join(
            str(book.get(k) or "") for k in ("title", "author", "genres", "description")
        ).lower()
        hits = sum(1 for kw in keywords if kw in text)
        best_hits = max(best_hits, hits)

    required_hits = min(min_keyword_hits, max(1, len(keywords)))
    if best_hits >= required_hits:
        return False, f"best_keyword_hits={best_hits}"

    return True, f"weak: keywords={keywords[:6]} best_hits={best_hits}"


WEAK_MATCH_PREFIX = (
    "I didn't find a strong match in my catalog for your specific topic — "
    "here are the closest related titles I could find:\n\n"
)


def prepend_weak_match_disclaimer(intro: str) -> str:
    intro = (intro or "").strip()
    if intro.lower().startswith("i didn't find"):
        return intro
    if intro:
        return WEAK_MATCH_PREFIX + intro
    return WEAK_MATCH_PREFIX.strip()


def _normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def extract_mentioned_titles(reply: str) -> list[str]:
    """Titles from markdown *Title* or **Title** patterns."""
    found: list[str] = []
    for m in re.finditer(r"\*\*([^*]+)\*\*|\*([^*]+)\*", reply):
        title = (m.group(1) or m.group(2) or "").strip()
        if len(title) > 3 and " by " not in title.lower():
            found.append(title)
    return found


def discuss_reply_has_foreign_titles(
    reply: str,
    allowed_books: list[dict[str, Any]],
) -> tuple[bool, list[str]]:
    """
    True if the reply mentions titles not in allowed_books (likely hallucinated).
    """
    from app.list_match_utils import title_matches_query

    allowed_norm = {_normalize_title(b["title"]) for b in allowed_books}
    allowed_norm |= {n for t in allowed_norm for n in [t[:30]] if len(n) > 8}

    def _is_allowed(title: str) -> bool:
        norm = _normalize_title(title)
        if len(norm) < 4:
            return True
        if any(norm in a or a in norm for a in allowed_norm):
            return True
        return any(title_matches_query(title, b.get("title") or "") for b in allowed_books)

    foreign: list[str] = []
    for raw in extract_mentioned_titles(reply):
        norm = _normalize_title(raw)
        if len(norm) < 4:
            continue
        if _is_allowed(raw):
            continue
        # Numbered list lines like "1. Title" without asterisks — skip short fragments
        if len(norm.split()) < 2 and len(norm) < 10:
            continue
        foreign.append(raw)

    return bool(foreign), foreign


DISCUSS_GUARD_REPLY = (
    "I can only discuss books from your last picks or your saved lists in this thread. "
    "For new topics, ask me to *recommend* books on that subject and I'll search the library."
)


def discuss_reply_looks_like_rec_list(reply: str) -> bool:
    """Discuss should explain prior picks — not emit a fresh numbered recommendation list."""
    import re

    numbered = re.findall(r"(?m)^\s*\d+\.\s+\S", reply.strip())
    return len(numbered) >= 2


def discuss_reply_recommends_read_books(
    reply: str,
    read_list: list[dict[str, Any]],
) -> bool:
    """Catch discuss replies that suggest books the user already finished."""
    if not read_list:
        return False
    from app.list_match_utils import title_matches_query

    for raw in extract_mentioned_titles(reply):
        for entry in read_list:
            read_title = (entry.get("title") or "").strip()
            if read_title and title_matches_query(raw, read_title):
                return True
    return False


def discuss_reply_cites_unlogged_as_finished(
    reply: str,
    read_list: list[dict[str, Any]],
    allowed_books: list[dict[str, Any]] | None = None,
) -> str | None:
    """
    Catch discuss treating a title as the user's finished read / personal taste proof
    when it is not on their read list.

    Covers hard past-tense ("you loved The Martian") and soft comparisons from friend-note
    metaphors that leak into chat history ("like The Martian", "Martian energy", "vibe you enjoy").
    """
    if not reply.strip():
        return None
    from app.list_match_utils import normalize_title_key, title_matches_query

    read_keys = {
        normalize_title_key(r.get("title") or "") for r in read_list if r.get("title")
    }
    allowed = allowed_books or []
    lower = reply.lower()
    past_cues = (
        "you read",
        "you've read",
        "you have read",
        "you finished",
        "you loved",
        "you enjoyed",
        "you enjoy",
        "did for you",
        "as you did with",
        "like you did with",
        "tore through",
        "on your read list",
        "from your reads",
        "your previous read",
        "you've finished",
    )
    comparison_cues = (
        "like *",
        "similar to",
        "reminiscent of",
        "in the vein of",
        "same energy",
        "that energy",
        "vibe you",
        "energy you",
        "problem-solving vibe",
        "as in *",
        "compares to",
        "compared to",
        "reminds you of",
    )
    has_evidence_language = any(cue in lower for cue in past_cues) or any(
        cue in lower for cue in comparison_cues
    )

    def _is_logged_or_allowed(title: str) -> bool:
        key = normalize_title_key(title)
        if key in read_keys:
            return True
        if any(title_matches_query(title, r.get("title") or "") for r in read_list):
            return True
        if any(title_matches_query(title, b.get("title") or "") for b in allowed):
            return True
        return False

    # Soft metaphor without markdown: "Martian energy" from Simon's whisper note.
    if re.search(r"\bmartian\s+energy\b", lower) and not _is_logged_or_allowed("The Martian"):
        return (
            "I don't have *The Martian* on your finished-read list — phrases like "
            "\"Martian energy\" in a friend's note are just vibe metaphors. "
            "I can connect the pick to books you've actually logged."
        )

    if not has_evidence_language:
        return None

    for raw in extract_mentioned_titles(reply):
        title = raw.strip()
        if len(title) < 4:
            continue
        key = normalize_title_key(title)
        if _is_logged_or_allowed(title):
            continue
        # Ignore short fragments that are not real titles
        if len(key.split()) < 2 and len(key) < 12:
            continue
        return (
            f"I don't have *{title}* on your finished-read list, so I shouldn't treat it as "
            "something you've already read (including soft comparisons like "
            "\"like {title}\"). Ask about a pick using books you've logged, "
            "or say *list my read books* if something is missing."
        )
    return None


def discuss_reply_cites_want_as_finished(
    reply: str,
    want_list: list[dict[str, Any]],
    read_list: list[dict[str, Any]],
) -> str | None:
    """Detect when discuss treats a TBR title as a finished read."""
    if not want_list or not reply.strip():
        return None
    from app.list_match_utils import normalize_title_key, title_matches_query

    read_keys = {normalize_title_key(r.get("title") or "") for r in read_list if r.get("title")}
    lower = reply.lower()
    past_cues = (
        "did for you",
        "you enjoyed",
        "you read",
        "you finished",
        "you loved",
        "tore through",
        "as you did with",
        "like you did with",
    )
    for row in want_list:
        title = (row.get("title") or "").strip()
        if not title or len(title) < 4:
            continue
        if normalize_title_key(title) in read_keys:
            continue
        if not title_matches_query(title, reply) and title.lower() not in lower:
            continue
        if any(cue in lower for cue in past_cues):
            return (
                f"*{title}* is still on your want list — I don't have it logged as a finished read. "
                "I can explain why it's saved, or connect it to books you've actually finished."
            )
    return None


def apply_discuss_guard(
    reply: str,
    allowed_books: list[dict[str, Any]],
    *,
    read_list: list[dict[str, Any]] | None = None,
    want_list: list[dict[str, Any]] | None = None,
    user_msg: str = "",
    discuss_intent: str = "",
) -> tuple[str, bool]:
    """Replace reply when discuss invented titles or behaved like a rec list."""
    read_list = read_list or []
    want_list = want_list or []

    from app.list_match_utils import title_matches_query
    from app.memory_retrieve import looks_like_memory_discuss_query

    if discuss_intent in ("memory_query", "compare_backlog", "friend_rec_query"):
        return reply, False

    from app.discuss_utils import looks_like_justify_prior_pick

    skip_read_guard = discuss_intent == "justify_prior" or looks_like_justify_prior_pick(
        user_msg
    ) or looks_like_memory_discuss_query(user_msg)
    skip_foreign_guard = skip_read_guard
    if user_msg.strip():
        from app.find_book_context import parse_discuss_pick_ordinal
        from app.discuss_utils import (
            looks_like_discuss_pick_question,
            refers_to_prior_recommendation,
        )

        if parse_discuss_pick_ordinal(user_msg):
            skip_read_guard = True
            skip_foreign_guard = True
        elif looks_like_discuss_pick_question(user_msg):
            skip_read_guard = True
            skip_foreign_guard = True
        elif refers_to_prior_recommendation(user_msg):
            skip_read_guard = True
            skip_foreign_guard = True
        elif re.search(r"\btell me more\b", user_msg, re.I) and parse_discuss_pick_ordinal(
            user_msg
        ):
            skip_read_guard = True
            skip_foreign_guard = True
    if not skip_foreign_guard and user_msg.strip():
        from app.discuss_utils import (
            extract_named_book_for_search,
            extract_saved_book_from_memory_query,
            looks_like_list_book_discuss,
        )

        if looks_like_list_book_discuss(user_msg) and (
            extract_named_book_for_search(user_msg)
            or extract_saved_book_from_memory_query(user_msg)
        ):
            skip_foreign_guard = True
            skip_read_guard = True

    if not skip_read_guard and allowed_books and user_msg.strip():
        for book in allowed_books:
            title = (book.get("title") or "").strip()
            if not title:
                continue
            if title_matches_query(user_msg, title) or title.lower() in user_msg.lower():
                skip_read_guard = True
                skip_foreign_guard = True
                break

    if discuss_reply_looks_like_rec_list(reply):
        return (
            "Sounds like you want fresh picks — tell me what you're in the mood for "
            "(e.g. *recommend books about survival and moral choices*) and I'll search "
            "the catalog for unread titles.",
            True,
        )

    want_as_read = discuss_reply_cites_want_as_finished(reply, want_list, read_list)
    if want_as_read:
        return want_as_read, True

    # Always enforce: do not invent finished reads (even on ordinal/justify paths).
    unlogged = discuss_reply_cites_unlogged_as_finished(reply, read_list, allowed_books)
    if unlogged:
        return unlogged, True

    if not skip_read_guard and discuss_reply_recommends_read_books(reply, read_list):
        return (
            "Those are already on your read list — I won't suggest finished books again. "
            "Ask me to *recommend* something new in that vein and I'll search for unread picks.",
            True,
        )

    triggered, foreign = discuss_reply_has_foreign_titles(reply, allowed_books)
    if skip_foreign_guard or not triggered:
        return reply, False
    return DISCUSS_GUARD_REPLY, True
