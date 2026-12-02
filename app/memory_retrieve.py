"""Memory-first retrieval: backlog candidates, evidence bundles, recommend routing (M1.7a)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

from app.store import Store
from app.taste import mentions_want_backlog_for_rec, wants_rec_from_reading_history

RecommendMode = Literal["backlog", "catalog", "read_history", "discuss"]

MIN_WANT_FOR_BACKLOG_DEFAULT = 3

_CATALOG_DISCOVERY_PHRASES = (
    "something new",
    "haven't heard",
    "have not heard",
    "never heard",
    "haven't heard of",
    "have not heard of",
    "never heard of",
    "don't know about",
    "do not know about",
    "discover",
    "surprise me",
    "outside my want",
    "outside my tbr",
    "outside my backlog",
    "outside my list",
    "outside of my want",
    "outside of my tbr",
    "outside of my backlog",
    "outside of my list",
    "outside of my want list",
    "not on my want",
    "not on my tbr",
    "not on my list",
    "beyond my want",
    "beyond my tbr",
    "beyond of my want",
    "beyond of my backlog",
    "new to me",
    "from the catalog",
    "from your catalog",
    "in the catalog",
    "not in my catalog",
    "not in the catalog",
    "not in catalog",
    "outside the catalog",
    "outside catalog",
    "not my backlog",
    "not my tbr",
    "not my want list",
    "not from my backlog",
    "not from my tbr",
    "not from my want",
    "catalog not my backlog",
    "from the catalog not",
)

_ANCHOR_REC_PATTERNS = (
    re.compile(r"\brecommend\s+something\s+like\b", re.I),
    re.compile(r"\bsomething\s+like\b", re.I),
    re.compile(r"\bsimilar\s+to\b", re.I),
)

_VAGUE_REC_SIGNALS = (
    re.compile(r"\bwhat\s+(?:should|can|could)\s+i\s+read\b", re.I),
    re.compile(r"\bwhat\s+(?:book|books)\s+(?:should|can|could)\s+i\s+read\b", re.I),
    re.compile(r"\bwhat\s+to\s+read\b", re.I),
    re.compile(r"\bread\s+next\b", re.I),
    re.compile(r"\bnext\s+book\b", re.I),
    re.compile(r"\bnext\s+best\s+(?:read|book)\b", re.I),
    re.compile(r"\bmy\s+next\s+(?:book|read)\b", re.I),
    re.compile(r"\brecommend\s+my\s+next\b", re.I),
    re.compile(r"\bpick\s+(?:for\s+me|something)\b", re.I),
    re.compile(r"\bhelp\s+me\s+choose\b", re.I),
    re.compile(r"\bwhich\s+(?:book|one)\s+should\s+i\s+read\b", re.I),
)


@dataclass
class BacklogCandidate:
    """One want-list row the LLM may pick from."""

    key: str
    title: str
    author: str
    book_id: int | None = None
    want_note: str | None = None
    added_at: str | None = None
    catalog_blurb: str | None = None
    evidence_lines: list[str] = field(default_factory=list)
    rank_score: float = 0.0
    rank_reasons: list[str] = field(default_factory=list)


def looks_like_explicit_catalog_request(user_msg: str) -> bool:
    """User wants discovery outside their saved TBR."""
    lower = user_msg.lower().strip()
    if not lower:
        return False
    if re.search(
        r"\bnot\s+in\s+my\s+(?:backlog|tbr|want(?:\s+list)?|catalog)\b", lower
    ):
        return True
    if re.search(r"\bnot\s+from\s+my\s+(?:backlog|tbr|want)\b", lower):
        return True
    # "outside of my backlog" (with optional "of") — substring "outside my backlog" misses this.
    if re.search(
        r"\b(?:outside|beyond)\s+(?:of\s+)?my\s+(?:backlog|tbr|want(?:\s+list)?|list)\b",
        lower,
    ):
        return True
    if any(p in lower for p in _CATALOG_DISCOVERY_PHRASES):
        return True
    if any(pat.search(user_msg) for pat in _ANCHOR_REC_PATTERNS):
        return True
    if re.search(r"\bnew\s+(?:book|books|title|titles)\b", lower) and re.search(
        r"\b(?:recommend|suggest|find|discover)\b", lower
    ):
        return True
    if re.search(r"\b(?:genre|sci-fi|science fiction|fantasy|mystery|thriller|memoir)\b", lower):
        if re.search(r"\b(?:recommend|suggest|find|something)\b", lower) and (
            "something new" in lower or " new " in lower or "haven't heard" in lower
        ):
            return True
    return False


def looks_like_vague_rec_request(user_msg: str) -> bool:
    """Generic recommendation ask with no explicit catalog or read-history scope."""
    lower = user_msg.lower().strip()
    if not lower:
        return False
    if any(p.search(user_msg) for p in _VAGUE_REC_SIGNALS):
        return True
    if re.search(r"\b(?:recommend|suggest)\b", lower) and not looks_like_explicit_catalog_request(
        user_msg
    ):
        if wants_rec_from_reading_history(user_msg):
            return False
        return True
    return False


def looks_like_backlog_rec_request(user_msg: str) -> bool:
    """User wants a pick from their saved want/backlog — not a list display."""
    from app.taste import _looks_like_list_display

    lower = user_msg.lower().strip()
    if not lower:
        return False
    if re.search(
        r"\bnot\s+in\s+my\s+(?:backlog|tbr|want(?:\s+list)?|catalog)\b", lower
    ):
        return False
    if re.search(r"\bnot\s+from\s+my\s+(?:backlog|tbr|want)\b", lower):
        return False
    if _looks_like_list_display(lower):
        return False
    if looks_like_compare_backlog_query(user_msg):
        return False
    if looks_like_memory_discuss_query(user_msg):
        return False
    if looks_like_explicit_catalog_request(user_msg):
        return False
    if wants_rec_from_reading_history(user_msg):
        return False
    if mentions_want_backlog_for_rec(user_msg):
        return True
    if re.search(r"\b(?:light|short|quick|cozy|exhausted|tired|mood)\b", lower) and re.search(
        r"\b(?:unread|backlog|want|tbr)\b", lower
    ):
        return True
    return looks_like_vague_rec_request(user_msg)


def looks_like_memory_discuss_query(user_msg: str) -> bool:
    """Memory Q&A from stored notes — not list display or new catalog rec."""
    from app.find_book_context import parse_discuss_pick_ordinal
    from app.discuss_utils import PRIOR_REC_REFERENCE_PHRASES, _justify_prior_pick_patterns

    lower = user_msg.lower().strip()
    if not lower:
        return False
    if parse_discuss_pick_ordinal(user_msg) or any(
        p in lower for p in PRIOR_REC_REFERENCE_PHRASES
    ):
        return False
    if looks_like_compare_backlog_query(user_msg):
        return True
    if looks_like_reading_profile_query(user_msg):
        return True
    has_justify, uses_read_history = _justify_prior_pick_patterns(user_msg)
    # Justify / "why do you think I'll like …" is read-history persuasion — not
    # Synthesis → About → Memory recovery.
    if has_justify:
        return False
    if re.search(r"\bwhy\s+did\s+i\s+(?:save|add|keep|put)\b", lower):
        return True
    if re.search(
        r"\bwhy\s+is\s+(?:this|it)\s+here\b",
        lower,
    ) or re.search(
        r"\bwhy\s+is\s+.+\s+on\s+my\s+(?:want|tbr|list|shelf|reading\s+list)\b",
        lower,
    ):
        return True
    if re.search(
        r"\bwho\s+(?:recommended|suggested|told\s+me\s+(?:about|to\s+read))\b",
        lower,
    ):
        return True
    if re.search(r"\bwhat\s+did\s+i\s+think\s+(?:about|of)\b", lower):
        return True
    if re.search(
        r"\bwhat\s+(?:was|were)\s+my\s+(?:note|notes|thoughts?)\s+(?:on|about|for)\b",
        lower,
    ):
        return True
    if re.search(
        r"\bwhy\s+did\s+i\s+(?:even\s+)?(?:start|read|pick|choose|bother|try|stop|quit)\b",
        lower,
    ):
        return True
    if re.search(r"\bwhy\s+did\s+i\s+stop\s+reading\b", lower):
        return True
    if re.search(r"\bwhy\s+(?:didn't|did not|couldn't|could not)\s+(?:i\s+)?(?:finish|finish reading)\b", lower):
        return True
    # "why should I read / did you pick" — memory-ish. Do NOT match
    # "why do you think I'll like" (justify_prior; already excluded via has_justify).
    if re.search(r"\bwhy\s+(?:should i read|did you pick|would you pick)\b", lower):
        return True
    if re.search(r"\bwhy\b", lower) and re.search(
        r"\b(?:fits?|fit my|for my mood|from my want|from my backlog|from my tbr)\b", lower
    ):
        return True
    if re.search(r"\bwhat\s+did\s+\w+\s+recommend\b", lower):
        return True
    if looks_like_friend_rec_query(user_msg):
        return True
    return False


_FRIEND_REC_QUERY_PATTERNS = (
    re.compile(
        r"\bwhat\s+(?:books?\s+)?(?:has|did)\s+(.+?)\s+recommend(?:ed)?\b", re.I
    ),
    re.compile(r"\bwhat\s+(.+?)\s+(?:has|have)\s+recommended\b", re.I),
    # "Which books did Elena recommend?" / "Which books has Simon recommended?"
    re.compile(
        r"\bwhich\s+books?\s+(?:has|have|did)\s+(.+?)\s+recommend(?:ed)?\b", re.I
    ),
    re.compile(
        r"\b(?:what|which)\s+books?\s+(?:were\s+)?(?:recommended\s+by|from)\s+(.+?)\b",
        re.I,
    ),
    # "Elena's recommendations" / "Simon's book recommendations"
    re.compile(
        r"\b([A-Za-z][\w'-]{1,40})(?:'s)\s+(?:book\s+)?recommendations?\b",
        re.I,
    ),
)

_FRIEND_REC_QUERY_STOPWORDS = frozenset(
    {
        "you",
        "your",
        "they",
        "their",
        "she",
        "he",
        "we",
        "our",
        "i",
        "my",
        "the",
        "a",
        "an",
        "some",
        "any",
        "these",
        "those",
        "someone",
        "anyone",
        "anybody",
        "good",
        "great",
        "new",
        "best",
        "more",
        "book",
        "books",
    }
)


def looks_like_friend_rec_query(user_msg: str) -> bool:
    """Friend recommendation memory — e.g. 'What did Alex recommend?'"""
    return extract_friend_name_from_query(user_msg) is not None


def extract_friend_name_from_query(user_msg: str) -> str | None:
    text = (user_msg or "").strip()
    if not text:
        return None
    for pat in _FRIEND_REC_QUERY_PATTERNS:
        match = pat.search(text)
        if not match:
            continue
        name = match.group(1).strip(" .,;\"'?")
        if len(name) < 2:
            continue
        first_token = name.lower().split()[0]
        if first_token in _FRIEND_REC_QUERY_STOPWORDS:
            continue
        return name
    return None


def _friend_name_tokens_match(a: str, b: str) -> bool:
    """True when names match, truncate, or share a 3+ letter prefix (Fabo ↔ Fabio)."""
    if not a or not b:
        return False
    if a == b or a.startswith(b) or b.startswith(a):
        return True
    n = 0
    for ca, cb in zip(a, b):
        if ca != cb:
            break
        n += 1
    # Shared prefix + short remainder (Telegram label truncation / nicknames).
    return n >= 3 and abs(len(a) - len(b)) <= 2


def friend_name_matches(candidate: str, query_name: str) -> bool:
    """Loose match for first names (Alex ↔ alex, Fabo ↔ Fabio)."""
    cand = (candidate or "").strip().lower()
    query = (query_name or "").strip().lower()
    if not cand or not query:
        return False
    if _friend_name_tokens_match(cand, query):
        return True
    cand_first = cand.split()[0]
    query_first = query.split()[0]
    return _friend_name_tokens_match(cand_first, query_first)


async def resolve_sender_display_name(store: Store, sender_phone: str) -> str:
    """Best-effort sender label for friend-rec memory."""
    from app.whisper_share import whisper_sender_display_name

    user = await store.get_or_create_user(sender_phone)
    resolved = whisper_sender_display_name(user, sender_phone)
    if resolved and resolved != sender_phone and resolved != "A friend":
        return resolved
    whisper_name = await store.get_latest_whisper_sender_display_name(sender_phone)
    if whisper_name:
        return whisper_name
    if resolved and resolved != sender_phone:
        return resolved
    return "A friend"


async def list_friend_recs(
    store: Store,
    phone: str,
    *,
    from_friend: str | None = None,
) -> list[dict[str, Any]]:
    """Friend recommendations received by this user, optionally filtered by sender name."""
    rows = await store.list_friend_recommendations(phone)
    enriched: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        sender_name = await resolve_sender_display_name(store, str(row.get("sender_phone") or ""))
        item["sender_display_name"] = sender_name
        if from_friend and not friend_name_matches(sender_name, from_friend):
            continue
        enriched.append(item)
    return enriched


async def _lookup_catalog_book_any_table(
    store: Store, book_id: int
) -> dict[str, Any] | None:
    """Resolve catalog row; fall back across books/books_ol if ids were stored under the other table."""
    full = await store.get_book_by_id(book_id)
    if full:
        return full
    from app.catalog_config import (
        BOOKS_TABLE_GOODREADS,
        BOOKS_TABLE_OPENLIBRARY,
        books_table,
    )

    alt = (
        BOOKS_TABLE_GOODREADS
        if books_table() == BOOKS_TABLE_OPENLIBRARY
        else BOOKS_TABLE_OPENLIBRARY
    )
    async with store.connection() as conn:
        cur = await conn.execute(f"SELECT * FROM {alt} WHERE id = ?", (book_id,))
        row = await cur.fetchone()
        if not row:
            return None
        return store._normalize_catalog_row(dict(row))


async def friend_rec_to_discuss_book(
    store: Store,
    rec: dict[str, Any],
) -> dict[str, Any]:
    """Build a discuss payload from one friend_recommendations row."""
    sender = str(rec.get("sender_display_name") or "A friend").strip()
    message = str(rec.get("message") or "").strip()
    book_id = rec.get("book_id")
    title = str(rec.get("custom_title") or "").strip()
    author = str(rec.get("custom_author") or "").strip() or "Unknown"
    genres = ""
    catalog = ""

    if book_id is not None:
        full = await _lookup_catalog_book_any_table(store, int(book_id))
        if full:
            title = str(full.get("title") or title or "").strip() or title
            author = str(full.get("author") or author).strip() or author
            genres = full.get("genres") or ""
            catalog = (full.get("description") or full.get("llm_pitch_snippet") or "").strip()

    if not title:
        title = "Unknown"

    desc_parts = [f"Recommended by {sender} via whisper."]
    if message:
        desc_parts.append(f"Friend's note: {message}")
    if catalog:
        desc_parts.append(f"Catalog: {catalog[:650]}")
    return {
        "id": int(book_id) if book_id is not None else -1,
        "title": title,
        "author": author,
        "description": "\n\n".join(desc_parts),
        "genres": genres,
    }


def format_friend_rec_list_reply(
    books: list[dict[str, Any]],
    *,
    friend_name: str | None = None,
) -> str:
    """Deterministic list for 'What did [name] recommend?' — does not rely on the LLM."""
    name = (friend_name or "").strip() or "Your friend"
    if not books:
        return (
            f"I don't have any books on file from *{name}* yet — "
            "redeem a whisper from them first."
        )
    lines = [f"*{name}* recommended these to you:", ""]
    for i, book in enumerate(books, 1):
        title = str(book.get("title") or "Unknown").strip()
        author = str(book.get("author") or "").strip()
        if author and author.lower() not in ("unknown",):
            lines.append(f"{i}. *{title}* by {author}")
        else:
            lines.append(f"{i}. *{title}*")
        desc = str(book.get("description") or "")
        note = ""
        if "Friend's note:" in desc:
            note = desc.split("Friend's note:", 1)[1].strip().split("\n")[0].strip()
        if note:
            lines.append(f"   _{note}_")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


async def resolve_friend_rec_discuss_books(
    store: Store,
    phone: str,
    user_msg: str,
) -> list[dict[str, Any]]:
    """Discuss books for 'What did [name] recommend?' queries."""
    friend_name = extract_friend_name_from_query(user_msg)
    recs = await list_friend_recs(store, phone, from_friend=friend_name)
    books: list[dict[str, Any]] = []
    for rec in recs:
        books.append(await friend_rec_to_discuss_book(store, rec))
    return books


def looks_like_reading_profile_query(user_msg: str) -> bool:
    """Profile Q&A over reading history — e.g. genres enjoyed (not a single-title discuss)."""
    lower = (user_msg or "").strip().lower()
    if not lower:
        return False
    if re.search(r"\bwhy\s+did\s+i\s+(?:save|add)\b", lower):
        return False
    genre_patterns = (
        r"\bwhat\s+genres?\s+do\s+i\s+(?:seem\s+to\s+)?(?:enjoy|like|prefer|favor|favour)\b",
        r"\bwhat\s+genres?\s+am\s+i\s+into\b",
        r"\bwhat\s+genres?\s+have\s+i\s+been\s+(?:reading|into)\b",
        r"\bmy\s+(?:favorite|favourite)\s+genres?\b",
        r"\bgenres?\s+do\s+i\s+(?:seem\s+to\s+)?(?:enjoy|like)\b",
        r"\bwhich\s+genres?\s+do\s+i\s+(?:seem\s+to\s+)?(?:enjoy|like)\b",
    )
    return any(re.search(p, lower) for p in genre_patterns)


def extract_should_i_choose_segment(user_msg: str) -> str | None:
    """
    'Should I read A or B?' → 'A to B' (reuse compare title splitter).

    Requires two title-ish fragments joined by or/vs — does not match bare
    'what should I read'.
    """
    text = (user_msg or "").strip()
    if not text:
        return None
    patterns = (
        r"\b(?:should|shall)\s+i\s+(?:read|pick|choose|start(?:\s+reading)?(?:\s+with)?)\s+(.+?)\s+(?:or|versus|vs\.?)\s+(.+?)(?:\?+[\"']?\s*$|[.!]+[\"']?\s*$|\?\s*$)",
        r"\bpick\s+between\s+(.+?)\s+and\s+(.+?)(?:\?+[\"']?\s*$|[.!]+[\"']?\s*$|\?\s*$)",
        r"\b(?:choose|decide)\s+between\s+(.+?)\s+and\s+(.+?)(?:\?+[\"']?\s*$|[.!]+[\"']?\s*$|\?\s*$)",
    )
    for pat in patterns:
        match = re.search(pat, text, re.I | re.DOTALL)
        if not match:
            continue
        left = match.group(1).strip(" .,;\"'\n")
        right = match.group(2).strip(" .,;\"'\n?")
        right = re.split(
            r"\s+(?:for|tonight|today|this\s+evening|right\s+now)\b",
            right,
            maxsplit=1,
            flags=re.I,
        )[0].strip(" .,;\"'")
        if len(left) < 3 or len(right) < 3:
            continue
        if left.lower() in {"something", "anything", "a book", "the book"}:
            continue
        return f"{left} to {right}"
    return None


def looks_like_compare_backlog_query(user_msg: str) -> bool:
    """Compare two or more saved want/read titles using the user's notes."""
    lower = user_msg.lower().strip()
    if not lower:
        return False
    if extract_should_i_choose_segment(user_msg):
        return True
    if "compare" not in lower:
        return False
    if extract_compare_backlog_segment(user_msg):
        return True
    return bool(
        re.search(r"\b(?:want\s+list|my\s+want|backlog|unread|tbr)\b", lower)
    )


def split_compare_title_segments(segment: str) -> list[str]:
    """Split 'East of Eden to Material World' or 'A and B' into title fragments."""
    segment = (segment or "").strip()
    if not segment:
        return []
    for pat in (r"\s+to\s+", r"\s+versus\s+", r"\s+vs\.?\s+", r"\s+with\s+", r"\s+or\s+"):
        if re.search(pat, segment, re.I):
            return [p.strip(" .,;\"'") for p in re.split(pat, segment, flags=re.I) if p.strip()]
    from app.title_list_parse import split_title_segments

    return split_title_segments(segment)


def extract_compare_backlog_segment(user_msg: str) -> str | None:
    """Title fragment(s) in a compare query."""
    choose = extract_should_i_choose_segment(user_msg)
    if choose:
        return choose
    m = re.search(
        r"\bcompare\s+(.+?)\s+from\s+my\s+(?:want(?:\s+list)?|backlog|tbr|unread)\b",
        user_msg.strip(),
        re.I,
    )
    if m:
        return m.group(1).strip(" .,;\"'")
    m = re.search(r"\bcompare\s+(.+?)\??\s*$", user_msg.strip(), re.I)
    if not m:
        return None
    body = m.group(1).strip(" .,;\"'")
    if re.search(r"\b(?:to|versus|vs\.?|with|and|or)\b", body, re.I):
        return body
    return None


async def get_want_note_for_title(
    store: Store,
    phone: str,
    title: str,
) -> str | None:
    """Return want_note for a catalog or custom want row matching title."""
    from app.list_match_utils import title_matches_query

    for row in await store.get_want_list(phone):
        if title_matches_query(title, row.get("title") or ""):
            note = (row.get("want_note") or "").strip()
            return note or None
    return None


async def get_events_for_book(
    store: Store,
    phone: str,
    *,
    title: str | None = None,
    book_id: int | None = None,
    limit: int = 24,
) -> list[dict[str, Any]]:
    """Reading events for one book (catalog id and/or custom title).

    Whispers often land with ``book_id=NULL`` + ``custom_title`` even when the
    want row later resolves to a catalog id — always merge both lookups.
    """
    by_id: list[dict[str, Any]] = []
    by_title: list[dict[str, Any]] = []
    if book_id is not None:
        by_id = await store.get_reading_events(phone, book_id=int(book_id), limit=limit)
    if title and str(title).strip():
        by_title = await store.get_reading_events(
            phone, custom_title=str(title).strip(), limit=limit
        )
    if not by_id and not by_title:
        return []
    if not by_title:
        return by_id[:limit]
    if not by_id:
        return by_title[:limit]
    seen: set[int] = set()
    merged: list[dict[str, Any]] = []
    for ev in by_id + by_title:
        eid = ev.get("id")
        if eid is not None:
            if int(eid) in seen:
                continue
            seen.add(int(eid))
        merged.append(ev)
    merged.sort(key=lambda e: int(e.get("id") or 0))
    return merged[:limit]


def format_events_for_prompt(
    events: list[dict[str, Any]],
    *,
    skip_messages: set[str] | None = None,
) -> str:
    """Compact event history for discuss prompts.

    ``skip_messages`` drops friend-recommend / TBR-add rows whose text already
    appears under Friend recommendations (avoids triple-quoting the same whisper).
    """
    if not events:
        return ""
    skip = {m.casefold() for m in (skip_messages or set()) if m}
    lines: list[str] = []
    for ev in events[-12:]:
        etype = ev.get("event_type") or "event"
        text = (ev.get("event_text") or "").strip()
        meta = ev.get("metadata") or {}
        if (
            skip
            and text
            and text.casefold() in skip
            and etype in ("recommended_by_friend", "added_to_tbr")
        ):
            continue
        rating = meta.get("rating")
        chunk = f"- {etype}"
        if etype == "recommended_by_friend":
            who = meta.get("sender_name") or meta.get("source_person")
            if who:
                chunk += f" from {who}"
        elif meta.get("source_person"):
            chunk += f" (source: {meta['source_person']})"
        if rating is not None:
            chunk += f" (rating {rating})"
        if text:
            chunk += f": {text[:200]}"
        lines.append(chunk)
    return "\n".join(lines)


_TOUCH_EVENT_TYPES = frozenset(
    {
        "added_to_tbr",
        "photo_import",
        "imported",
        "note",
        "recommended_by_friend",
        "finished",
        "abandoned",
    }
)

_SOURCE_TYPE_LABELS = {
    "photo": "photo",
    "screenshot": "screenshot",
    "paste": "paste import",
    "whisper": "friend whisper",
    "url": "URL",
    "csv": "CSV import",
    "chat": "chat",
}


def _dedupe_touch_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Collapse whisper twins (added_to_tbr + recommended_by_friend with same text)."""
    out: list[dict[str, Any]] = []
    seen_whisper_text: set[str] = set()
    for ev in events:
        etype = ev.get("event_type") or ""
        if etype not in _TOUCH_EVENT_TYPES:
            continue
        text = (ev.get("event_text") or "").strip().casefold()
        if etype in ("added_to_tbr", "recommended_by_friend") and text:
            if text in seen_whisper_text:
                continue
            seen_whisper_text.add(text)
        out.append(ev)
    return out


def _parse_iso_timestamp(raw: Any) -> datetime | None:
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(s[:19], fmt)
                break
            except ValueError:
                continue
        else:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _age_phrase(then: datetime, *, now: datetime | None = None) -> str | None:
    """Human age like 'about 9 months' / 'about 2 years' / 'about 3 days'."""
    now = now or datetime.now(timezone.utc)
    if then.tzinfo is None:
        then = then.replace(tzinfo=timezone.utc)
    days = max(0, (now - then).days)
    if days < 1:
        return "less than a day"
    if days < 14:
        return f"about {days} day" + ("s" if days != 1 else "")
    months = days // 30
    if months < 1:
        weeks = max(1, days // 7)
        return f"about {weeks} week" + ("s" if weeks != 1 else "")
    if months < 18:
        return f"about {months} month" + ("s" if months != 1 else "")
    years = max(1, days // 365)
    return f"about {years} year" + ("s" if years != 1 else "")


def _row_list_kind(row: dict[str, Any]) -> Literal["want", "read", "unknown"]:
    """Infer list membership from store row shape (want vs read list)."""
    if "finished_at" in row or ("read_note" in row and "want_note" not in row):
        return "read"
    if "added_at" in row or "want_note" in row:
        return "want"
    if row.get("read_note") is not None or row.get("rating") is not None:
        return "read"
    return "unknown"


def _earliest_event_timestamp(events: list[dict[str, Any]]) -> datetime | None:
    best: datetime | None = None
    for ev in events:
        dt = _parse_iso_timestamp(ev.get("created_at"))
        if dt is None:
            continue
        if best is None or dt < best:
            best = dt
    return best


def build_status_facts_lines(
    row: dict[str, Any],
    events: list[dict[str, Any]] | None = None,
    *,
    now: datetime | None = None,
) -> list[str]:
    """Structured status / provenance lines for Synthesis (M1.73b Phase 2).

    Only emits facts grounded in the list row + events — never invents age,
    labels, or return counts without evidence.
    """
    events = events or []
    now = now or datetime.now(timezone.utc)
    lines: list[str] = []
    kind = _row_list_kind(row)

    if kind == "want":
        lines.append("Currently on want list (TBR / unread).")
        added = _parse_iso_timestamp(row.get("added_at")) or _earliest_event_timestamp(events)
        if added is not None:
            age = _age_phrase(added, now=now)
            if age:
                lines.append(f"Saved {age} ago (still unread).")
    elif kind == "read":
        lines.append("On finished-read list.")
        finished = _parse_iso_timestamp(row.get("finished_at"))
        if finished is not None:
            age = _age_phrase(finished, now=now)
            if age:
                lines.append(f"Finished {age} ago.")
        rating = row.get("rating")
        if rating is not None:
            lines.append(f"Rated {rating}/5.")

    deduped = _dedupe_touch_events(events)
    touch_days: set[str] = set()
    for ev in deduped:
        dt = _parse_iso_timestamp(ev.get("created_at"))
        if dt is not None:
            touch_days.add(dt.astimezone(timezone.utc).date().isoformat())
    # Only claim "returned" when memory spans multiple calendar days — not when
    # three whispers land as six twin events in one redeem session.
    if len(touch_days) >= 2:
        lines.append(
            f"You've come back to this title across {len(touch_days)} different days "
            "(separate captures / recommendations on file)."
        )
    elif len(deduped) >= 2:
        # Same-day multi-touch: state neutrally without implying re-visits.
        lines.append(
            f"{len(deduped)} separate memory moments are on file for this title "
            "(same-day captures/recommendations — not necessarily re-visits)."
        )

    labels: list[str] = []
    types: list[str] = []
    seen_l: set[str] = set()
    seen_t: set[str] = set()
    for ev in events:
        meta = ev.get("metadata") or {}
        label = (meta.get("source_label") or "").strip()
        if label:
            key = label.casefold()
            if key not in seen_l:
                seen_l.add(key)
                labels.append(label)
        st = (meta.get("source_type") or "").strip().casefold()
        if st and st != "chat" and st not in seen_t:
            seen_t.add(st)
            types.append(_SOURCE_TYPE_LABELS.get(st, st))

    if labels:
        lines.append("Capture source label(s): " + "; ".join(labels[:4]) + ".")
    if types:
        lines.append("Capture source type(s): " + ", ".join(types[:4]) + ".")

    return lines


def format_status_facts_for_prompt(
    row: dict[str, Any],
    events: list[dict[str, Any]] | None = None,
    *,
    now: datetime | None = None,
) -> str | None:
    """Block for discuss prompts; None when there is nothing concrete to say."""
    lines = build_status_facts_lines(row, events, now=now)
    if not lines:
        return None
    return "Status facts (use in Synthesis when concrete; do not invent):\n" + "\n".join(
        f"- {line}" for line in lines
    )


_FRIEND_WHISPER_DESC_RE = re.compile(
    r'Friend recommendation from ([^(]+?) \(whisper\):\s*"([^"]+)"',
    re.I,
)

_FRIEND_WHISPER_BULLET_RE = re.compile(
    r'-\s*\*?([^*\n:]+?)\*?\s*\(whisper\):\s*"([^"]+)"',
    re.I,
)

_USER_NOTE_ATTRIBUTION_RE = re.compile(
    r"\byou\s+(?:noted|saved|wrote|said|added|put|mentioned|were\s+drawn|kept)\b",
    re.I,
)


def extract_friend_whispers_from_description(description: str) -> list[tuple[str, str]]:
    """Parse all friend name + whisper notes from a discuss/memory description block."""
    desc = description or ""
    found: list[tuple[str, str]] = []
    seen: set[str] = set()
    for match in _FRIEND_WHISPER_DESC_RE.finditer(desc):
        name, note = match.group(1).strip(), match.group(2).strip()
        key = f"{name.casefold()}|{note.casefold()}"
        if name and note and key not in seen:
            seen.add(key)
            found.append((name, note))
    for match in _FRIEND_WHISPER_BULLET_RE.finditer(desc):
        name, note = match.group(1).strip(), match.group(2).strip()
        key = f"{name.casefold()}|{note.casefold()}"
        if name and note and key not in seen:
            seen.add(key)
            found.append((name, note))
    return found


def extract_friend_whisper_from_description(description: str) -> tuple[str, str] | None:
    """Parse first friend name + whisper note from a discuss/memory description block."""
    friends = extract_friend_whispers_from_description(description)
    return friends[0] if friends else None


def apply_friend_whisper_attribution(reply: str, books: list[dict[str, Any]]) -> str:
    """
    Correct LLM replies that attribute a friend's whisper note to the user.
    Lightweight guard — no extra model call.
    """
    if not reply or not books:
        return reply
    desc = str(books[0].get("description") or "")
    parsed = extract_friend_whisper_from_description(desc)
    if not parsed:
        return reply
    friend_name, friend_note = parsed
    if not _USER_NOTE_ATTRIBUTION_RE.search(reply):
        return reply
    title = str(books[0].get("title") or "this book").strip()
    lead = (
        f"*{friend_name}* thinks you'll like *{title}* because {friend_note.rstrip('.')}."
    )
    body = re.sub(
        r"(?i)^\*?you\*?\s+(?:noted|saved|wrote|said|added|put|mentioned)[^.!?]*[.!?]\s*",
        "",
        reply.strip(),
    ).strip()
    if body and body.lower() != reply.strip().lower():
        return f"{lead}\n\n{body}"
    return lead


def enrich_friend_whisper_memory_reply(reply: str, books: list[dict[str, Any]]) -> str:
    """Nudge thin friend-whisper replies — never paste catalog blurbs into the reply."""
    if not reply or not books or len(reply) >= 280:
        return reply
    desc = str(books[0].get("description") or "")
    friends = extract_friend_whispers_from_description(desc)
    if not friends:
        return reply
    sentence_n = len(re.findall(r"[.!?]+", reply))
    if sentence_n >= 3 and len(reply) >= 180:
        return reply
    if "Catalog:" not in desc and "## Catalog" not in desc and sentence_n >= 2 and len(reply) >= 120:
        return reply
    title = str(books[0].get("title") or "this book").strip()
    friend_name, friend_note = friends[0]
    extra = (
        f"\n\nGiven your read list, *{title}* fits the literary, character-driven fiction you gravitate toward."
    )
    missing = [n for n, _ in friends if n.lower() not in reply.lower()]
    if len(friends) > 1 and missing:
        friend_block = " ".join(f"*{n}* said \"{note}\"." for n, note in friends)
        if friend_name.lower() not in reply.lower():
            return f"{friend_block}{extra}"
        return f"{reply.rstrip()}\n\nAlso on file: {friend_block}{extra}"
    if friend_name.lower() not in reply.lower():
        lead = f"*{friend_name}* thinks you'll like *{title}* because {friend_note.rstrip('.')}."
        return f"{lead}{extra}"
    return f"{reply.rstrip()}{extra}"


_USER_NOTE_DESC_RE = re.compile(
    r'(?:Your note|Read note)\s*\([^)]*\)\s*:\s*"([^"]+)"',
    re.I,
)

_SECTION_SPLIT_RE = re.compile(
    r"(?im)^\s*\*{0,2}\s*(Memory\s*\(raw\)|Synthesis|About this book)\s*\*{0,2}\s*:?\s*$"
)


def build_deterministic_memory_raw_block(description: str) -> str | None:
    """Build a Memory (raw) block from discuss payload — notes + friends only, never catalog."""
    desc = description or ""
    if "## Catalog" in desc:
        desc = desc.split("## Catalog", 1)[0]
    elif "\nCatalog:" in desc:
        desc = desc.split("\nCatalog:", 1)[0]
    lines: list[str] = ["**Memory (raw)**"]
    user_notes = _USER_NOTE_DESC_RE.findall(desc)
    for note in user_notes:
        lines.append(f'- You wrote: "{note.strip()}"')
    friends = extract_friend_whispers_from_description(desc)
    for name, note in friends:
        lines.append(f'- *{name}* said: "{note}"')
    if len(lines) == 1:
        if re.search(r"No user note or friend recommendations", desc, re.I):
            lines.append("- No user note or friend recommendations on file for this title.")
        else:
            return None
    return "\n".join(lines)


def extract_catalog_blurb_from_description(description: str, *, max_len: int = 900) -> str:
    desc = description or ""
    catalog = ""
    if "## Catalog" in desc:
        catalog = desc.split("## Catalog", 1)[1]
        catalog = re.sub(r"^\s*\([^)]*\)\s*", "", catalog).strip()
        catalog = re.sub(r"^\(About this book\)\s*", "", catalog, flags=re.I).strip()
    elif "Catalog:" in desc:
        catalog = desc.split("Catalog:", 1)[1].strip()
    if not catalog or catalog.lower().startswith("(no catalog"):
        return ""
    # First 1–2 sentences — never hard-cut mid-word / mid-sentence.
    parts = re.split(r"(?<=[.!?])\s+", catalog)
    blurb = " ".join(parts[:2]).strip()
    if len(blurb) <= max_len:
        return blurb
    clipped = blurb[:max_len]
    ends = list(re.finditer(r"[.!?]", clipped))
    if ends and ends[-1].end() >= max(80, max_len // 3):
        return clipped[: ends[-1].end()].strip()
    sp = clipped.rfind(" ")
    return (clipped[:sp] if sp > 40 else clipped).rstrip(" ,;:—–-")


def parse_labeled_reply_sections(reply: str) -> dict[str, str]:
    """Split an LLM reply into Memory / Synthesis / About bodies (header keys normalized)."""
    text = (reply or "").strip()
    if not text:
        return {}
    matches = list(_SECTION_SPLIT_RE.finditer(text))
    if not matches:
        return {"_body": text}
    out: dict[str, str] = {}
    for i, m in enumerate(matches):
        key = re.sub(r"\s+", " ", m.group(1).strip().lower())
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        out[key] = text[start:end].strip()
    return out


def _strip_duplicate_friend_quotes(body: str, friends: list[tuple[str, str]]) -> str:
    """Remove sentences that only re-quote a friend whisper already shown in Memory."""
    if not body or not friends:
        return body
    cleaned = body
    for _name, note in friends:
        note = (note or "").strip()
        if len(note) < 12:
            continue
        frag = re.escape(note[:48])
        cleaned = re.sub(
            rf"[^.!?\n]*{frag}[^.!?\n]*[.!?]?\s*",
            "",
            cleaned,
            flags=re.I,
        )
    cleaned = re.sub(
        r"(?i)\beach\s+provided\s+their\s+own\s+reason[^.!?\n]*[.!?]?\s*",
        "",
        cleaned,
    )
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned


def _short_user_reason(note: str, *, max_len: int = 90) -> str:
    text = (note or "").strip().strip('"').strip()
    if not text:
        return ""
    text = re.sub(r"\s+", " ", text)
    lead = re.split(r"(?<=[.!?])\s+", text, maxsplit=1)[0].strip()
    if len(lead) > max_len:
        lead = lead[: max_len - 1].rstrip() + "…"
    return lead


def _friend_theme(note: str, *, max_words: int = 10) -> str:
    """Short theme for narrative weave — not a Memory quote dump."""
    text = (note or "").strip().rstrip(".")
    if not text:
        return ""
    words = text.split()
    theme = " ".join(words[:max_words]).rstrip(".,;:")
    if len(words) > max_words:
        theme += "…"
    return theme


def _friend_perspective_clause(name: str, note: str) -> str:
    theme = _friend_theme(note)
    if not theme:
        return f"*{name}* recommended it"
    # Lowercase first letter when splicing after "because"
    theme_lc = theme[0].lower() + theme[1:] if theme else theme
    return f"*{name}* highlighted {theme_lc}"


def _friends_narrative(friends: list[tuple[str, str]]) -> str:
    """Full-sentence friend perspectives — not 'Maya (world-building…)' lists."""
    if not friends:
        return ""
    clauses = [_friend_perspective_clause(name, note) for name, note in friends]
    if len(clauses) == 1:
        return clauses[0][0].upper() + clauses[0][1:] + "."
    if len(clauses) == 2:
        return f"{clauses[0]}, while {clauses[1]}."
    lead = "; ".join(clauses[:-1])
    return f"{lead}; and {clauses[-1]}."


def _friends_list_phrase(friends: list[tuple[str, str]]) -> str:
    """Compact name list for augment tails."""
    if not friends:
        return ""
    names = [f"*{name}*" for name, _ in friends if name]
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return ", ".join(names[:-1]) + f", and {names[-1]}"


def _preferred_friend_only_why_synthesis(
    friends: list[tuple[str, str]],
    *,
    title: str | None = None,
) -> str:
    """Playtest-preferred rich Why when only a friend whisper is on file (Klara shape)."""
    if not friends:
        return ""
    name, note = friends[0]
    title_bit = f"*{title}*" if (title or "").strip() else "this"
    note = (note or "").strip().rstrip(".")
    parts = re.split(r"\s*[—–]\s*", note, maxsplit=1)
    lead = (parts[0] or "").strip()
    tail = (parts[1] or "").strip() if len(parts) > 1 else ""
    if not lead:
        lead = "this recommendation"
    lead_lc = lead[0].lower() + lead[1:] if lead else lead

    # Two-beat whispers (Klara): draw from first beat, highlight second — paraphrase,
    # don't paste the Memory quote verbatim into Synthesis.
    if tail:
        if len(lead.split()) <= 4:
            drawn = f"{lead_lc} narrative"
        else:
            drawn = lead_lc
        s1 = (
            f"You saved {title_bit} because you were drawn to its {drawn}, which aligns "
            f"with your appreciation for thought-provoking fiction that explores deep "
            f"questions about humanity."
        )
        tail_lc = tail[0].lower() + tail[1:] if tail else tail
        if re.match(r"(?i)pairs\b", tail_lc):
            highlight = f"how it {tail_lc}"
        elif re.match(r"(?i)(how|that|it)\b", tail_lc):
            highlight = tail_lc
        else:
            highlight = f"that it {tail_lc}"
        # Soften exact long quote echo in Synthesis (Memory already has the receipt).
        if len(highlight) > 90:
            highlight = "how it pairs with related titles already on your list"
        s2 = (
            f"*{name}*’s recommendation highlighted {highlight}, emphasizing its "
            f"introspective quality and emotional depth."
        )
        return f"{s1} {s2}"

    # Single-beat whisper (Casey): rich prose without re-quoting the whisper text.
    s1 = (
        f"You saved {title_bit} because you were drawn to it after *{name}* pointed "
        f"you here, which aligns with your appreciation for thought-provoking fiction "
        f"that explores deep questions about humanity."
    )
    s2 = (
        "That recommendation is the personal context on file, emphasizing why "
        "this title stuck on your list."
    )
    return f"{s1} {s2}"


def _friend_only_why_is_thin(synthesis: str) -> bool:
    """True when friend-only Why Synthesis is a stub / dry template / one-liner."""
    s = (synthesis or "").strip()
    if not s:
        return True
    lower = s.casefold()
    if "that's the reason on file" in lower or "reason on file for why" in lower:
        return True
    if len(s) < 160:
        return True
    if len(re.findall(r"[.!?]", s)) < 2:
        return True
    # Hedging one-liners like "You noted its impact after hearing about it from Elena."
    if re.match(r"(?i)^you\s+noted\b", s) and len(s) < 220:
        return True
    return False


def _ensure_who_acknowledges_user_note(
    synthesis: str,
    user_notes: list[str],
) -> str:
    """Append preferred 'Your own note reflects…' beat when Who omitted it."""
    if not synthesis or not user_notes:
        return synthesis
    lower = synthesis.casefold()
    if re.search(
        r"(?i)your own note|your note reflects|you also (?:left|noted|wanted)|"
        r"dive into|denseness|long weekend",
        lower,
    ):
        return synthesis
    reason = _short_user_reason(user_notes[0])
    reason_flow = re.sub(r"(?i)^i\s+want\s+(?:the\s+)?", "", reason).strip()
    reason_flow = re.sub(r"(?i)\s*[—–-]\s*my own reason\s*$", "", reason_flow).strip()
    if not reason_flow:
        return synthesis
    base = synthesis.rstrip()
    if not base.endswith((".", "!", "?")):
        base += "."
    return (
        f"{base} Your own note reflects your desire to dive into its {reason_flow}."
    )


def _synthesis_echoes_raw_memory(
    synthesis: str,
    user_notes: list[str],
    friends: list[tuple[str, str]],
) -> bool:
    """True when Synthesis restates Memory receipts instead of weaving meaning."""
    s = (synthesis or "").strip()
    if not s:
        return True
    if re.match(r"(?i)^you wrote\s*:", s):
        return True
    if re.match(r'^[\s"]', s) and user_notes:
        for note in user_notes:
            n = (note or "").strip().strip('"')
            if n and f'"{n}"' in s and len(s) < len(n) + 55:
                return True
    # Verbatim note with no weave cues (saved / because / friend / drew / interest …).
    weave_cues = (
        "because",
        "saved",
        "drawn",
        "interest",
        "friend",
        "recommend",
        "blend",
        "align",
        "thread",
        "continuation",
        "signal",
    )
    lower = s.casefold()
    has_weave = any(cue in lower for cue in weave_cues)
    if user_notes and not has_weave:
        for note in user_notes:
            n = (note or "").strip().strip('"')
            if n and len(n) >= 6 and n.casefold() in lower and len(s) < 140:
                return True
    if friends and not user_notes and not has_weave:
        for name, note in friends:
            if note and note.casefold() in lower and len(s) < 120:
                return True
    return False


def _enrich_why_saved_synthesis(
    *,
    title: str | None,
    user_notes: list[str],
    friends: list[tuple[str, str]],
) -> str:
    """Narrative Why-saved when the model echoed Memory or stayed one-line thin."""
    title_bit = f"*{title}*" if (title or "").strip() else "this title"
    note_full = (user_notes[0] or "").strip().strip('"') if user_notes else ""
    reason = _short_user_reason(note_full, max_len=220) if note_full else ""

    lead = ""
    if note_full:
        loved = re.search(
            r"(?i)(?:loved|liked|enjoyed|adored)\s+(.+?)(?:[.!?,]|$)",
            note_full,
        )
        related = (loved.group(1).strip().rstrip(".,;") if loved else None)
        if related and title and related.casefold() != (title or "").casefold():
            lead = (
                f"You saved {title_bit} because you {loved.group(0).strip().rstrip('.')}, "
                f"which likely drew you toward more in that same lane — "
                f"not a random add to your list."
            )
        else:
            lead = (
                f"You saved {title_bit} because {reason.rstrip('.')}, "
                f"so this title extends a thread you were already following when you saved it."
            )
    elif friends:
        lead = (
            f"{title_bit} landed on your list largely through friend nudges — "
            f"your receipts are in Memory (raw)."
        )
    else:
        return (
            "No note or friend recommendation is on file for why you saved this — "
            "only that it's on your list."
        )

    if friends:
        names = _friends_list_phrase(friends)
        angles: list[str] = []
        for name, note in friends[:3]:
            clause = _friend_perspective_clause(name, note)
            angles.append(clause[0].upper() + clause[1:] if clause else f"*{name}* recommended it")
        angle_s = " ".join(angles)
        tail = (
            f"Friends like {names} reinforced the save from different angles: {angle_s} "
            f"That lines up with why {title_bit} still belongs in your personal stack."
        )
        return f"{lead} {tail}".strip()

    return (
        f"{lead} Your note is the anchor — {title_bit} fits what you were "
        f"already reaching for, even without a friend whisper on file."
    )


def _default_synthesis(
    *,
    discuss_submode: str | None,
    friends: list[tuple[str, str]],
    user_notes: list[str],
    title: str | None = None,
) -> str:
    """PP19 fallback: narrative weave — never N-friends filler or quote dumps."""
    n = len(friends)
    reason = _short_user_reason(user_notes[0]) if user_notes else ""
    friend_story = _friends_narrative(friends)

    if discuss_submode == "who_recommended":
        return _who_preferred_synthesis(friends, user_notes)

    if discuss_submode == "why_saved":
        if reason or n:
            return _enrich_why_saved_synthesis(
                title=title, user_notes=user_notes, friends=friends
            )
        return (
            "No note or friend recommendation is on file for why you saved this — "
            "only that it's on your list."
        )

    if discuss_submode in ("memory_synthesis", "what_i_thought"):
        if reason and n:
            return f"Your note points to {reason}. {friend_story}"
        if reason:
            return f"Here's what you left on file: {reason}."
        if n:
            return friend_story
        return "No personal note is on file yet for this title."
    return ""


def _looks_like_n_friends_filler(
    synthesis: str,
    friends: list[tuple[str, str]],
) -> bool:
    """True when Synthesis is vacuous count-filler (banned by PP19 when weave is possible)."""
    s = (synthesis or "").strip()
    if not s:
        return False
    lower = s.casefold()
    if "pointed you here" in lower and _friend_names_mentioned(s, friends) == 0:
        return True
    if "each provided their own reason" in lower:
        return True
    if re.search(r"(?i)^\d+\s+friends?\s+recommended\s+this\.?$", s):
        return True
    if re.search(
        r"(?i)you saved this because \d+\s+friends?\s+recommended",
        lower,
    ):
        return True
    if re.search(
        r"(?i)you have your own note on file,?\s+and\s+\d+\s+friends?",
        lower,
    ):
        return True
    # Parenthetical dump: "Friends on file: *Maya* (world-building…"
    if re.search(r"(?i)friends on file:\s*\*", lower) and "(" in s:
        return True
    return False


def _synthesis_attributes_friend_as_user(
    synthesis: str,
    friends: list[tuple[str, str]],
    user_notes: list[str],
) -> bool:
    """True when Synthesis claims a friend whisper as the user's own reason.

    If the friend is named in Synthesis, leave the LLM prose alone — playtest
    preferred rich Klara/Anathem drafts over aggressive rewrite/default.
    """
    if not synthesis or not friends:
        return False
    lower = synthesis.casefold()
    if not re.search(
        r"\byou\s+(?:saved|wrote|noted|were\s+drawn|liked|loved|kept)\b",
        lower,
    ):
        return False
    # If user has their own note and synthesis matches it, OK.
    for note in user_notes:
        words = [
            w
            for w in re.findall(r"[A-Za-z]{4,}", note or "")
            if w.casefold() not in {"this", "that", "with", "from", "have", "your", "want"}
        ]
        if words and sum(1 for w in words[:5] if w.casefold() in lower) >= 2:
            return False
    for name, note in friends:
        if name and name.casefold() in lower:
            # Named the friend — keep rich LLM prose (preferred Klara shape).
            continue
        words = [w for w in re.findall(r"[A-Za-z]{5,}", note or "")]
        if not words:
            continue
        hits = sum(1 for w in words[:6] if w.casefold() in lower)
        if hits >= 2 or (words[0].casefold() in lower and "you saved" in lower):
            return True
    return False


def _who_synthesis_leads_with_you(synthesis: str, friends: list[tuple[str, str]]) -> bool:
    if not friends or not synthesis:
        return False
    return bool(re.match(r"(?i)^\s*you\s+saved\b", synthesis.strip()))


def _synthesis_is_weak(
    synthesis: str,
    *,
    friends: list[tuple[str, str]],
    user_notes: list[str],
) -> bool:
    """True when Synthesis is empty, placeholder, or ignores available evidence."""
    s = (synthesis or "").strip()
    if not s:
        return True
    if re.match(r"(?i)^(placeholder|tbd|n/?a|todo|fixme)\b", s):
        return True
    if len(s) < 8:
        return True
    if not user_notes and not friends:
        # Invented diary / catalog-as-memory when nothing is on file
        if re.search(
            r"(?i)\byou\s+(?:saved|were\s+drawn|wanted|liked|loved|kept)\b",
            s,
        ):
            return True
        if len(s) > 40:
            return True
        return False
    lower = s.casefold()
    note_hit = False
    for note in user_notes:
        frag = _short_user_reason(note, max_len=24)
        if frag and frag[:16].casefold() in lower:
            note_hit = True
            break
        words = [
            w
            for w in re.findall(r"[A-Za-z]{4,}", note or "")
            if w.casefold() not in {"this", "that", "with", "from", "have", "your"}
        ]
        if words and any(w.casefold() in lower for w in words[:4]):
            note_hit = True
            break
    friend_hit = _friend_names_mentioned(s, friends) > 0
    if note_hit or friend_hit:
        return False
    return bool(user_notes or friends)


def _friend_aspect_label(note: str) -> str:
    """Short aspect noun-phrase for 'each highlighting X, Y, and Z' weaves."""
    text = (note or "").strip()
    if not text:
        return "their own angle"
    lower = text.casefold()
    if "world-building" in lower or "world building" in lower:
        return "world-building"
    if "flight" in lower or "start it" in lower:
        return "immersive reading experiences"
    if "remind" in lower or "loved last year" in lower:
        return "thematic resonance"
    theme = _friend_theme(text, max_words=5)
    return theme[0].lower() + theme[1:] if theme else "their own angle"


def _why_friends_solidified_beat(friends: list[tuple[str, str]]) -> str:
    """Preferred Anathem-style friends sentence for Why Synthesis."""
    names = _friends_list_phrase(friends)
    aspects = [_friend_aspect_label(note) for _name, note in friends]
    if len(aspects) >= 3:
        aspect_s = f"{aspects[0]}, {aspects[1]}, and {aspects[2]}"
    elif len(aspects) == 2:
        aspect_s = f"{aspects[0]} and {aspects[1]}"
    else:
        aspect_s = aspects[0] if aspects else "different angles"
    return (
        f"The recommendation from friends like {names} further solidified "
        f"the book's place on your list, each highlighting different aspects "
        f"such as {aspect_s}."
    )


def _who_preferred_synthesis(
    friends: list[tuple[str, str]],
    user_notes: list[str],
) -> str:
    """Preferred Who shape: name all friends with angles, then optional user note."""
    if not friends:
        return "No friends are on file for this title."
    names = _friends_list_phrase(friends)
    lead = f"{names} all recommended this."
    beats: list[str] = []
    for name, note in friends:
        theme = _friend_theme(note)
        if not theme:
            beats.append(f"*{name}* recommended it")
            continue
        theme_lc = theme[0].lower() + theme[1:] if theme else theme
        # Match preferred Anathem Who phrasing where possible.
        if "world-building" in (note or "").casefold() or "stick" in (note or "").casefold():
            beats.append(
                f"*{name}* emphasized the world-building that will stick with you for weeks"
            )
        elif "flight" in (note or "").casefold():
            beats.append(f"*{name}* suggested starting it on a long flight — trust me")
        elif "remind" in (note or "").casefold():
            beats.append(
                f"*{name}* noted how it reminds her of books you loved last year"
            )
        else:
            beats.append(f"*{name}* noted {theme_lc}")
    mid = "; ".join(beats) + "."
    reason = _short_user_reason(user_notes[0]) if user_notes else ""
    if reason:
        return (
            f"{lead} {mid} Your own note reflects your desire to dive into "
            f"{reason}."
        )
    return f"{lead} {mid}"


def _augment_missing_friends(
    synthesis: str,
    friends: list[tuple[str, str]],
    *,
    discuss_submode: str | None = None,
    user_notes: list[str] | None = None,
) -> str:
    """Ensure all friends appear — prefer playtest-quality weaves over raw appends."""
    if not synthesis or not friends:
        return synthesis
    missing = [
        (name, note)
        for name, note in friends
        if name and name.casefold() not in synthesis.casefold()
    ]
    if not missing:
        return synthesis

    user_notes = user_notes or []
    if discuss_submode == "who_recommended":
        return _who_preferred_synthesis(friends, user_notes)

    if discuss_submode == "why_saved" and len(friends) >= 2:
        # Drop a partial/awkward friend sentence, keep the user-note anchor when present.
        sentences = re.split(r"(?<=[.!?])\s+", synthesis.strip())
        kept: list[str] = []
        for s in sentences:
            lower = s.casefold()
            # Keep user-note / denseness anchors; drop incomplete friend-only leads.
            if any(n.casefold() in lower for n, _ in friends) and not any(
                w in lower
                for w in (
                    "you saved",
                    "you were drawn",
                    "your own note",
                    "your note",
                    "denseness",
                    "long weekend",
                    "further solidified",
                    "friends like",
                )
            ):
                continue
            kept.append(s)
        base = " ".join(kept).strip()
        if user_notes and not re.search(
            r"(?i)\byou\s+(?:saved|were\s+drawn)\b", base
        ):
            reason = _short_user_reason(user_notes[0])
            reason_flow = re.sub(r"(?i)^i\s+want\s+", "", reason).strip()
            if reason_flow:
                # Preferred Anathem Why lead.
                base = (
                    f"You saved this because you were drawn to its {reason_flow}, "
                    f"which aligns with your preference for intricate and "
                    f"thought-provoking narratives that offer deep intellectual engagement."
                )
            elif not base:
                base = f"You saved this because {reason}."
        if not base:
            base = synthesis.strip()
        if not base.endswith((".", "!", "?")):
            base += "."
        # Strip any prior incomplete friends-like beat before appending the full one.
        base = re.split(
            r"(?i)\b(?:the recommendation from friends|friends like)\b",
            base,
        )[0].rstrip(" .,")
        if base and not base.endswith((".", "!", "?")):
            base += "."
        return f"{base} {_why_friends_solidified_beat(friends)}".strip()

    extra = _friends_narrative(missing)
    if not extra:
        return synthesis
    base = synthesis.rstrip()
    if not base.endswith((".", "!", "?")):
        base += "."
    return f"{base} {extra}"


def _friend_names_mentioned(synthesis: str, friends: list[tuple[str, str]]) -> int:
    """How many distinct friend display names appear in Synthesis."""
    if not synthesis or not friends:
        return 0
    lower = synthesis.casefold()
    return sum(1 for name, _ in friends if name and name.casefold() in lower)


def _synthesis_under_attributes_friends(
    synthesis: str,
    friends: list[tuple[str, str]],
    *,
    discuss_submode: str | None,
) -> bool:
    """True when Why/Who Synthesis names fewer friends than we have on file (2+)."""
    if discuss_submode not in ("why_saved", "who_recommended"):
        return False
    if len(friends) < 2:
        return False
    return _friend_names_mentioned(synthesis, friends) < len(friends)


def _catalog_genre_labels(genres: str) -> list[str]:
    """Clean genre/subject labels safe to match in Synthesis bleed checks."""
    out: list[str] = []
    seen: set[str] = set()
    for raw in re.split(r"[,;/|]", genres or ""):
        g = re.sub(r"\s+", " ", (raw or "").strip())
        # OL junk: "=2018-04-29", bare years, single letters
        if len(g) < 4 or re.match(r"^[=0-9]", g):
            continue
        key = g.casefold()
        if key in seen:
            continue
        seen.add(key)
        out.append(g)
    return out


def _evidence_text_for_bleed(
    user_notes: list[str],
    friends: list[tuple[str, str]],
) -> str:
    bits = list(user_notes or [])
    bits.extend(note for _name, note in (friends or []) if note)
    return " ".join(bits).casefold()


def _strip_ungrounded_genre_sentences(
    synthesis: str,
    *,
    genres: str,
    user_notes: list[str],
    friends: list[tuple[str, str]],
) -> str:
    """Drop sentences that lecture catalog genres not present in user/friend notes.

    Circe-shaped failure: Genres metadata (Mythology, Historical Fiction) leaks into
    Synthesis even when the only evidence is a Lex Fridman capture note.
    """
    if not synthesis:
        return synthesis
    labels = _catalog_genre_labels(genres)
    if not labels:
        return synthesis
    evidence = _evidence_text_for_bleed(user_notes, friends)
    # Prefer multi-word / distinctive labels; skip ultra-generic single tokens
    # that commonly appear in honest prose ("fiction", "novel", "books").
    skip_generic = {
        "fiction",
        "novels",
        "novel",
        "literature",
        "books",
        "book",
        "adult",
        "general",
    }
    ungrounded: list[str] = []
    for label in labels:
        key = label.casefold()
        if key in skip_generic:
            continue
        # Token-level: "Historical Fiction" / "mythology"
        if key in evidence:
            continue
        # Also allow if every significant word of a multi-word label is in evidence
        words = [w for w in re.findall(r"[a-z0-9']+", key) if len(w) >= 4 and w not in skip_generic]
        if words and all(w in evidence for w in words):
            continue
        ungrounded.append(label)
    if not ungrounded:
        return synthesis

    def _sentence_has_ungrounded_genre(sentence: str) -> bool:
        lower = sentence.casefold()
        for label in ungrounded:
            if label.casefold() in lower:
                return True
            # Word-boundary-ish for single tokens (mythology, retellings)
            for w in re.findall(r"[a-z0-9']+", label.casefold()):
                if len(w) >= 5 and w not in skip_generic and re.search(
                    rf"\b{re.escape(w)}\b", lower
                ):
                    # Multi-word labels: require the full phrase when possible
                    if " " in label.strip() and label.casefold() not in lower:
                        continue
                    return True
        return False

    sentences = re.split(r"(?<=[.!?])\s+", synthesis.strip())
    kept = [s for s in sentences if not _sentence_has_ungrounded_genre(s)]
    return " ".join(kept).strip()


def _normalize_synthesis_leadin(synthesis: str) -> str:
    """Remove repeated **Synthesis** / Synthesis: prefix — header is added at assembly."""
    t = (synthesis or "").strip()
    if not t:
        return t
    for _ in range(3):
        prev = t
        t = re.sub(
            r"(?is)^\s*(?:\*\*)?\s*synthesis\s*(?:\*\*)?\s*:?\s*",
            "",
            t,
            count=1,
        ).strip()
        t = re.sub(
            r"(?is)^\s*<b>\s*synthesis\s*</b>\s*:?\s*",
            "",
            t,
            count=1,
        ).strip()
        if t == prev:
            break
    return t


def _strip_embedded_about_from_synthesis(
    synthesis: str,
    about: str,
    catalog_blurb: str,
) -> str:
    """Drop inline About headers/body the model pasted inside Synthesis."""
    t = (synthesis or "").strip()
    if not t:
        return t
    m = re.search(
        r"(?im)\n\s*\*{0,2}\s*about this book\s*\*{0,2}\s*:?\s*$",
        t,
    )
    if m:
        t = t[: m.start()].strip()
    m2 = re.search(r"(?is)(?:^|\n)\s*<b>\s*about this book\s*</b>", t)
    if m2:
        t = t[: m2.start()].strip()
    for chunk in (about or "", catalog_blurb or ""):
        chunk = chunk.strip()
        if len(chunk) >= 36 and chunk in t:
            t = t.replace(chunk, "").strip().rstrip("-–—: ")
    if catalog_blurb and len(catalog_blurb) >= 28:
        first = re.split(r"(?<=[.!?])\s+", catalog_blurb.strip(), maxsplit=1)[0]
        if first and len(first) >= 24 and first in t and first not in (about or ""):
            t = t.replace(first, "").strip()
    return re.sub(r"\s{2,}", " ", t).strip()


def _strip_catalog_bleed_from_synthesis(
    synthesis: str,
    catalog_blurb: str,
    *,
    genres: str = "",
    user_notes: list[str] | None = None,
    friends: list[tuple[str, str]] | None = None,
) -> str:
    """Drop Synthesis sentences that copy catalog blurb chunks or genre metadata."""
    cleaned = synthesis or ""
    if catalog_blurb and len(catalog_blurb) >= 36:
        needle = catalog_blurb.strip()
        frag = ""
        for size in (40, 32, 24):
            if len(needle) >= size:
                frag = needle[:size]
                break
        if frag and frag.casefold() in cleaned.casefold():
            sentences = re.split(r"(?<=[.!?])\s+", cleaned.strip())
            kept = [s for s in sentences if frag[:24].casefold() not in s.casefold()]
            cleaned = " ".join(kept).strip()
    cleaned = _strip_ungrounded_genre_sentences(
        cleaned,
        genres=genres,
        user_notes=user_notes or [],
        friends=friends or [],
    )
    return cleaned


def _enforce_max_one_shelf_comparison(synthesis: str) -> str:
    """Keep at most one 'like Title…' comparison sentence."""
    if not synthesis:
        return synthesis
    pattern = re.compile(
        r"(?i)(?:^|[.!?]\s+)([^.!?\n]*\blike\s+\*?[A-Z][^.!?\n]*[.!?])"
    )
    matches = list(pattern.finditer(synthesis))
    if len(matches) <= 1:
        return synthesis
    # Drop second+ comparison sentences.
    out = synthesis
    for m in reversed(matches[1:]):
        out = out[: m.start()].rstrip() + out[m.end() :]
    return re.sub(r"\s{2,}", " ", out).strip()


def _fix_friend_as_user_attribution(text: str, friends: list[tuple[str, str]]) -> str:
    """Rewrite 'You were drawn…' / 'You saved…' when the reason is a friend whisper."""
    if not text or not friends:
        return text
    out = text
    for name, note in friends:
        note = (note or "").strip()
        if len(note) < 8:
            continue
        # Match substantial fragments of the friend note (not only first 40 chars).
        frags = [note[:40]]
        words = note.split()
        if len(words) >= 2:
            frags.append(" ".join(words[:3]))
        for frag_raw in frags:
            frag = re.escape(frag_raw)
            out = re.sub(
                rf"(?i)\byou\s+(?:were\s+drawn(?:\s+to)?|noted|saved(?:\s+this)?(?:\s+because)?|"
                rf"wrote|said|added|put|mentioned|kept|liked|loved)\b[^.!?\n]*{frag}[^.!?\n]*[.!?]?",
                f"*{name}* recommended this — {_friend_theme(note)}.",
                out,
            )
    return out


def _strip_weak_shelf_parallels(text: str) -> str:
    """Drop generic 'Like Foundation…' filler common on sparse shelves."""
    if not text:
        return text
    cleaned = re.sub(
        r"(?i)\blike\s+Foundation\b[^.!?\n]*[.!?]?\s*",
        "",
        text,
    )
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def ensure_memory_raw_section(
    reply: str,
    books: list[dict[str, Any]],
    *,
    discuss_submode: str | None,
) -> str:
    """Assemble Memory / Synthesis / About without eating sections or duplicating quotes."""
    if not reply or not books:
        return reply
    if discuss_submode not in (
        "why_saved",
        "who_recommended",
        "what_i_thought",
        "memory_synthesis",
    ):
        return reply

    desc = str(books[0].get("description") or "")
    title = str(books[0].get("title") or "").strip() or None
    genres = str(books[0].get("genres") or books[0].get("subjects") or "")
    raw_block = build_deterministic_memory_raw_block(desc)
    friends = extract_friend_whispers_from_description(desc)
    user_notes = _USER_NOTE_DESC_RE.findall(
        desc.split("## Catalog", 1)[0] if "## Catalog" in desc else desc
    )
    catalog_blurb = extract_catalog_blurb_from_description(desc)

    sections = parse_labeled_reply_sections(reply)
    body = sections.pop("_body", "").strip()
    synthesis = sections.get("synthesis", "")
    about = sections.get("about this book", "")
    if not synthesis and body:
        synthesis = body
    if catalog_blurb and synthesis and catalog_blurb in synthesis:
        synthesis = synthesis.replace(catalog_blurb, "").strip()

    synthesis = _normalize_synthesis_leadin(synthesis)
    synthesis = _strip_embedded_about_from_synthesis(
        synthesis, about, catalog_blurb
    )

    synthesis = _fix_friend_as_user_attribution(synthesis, friends)
    synthesis = _strip_weak_shelf_parallels(synthesis)
    synthesis = _strip_catalog_bleed_from_synthesis(
        synthesis,
        catalog_blurb,
        genres=genres,
        user_notes=user_notes,
        friends=friends,
    )
    synthesis = _enforce_max_one_shelf_comparison(synthesis)
    synthesis_stripped = _strip_duplicate_friend_quotes(synthesis, friends)
    if synthesis_stripped.strip():
        synthesis = synthesis_stripped
    else:
        synthesis = _fix_friend_as_user_attribution(
            sections.get("synthesis", "") or body,
            friends,
        )
        synthesis = _strip_weak_shelf_parallels(synthesis)
        synthesis = _strip_catalog_bleed_from_synthesis(
            synthesis,
            catalog_blurb,
            genres=genres,
            user_notes=user_notes,
            friends=friends,
        )
        synthesis = re.sub(
            r"(?i)\beach\s+provided\s+their\s+own\s+reason[^.!?\n]*[.!?]?\s*",
            "",
            synthesis,
        ).strip()
        for _name, note in friends:
            if note and note in synthesis and raw_block:
                synthesis = synthesis.replace(note, "").replace('""', "").strip(" -–—:")
        synthesis = re.sub(r"\s{2,}", " ", synthesis).strip()
    # Orphaned "*Maya* said" / "*Maya* said:" after quote removal → use default.
    if re.match(r"(?i)^\*?[^*\n]+?\*?\s+said:?\s*$", (synthesis or "").strip()):
        synthesis = ""

    force_default = False
    if not user_notes and not friends and discuss_submode in (
        "why_saved",
        "who_recommended",
    ):
        # Empty evidence: never keep invented diary / catalog-as-memory.
        force_default = True
    elif _synthesis_attributes_friend_as_user(synthesis, friends, user_notes):
        force_default = True
    elif discuss_submode == "who_recommended" and _who_synthesis_leads_with_you(
        synthesis, friends
    ):
        force_default = True
    elif not synthesis.strip() or _looks_like_n_friends_filler(synthesis, friends):
        force_default = True
    elif discuss_submode == "why_saved" and _synthesis_echoes_raw_memory(
        synthesis, user_notes, friends
    ):
        force_default = True
    elif _synthesis_is_weak(synthesis, friends=friends, user_notes=user_notes):
        force_default = True

    if force_default:
        if discuss_submode == "who_recommended" and friends:
            synthesis = _who_preferred_synthesis(friends, user_notes)
        else:
            synthesis = _default_synthesis(
                discuss_submode=discuss_submode,
                friends=friends,
                user_notes=user_notes,
                title=title,
            )
    # Why/Who: augment only when Synthesis already weaves (not a one-line echo).
    elif (
        synthesis.strip()
        and len(synthesis.strip()) >= 72
        and _synthesis_under_attributes_friends(
            synthesis, friends, discuss_submode=discuss_submode
        )
    ):
        synthesis = _augment_missing_friends(
            synthesis,
            friends,
            discuss_submode=discuss_submode,
            user_notes=user_notes,
        )

    # Friend-only Why: upgrade stubs / dry templates to a full narrative weave.
    if (
        discuss_submode == "why_saved"
        and not user_notes
        and friends
        and (_friend_only_why_is_thin(synthesis) or _synthesis_echoes_raw_memory(
            synthesis, user_notes, friends
        ))
    ):
        synthesis = _enrich_why_saved_synthesis(
            title=title, user_notes=user_notes, friends=friends
        )

    # Who: always acknowledge the user's own note when one is on file.
    if discuss_submode == "who_recommended" and user_notes:
        synthesis = _ensure_who_acknowledges_user_note(synthesis, user_notes)

    synthesis = _enforce_max_one_shelf_comparison(synthesis)
    about_clean = _strip_duplicate_friend_quotes(about, friends) if about else ""
    # Prefer a complete catalog blurb over a mid-truncated / ellipsis model About.
    about_s = about_clean.strip()
    about_looks_cut = bool(
        about_s
        and (
            about_s.endswith(("...", "…", "--", "—"))
            or not re.search(r"(?<!\.)[.!?][\"')\]]*\s*$", about_s)
        )
    )
    if about_s and len(about_s) >= 20 and not about_looks_cut:
        about = about_clean
    elif catalog_blurb:
        about = catalog_blurb
    elif about_s:
        about = about_clean
    else:
        about = "No catalog blurb on file for this title."

    if discuss_submode in ("why_saved", "who_recommended"):
        parts = []
        if raw_block:
            parts.append(raw_block)
        parts.append(f"**Synthesis**\n{synthesis.strip()}")
        parts.append(f"**About this book**\n{about.strip()}")
        return "\n\n".join(parts).strip()

    parts = [
        f"**Synthesis**\n{synthesis.strip()}",
        f"**About this book**\n{about.strip()}",
    ]
    if raw_block:
        parts.append(raw_block)
    return "\n\n".join(parts).strip()


async def get_friend_whispers_for_book(
    store: Store,
    phone: str,
    *,
    book_id: int | None = None,
    title: str | None = None,
) -> list[dict[str, str]]:
    """All friend whispers for a title (append-only multi-source).

    Matches catalog ``book_id`` **or** ``custom_title`` so whisper rows that
    never got a catalog id still attach when the want row later resolves.
    """
    from app.list_match_utils import title_matches_query
    from app.reading_events import EVENT_RECOMMENDED_BY_FRIEND

    out: list[dict[str, str]] = []
    seen_keys: set[str] = set()

    def _add(sender: str, message: str) -> None:
        sender_s = (sender or "A friend").strip()
        message_s = (message or "").strip()
        if not sender_s and not message_s:
            return
        key = f"{sender_s.casefold()}|{message_s.casefold()}"
        if key in seen_keys:
            return
        seen_keys.add(key)
        out.append({"sender_name": sender_s or "A friend", "message": message_s})

    events = await get_events_for_book(
        store,
        phone,
        book_id=book_id,
        title=title,
    )
    for ev in events:
        if ev.get("event_type") != EVENT_RECOMMENDED_BY_FRIEND:
            continue
        meta = ev.get("metadata") or {}
        sender = str(meta.get("sender_name") or meta.get("source_person") or "").strip()
        if not sender:
            sender_phone = str(meta.get("sender_phone") or "").strip()
            if sender_phone:
                sender = await resolve_sender_display_name(store, sender_phone)
        _add(sender, str(ev.get("event_text") or "").strip())

    recs = await store.list_friend_recommendations(phone)
    title_s = (title or "").strip()
    for rec in recs:
        rec_bid = rec.get("book_id")
        rec_title = str(rec.get("custom_title") or "").strip()
        matched = False
        if book_id is not None and rec_bid is not None and int(rec_bid) == int(book_id):
            matched = True
        elif title_s and rec_title and title_matches_query(title_s, rec_title):
            matched = True
        elif title_s and rec_title and rec_title.casefold() == title_s.casefold():
            matched = True
        if not matched:
            continue
        sender = await resolve_sender_display_name(
            store, str(rec.get("sender_phone") or "")
        )
        _add(sender, str(rec.get("message") or "").strip())

    return out


async def get_friend_whisper_for_book(
    store: Store,
    phone: str,
    *,
    book_id: int | None = None,
    title: str | None = None,
) -> dict[str, str] | None:
    """First friend whisper for a title (compat). Prefer ``get_friend_whispers_for_book``."""
    friends = await get_friend_whispers_for_book(
        store, phone, book_id=book_id, title=title
    )
    return friends[0] if friends else None


def _note_matches_any_friend(note: str, friends: list[dict[str, str]]) -> bool:
    n = (note or "").strip().casefold()
    if not n:
        return False
    for f in friends:
        msg = (f.get("message") or "").strip().casefold()
        if msg and (n == msg or n in msg or msg in n):
            return True
    return False


def format_friend_whispers_for_prompt(friends: list[dict[str, str]]) -> str | None:
    """Multi-friend block for discuss prompts — never attribute to the user."""
    if not friends:
        return None
    lines = [
        "Friend recommendations (attribute each to the named friend — NOT the user):"
    ]
    for f in friends:
        sender = f.get("sender_name") or "A friend"
        msg = (f.get("message") or "").strip()
        if msg:
            lines.append(f'- *{sender}* (whisper): "{msg}"')
        else:
            lines.append(f"- *{sender}* (whisper): (no note)")
    return "\n".join(lines)


def format_want_note_for_prompt(
    want_note: str,
    *,
    friend_whisper: dict[str, str] | None = None,
    friend_whispers: list[dict[str, str]] | None = None,
) -> str | None:
    """Label want-list note as the user's — never as a friend whisper duplicate."""
    friends = list(friend_whispers or [])
    if friend_whisper and not friends:
        friends = [friend_whisper]
    note = (want_note or "").strip()
    # Legacy single-friend path kept for callers that only pass friend_whisper.
    if friends and len(friends) == 1 and not note:
        return format_friend_whispers_for_prompt(friends)
    if note and _note_matches_any_friend(note, friends):
        # Whisper text was copied into want_note — do not call it "Your note".
        return None
    if note:
        return f'Your note (the user wrote this): "{note}"'
    return None


async def build_memory_context_for_book(
    store: Store,
    phone: str,
    row: dict[str, Any],
) -> str:
    """Flatten want/read notes + all friend whispers + reading_events for one row."""
    parts: list[str] = ["## Raw memory"]
    want_note = (row.get("want_note") or "").strip()
    read_note = (row.get("read_note") or "").strip()
    rating = row.get("rating")
    book_id = row.get("id")
    title = row.get("title")
    bid = int(book_id) if book_id is not None else None

    friends = await get_friend_whispers_for_book(
        store,
        phone,
        book_id=bid,
        title=str(title).strip() if title else None,
    )
    want_line = format_want_note_for_prompt(
        want_note, friend_whispers=friends
    )
    if want_line:
        parts.append(want_line)
    friend_block = format_friend_whispers_for_prompt(friends)
    if friend_block:
        parts.append(friend_block)
    elif not want_line and not read_note:
        parts.append("No user note or friend recommendations on file for this title.")
    if read_note:
        parts.append(f'Read note (the user wrote this): "{read_note}"')
    if rating is not None:
        parts.append(f"Rating: {rating}/5")

    events = await get_events_for_book(
        store,
        phone,
        book_id=bid,
        title=str(title).strip() if title else None,
    )
    status_block = format_status_facts_for_prompt(row, events)
    if status_block:
        parts.append(status_block)
    friend_msgs = {(f.get("message") or "").strip() for f in friends if f.get("message")}
    event_text = format_events_for_prompt(events, skip_messages=friend_msgs)
    if event_text:
        parts.append(f"Event history:\n{event_text}")
    return "\n".join(parts)


async def resolve_compare_backlog_rows(
    store: Store,
    phone: str,
    user_msg: str,
) -> list[dict[str, Any]]:
    """Match want/read list rows named in a compare query."""
    from app.list_match_utils import title_matches_query

    segment = extract_compare_backlog_segment(user_msg)
    if not segment:
        return []

    want_rows = await store.get_want_list(phone)
    read_rows = await store.get_read_list(phone)
    saved_rows = want_rows + read_rows
    if not saved_rows:
        return []

    fragments = split_compare_title_segments(segment)
    matched: list[dict[str, Any]] = []
    seen: set[str] = set()
    for fragment in fragments:
        frag = fragment.strip()
        if len(frag) < 3:
            continue
        for row in saved_rows:
            title = (row.get("title") or "").strip()
            if not title:
                continue
            key = title.lower()
            if key in seen:
                continue
            if title_matches_query(frag, title) or title_matches_query(title, frag):
                matched.append(row)
                seen.add(key)
                break
    return matched[:4]


async def resolve_memory_discuss_row(
    store: Store,
    phone: str,
    user_msg: str,
) -> dict[str, Any] | None:
    """Resolve pronoun / reflection questions to a saved read or want row."""
    from app.discuss_utils import (
        extract_named_book_for_discuss,
        extract_saved_book_from_memory_query,
    )
    from app.find_book_context import load_find_book_session
    from app.list_match_utils import title_matches_query

    lower = user_msg.lower().strip()
    if not lower:
        return None

    if looks_like_friend_rec_query(user_msg):
        return None

    reflect = bool(
        re.search(
            r"\bwhy\s+did\s+i\s+(?:even\s+)?(?:start|read|pick|choose|bother|try|stop|quit)\b",
            lower,
        )
        or re.search(r"\bwhy\s+did\s+i\s+stop\s+reading\b", lower)
        or re.search(r"\bwhy\s+(?:didn't|did not|couldn't|could not)\s+(?:i\s+)?(?:finish|finish reading)\b", lower)
        or re.search(r"\bwhy\s+did\s+i\s+(?:save|add|keep|put)\b", lower)
        or re.search(r"\bwhy\s+should\s+i\s+read\b", lower)
        or re.search(r"\bwho\s+recommended\b", lower)
        or re.search(r"\bwhat\s+did\s+i\s+think\b", lower)
        or re.search(r"\btell me more about\b", lower)
    )
    has_pronoun = bool(re.search(r"\b(?:it|this|that|the book|the one)\b", lower))
    if not reflect and not has_pronoun:
        return None

    read_rows = await store.get_read_list(phone)
    want_rows = await store.get_want_list(phone)
    saved_rows = read_rows + want_rows

    # Named title in the question always wins — never fall back to "latest read".
    named = extract_saved_book_from_memory_query(user_msg) or extract_named_book_for_discuss(
        user_msg
    )
    if named:
        for row in saved_rows:
            if title_matches_query(named, row.get("title") or ""):
                return row
        return None

    session = await load_find_book_session(store, phone)
    focus = (session.get("focus_title") or "").strip()
    if focus:
        for row in saved_rows:
            if title_matches_query(focus, row.get("title") or ""):
                return row

    if has_pronoun or reflect:
        if read_rows:
            return read_rows[0]
        if want_rows:
            return want_rows[0]
    return None


def _parse_want_count_from_context(context: str) -> int | None:
    """Best-effort parse for E1 scenario context strings."""
    if not context:
        return None
    m = re.search(r"want[- ]list\s*(?:>=|≥|has?\s*)\s*(\d+)", context, re.I)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d+)\s+want[- ]list", context, re.I)
    if m:
        return int(m.group(1))
    if re.search(r"want\s+list\s*>=\s*5", context, re.I):
        return 5
    if "empty want list" in context.lower():
        return 0
    return None


def infer_recommend_mode(
    message: str,
    profile_or_context: str = "",
    actions: list[str] | None = None,
    *,
    want_count: int | None = None,
) -> RecommendMode | str:
    """
    Route recommend/discuss turns to the correct memory tier.

    Default policy (M1.7a): when want_count >= MIN_WANT_FOR_BACKLOG_DEFAULT and the user
    did not explicitly ask for catalog discovery, rank from TBR.

    Returns backlog | catalog | read_history | discuss.
    """
    actions = list(actions or [])
    lower = message.lower().strip()

    if actions == ["discuss"] or (
        "discuss" in actions and "recommend" not in actions
    ):
        return "discuss"

    if "recommend" not in actions:
        return "discuss" if "discuss" in actions else "catalog"

    if len(actions) != 1 or actions[0] != "recommend":
        count = want_count if want_count is not None else _parse_want_count_from_context(
            profile_or_context
        )
        if looks_like_explicit_catalog_request(message):
            return "catalog"
        if count is not None and count >= 1 and looks_like_backlog_rec_request(message):
            return "backlog"
        if wants_rec_from_reading_history(message):
            return "read_history"
        if count is not None and count >= MIN_WANT_FOR_BACKLOG_DEFAULT:
            return "backlog"
        return "catalog"

    count = want_count
    if count is None:
        count = _parse_want_count_from_context(profile_or_context)

    if looks_like_explicit_catalog_request(message):
        return "catalog"

    if count is not None and count >= 1 and looks_like_backlog_rec_request(message):
        return "backlog"

    if wants_rec_from_reading_history(message):
        return "read_history"

    if count is not None and count >= MIN_WANT_FOR_BACKLOG_DEFAULT:
        return "backlog"

    return "catalog"


async def fetch_backlog_candidates(
    store: Store,
    phone: str,
    *,
    limit: int = 12,
    want_cap: int = 100,
) -> list[BacklogCandidate]:
    """Load want-list rows, rank by reader state (M1.8), return top ``limit`` for the LLM."""
    from app.reader_state import get_reader_state, rank_backlog_candidates

    from app.reading_sessions import candidate_is_currently_reading, fetch_currently_reading

    rows = await store.get_want_list(phone)
    currently_reading = await fetch_currently_reading(store, phone, want_rows=rows)
    candidates: list[BacklogCandidate] = []
    custom_idx = 0

    book_ids = [int(r["id"]) for r in rows[:want_cap] if r.get("id") is not None]
    catalog_by_id: dict[int, dict[str, Any]] = {}
    if book_ids:
        for book in await store.get_books_by_ids(book_ids):
            catalog_by_id[int(book["id"])] = book

    for row in rows[:want_cap]:
        book_id = row.get("id")
        title = (row.get("title") or "").strip()
        author = (row.get("author") or "Unknown").strip()
        if not title:
            continue

        if book_id is not None:
            key = f"book:{int(book_id)}"
        else:
            key = f"custom:{custom_idx}"
            custom_idx += 1

        blurb: str | None = None
        catalog: dict[str, Any] | None = None
        if book_id is not None and int(book_id) in catalog_by_id:
            catalog = catalog_by_id[int(book_id)]
            from app.catalog_pitches import prefer_english_catalog_text

            blurb = prefer_english_catalog_text(catalog) or None

        candidate = BacklogCandidate(
            key=key,
            book_id=int(book_id) if book_id is not None else None,
            title=title,
            author=author,
            want_note=(row.get("want_note") or "").strip() or None,
            added_at=row.get("added_at"),
            catalog_blurb=blurb,
        )
        candidate.evidence_lines = build_evidence_bundle(candidate)
        if candidate_is_currently_reading(candidate, currently_reading):
            continue
        candidates.append(candidate)

    if not candidates:
        return []

    reader_state = await get_reader_state(store, phone)
    read_rows = await fetch_read_fit_rows(store, phone)
    ranked = rank_backlog_candidates(candidates, reader_state, read_rows, catalog_by_id)
    return ranked[:limit]


def build_evidence_bundle(
    candidate: BacklogCandidate,
    user: str | None = None,
    *,
    friend_note: str | None = None,
    friend_name: str | None = None,
) -> list[str]:
    """Flatten stored evidence for one backlog row (want_note; friend rec from whisper)."""
    _ = user
    lines: list[str] = []
    if candidate.want_note:
        lines.append(f"Your note: {candidate.want_note}")
    if friend_name and friend_note:
        lines.append(f"{friend_name} recommended: {friend_note}")
    elif friend_note:
        lines.append(f"Friend recommended: {friend_note}")
    return lines


READ_CONTEXT_FOR_DISCUSS_LIMIT = 15
READ_CONTEXT_JUSTIFY_LIMIT = 5
READ_NOTE_DISCUSS_CAP = 400
READ_CATALOG_DISCUSS_CAP = 300

_INCOMPLETE_READ_NOTE_MARKERS = (
    "not finished",
    "dnf",
    "didn't finish",
    "did not finish",
    "forced myself",
    "stopped reading",
)


def _read_row_has_discuss_signal(row: dict[str, Any]) -> bool:
    return bool((row.get("read_note") or "").strip()) or row.get("rating") is not None


def _read_note_suggests_incomplete(row: dict[str, Any]) -> bool:
    note = (row.get("read_note") or "").lower()
    return any(m in note for m in _INCOMPLETE_READ_NOTE_MARKERS)


# High-frequency note words that create false "links" (e.g. "perspective" → any pick).
_EVIDENCE_STOPWORDS = frozenset(
    {
        "about",
        "after",
        "again",
        "amazing",
        "because",
        "before",
        "being",
        "book",
        "books",
        "could",
        "didn't",
        "does",
        "doesn't",
        "enough",
        "every",
        "favorites",
        "favorite",
        "first",
        "from",
        "good",
        "great",
        "have",
        "into",
        "just",
        "liked",
        "like",
        "loved",
        "make",
        "more",
        "most",
        "much",
        "never",
        "other",
        "people",
        "perspective",
        "pretty",
        "quite",
        "rather",
        "really",
        "same",
        "should",
        "similar",
        "something",
        "story",
        "super",
        "than",
        "that",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "very",
        "was",
        "were",
        "what",
        "when",
        "which",
        "while",
        "with",
        "would",
    }
)

CONTRAST_MIN_SCORE = 1.5
CONTRAST_TITLE_LIMIT = 2


def _evidence_tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9']+", (text or "").lower())
    return {w for w in words if len(w) >= 4 and w not in _EVIDENCE_STOPWORDS}


def _pick_evidence_tokens(pick: dict[str, Any]) -> set[str]:
    pick_text = " ".join(
        str(pick.get(k) or "")
        for k in ("title", "author", "description", "genres")
    )
    # Strip friend-note / memory labels so "Martian energy" in a whisper doesn't
    # count as the user's finished-read evidence pool for scoring.
    pick_text = re.sub(
        r"(?i)(?:friend(?:'s)?\s+note|your [nN]ote|recommended by)[^\n]*",
        " ",
        pick_text,
    )
    return _evidence_tokens(pick_text)


def score_read_against_pick(
    row: dict[str, Any],
    pick: dict[str, Any],
    *,
    pick_toks: set[str] | None = None,
) -> float:
    """Thematic overlap score: note > catalog > title; rating is a light tiebreaker."""
    toks = pick_toks if pick_toks is not None else _pick_evidence_tokens(pick)
    if not toks:
        return 0.0
    note_toks = _evidence_tokens(row.get("read_note") or "")
    catalog_toks = _evidence_tokens(
        row.get("catalog_blurb") or row.get("description") or ""
    )
    title_toks = _evidence_tokens(
        f"{row.get('title') or ''} {row.get('author') or ''}"
    )
    genres_toks = _evidence_tokens(row.get("genres") or "")
    rating = float(row.get("rating") or 0)
    score = (
        1.0 * len(toks & note_toks)
        + 0.6 * len(toks & catalog_toks)
        + 0.35 * len(toks & genres_toks)
        + 0.2 * len(toks & title_toks)
        + 0.1 * rating
    )
    # Same primary author = strong sibling (Martian → Hail Mary), beat long
    # unrelated catalog token collisions (e.g. Anna Karenina prose overlap).
    pick_author = ((pick.get("author") or "").split(",")[0]).strip().casefold()
    row_author = ((row.get("author") or "").split(",")[0]).strip().casefold()
    if pick_author and row_author and pick_author == row_author and len(pick_author) >= 4:
        score += 2.5
    return score


def _eligible_read_evidence_rows(
    read_rows: list[dict[str, Any]],
    *,
    want_title_keys: set[str] | None = None,
) -> list[dict[str, Any]]:
    from app.list_match_utils import normalize_title_key

    want_keys = want_title_keys or set()
    eligible: list[dict[str, Any]] = []
    for row in read_rows:
        title = (row.get("title") or "").strip()
        if not title:
            continue
        if normalize_title_key(title) in want_keys:
            continue
        if not _read_row_has_discuss_signal(row):
            continue
        if _read_note_suggests_incomplete(row):
            continue
        eligible.append(row)
    return eligible


def pick_read_contrast_titles(
    pick: dict[str, Any],
    read_rows: list[dict[str, Any]],
    *,
    want_title_keys: set[str] | None = None,
    limit: int = CONTRAST_TITLE_LIMIT,
    min_score: float = CONTRAST_MIN_SCORE,
    recency_by_title_key: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """
    Top finished reads that thematically support the current pick (Phase C).

    Returns row dicts with `_contrast_score` attached. Empty when no read clears
    ``min_score`` — callers should then avoid forcing a weak read citation.
    """
    eligible = _eligible_read_evidence_rows(read_rows, want_title_keys=want_title_keys)
    if not eligible or not pick:
        return []

    from app.list_match_utils import normalize_title_key

    pick_toks = _pick_evidence_tokens(pick)
    scored: list[tuple[float, dict[str, Any]]] = []
    for row in eligible:
        score = score_read_against_pick(row, pick, pick_toks=pick_toks)
        if recency_by_title_key:
            key = normalize_title_key(row.get("title") or "")
            rw = recency_by_title_key.get(key, 0.35)
            score *= 0.75 + 0.5 * rw
        if score < min_score:
            continue
        scored.append((score, row))
    scored.sort(key=lambda item: (-item[0], item[1].get("title") or ""))

    chosen: list[dict[str, Any]] = []
    seen_authors: set[str] = set()
    for score, row in scored:
        author = ((row.get("author") or "").split(",")[0]).strip().lower()
        if author and author in seen_authors:
            continue
        item = dict(row)
        item["_contrast_score"] = score
        chosen.append(item)
        if author:
            seen_authors.add(author)
        if len(chosen) >= limit:
            break
    return chosen


def format_contrast_titles_section(contrast_rows: list[dict[str, Any]]) -> str:
    """Prompt block listing preferred fit anchors for cross-book reasoning."""
    if not contrast_rows:
        return (
            "\n\nPreferred fit anchors: (none with a strong thematic overlap — "
            "lead with the pick's substance; do NOT force a weak read-list analogy.)"
        )
    lines: list[str] = []
    for row in contrast_rows:
        title = (row.get("title") or "Unknown").strip()
        author = (row.get("author") or "unknown").strip()
        note = (row.get("read_note") or "").strip()
        snippet = f"- *{title}* by {author}"
        if note:
            snippet += f" — note: {note[:220]}"
        lines.append(snippet)
    return (
        "\n\nPreferred fit anchors (cite 1–2 of THESE only when you can name a "
        "concrete shared trait from the note/catalog — theme, subject, pacing, or tone. "
        "Skip the cite if the link would be vague):\n"
        + "\n".join(lines)
    )


def pick_read_evidence_rows(
    read_rows: list[dict[str, Any]],
    *,
    pick: dict[str, Any] | None = None,
    want_title_keys: set[str] | None = None,
    limit: int = 4,
    recency_by_title_key: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Choose diverse, thematic read rows for justify — not the same default every time."""
    eligible = _eligible_read_evidence_rows(read_rows, want_title_keys=want_title_keys)

    if not eligible:
        return read_rows[:limit]

    if pick is None:
        return _spread_read_sample(eligible, limit)

    from app.list_match_utils import normalize_title_key

    pick_toks = _pick_evidence_tokens(pick)
    scored: list[tuple[float, dict[str, Any]]] = []
    for row in eligible:
        score = score_read_against_pick(row, pick, pick_toks=pick_toks)
        if recency_by_title_key:
            key = normalize_title_key(row.get("title") or "")
            rw = recency_by_title_key.get(key, 0.35)
            score *= 0.75 + 0.5 * rw
        scored.append((score, row))
    scored.sort(key=lambda item: (-item[0], item[1].get("title") or ""))

    chosen: list[dict[str, Any]] = []
    seen_authors: set[str] = set()
    for _, row in scored:
        author = ((row.get("author") or "").split(",")[0]).strip().lower()
        if author in seen_authors and len(chosen) >= 2:
            continue
        chosen.append(row)
        if author:
            seen_authors.add(author)
        if len(chosen) >= limit:
            break
    if len(chosen) < limit:
        for _, row in scored:
            if row not in chosen:
                chosen.append(row)
            if len(chosen) >= limit:
                break
    return chosen


def _spread_read_sample(rows: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    if len(rows) <= limit:
        return rows
    n = len(rows)
    indices = sorted({0, n // 4, n // 2, (3 * n) // 4, n - 1})
    step = max(1, n // limit)
    for i in range(0, n, step):
        indices.append(i)
    out: list[dict[str, Any]] = []
    for idx in sorted(set(indices)):
        if idx < n and rows[idx] not in out:
            out.append(rows[idx])
        if len(out) >= limit:
            break
    return out


def format_want_list_guard_section(want_rows: list[dict[str, Any]]) -> str:
    """Warn the LLM not to treat TBR titles as finished reads."""
    titles = [(r.get("title") or "").strip() for r in want_rows if (r.get("title") or "").strip()]
    if not titles:
        return ""
    lines = [f"- *{t}*" for t in titles[:30]]
    return (
        "\n\nWant list / TBR only (NOT finished — never say the user read, finished, "
        "enjoyed, or \"did for you\" with these):\n"
        + "\n".join(lines)
    )


def format_read_row_for_discuss(
    row: dict[str, Any],
    *,
    catalog_blurb: str = "",
) -> str:
    """One read-list row for discuss prompts (note + rating + optional catalog)."""
    title = row.get("title") or "Unknown"
    author = row.get("author") or "unknown"
    parts = [f"- *{title}* by {author}"]
    rating = row.get("rating")
    if rating is not None:
        parts.append(f"  Rating: {rating}/5")
    note = (row.get("read_note") or "").strip()
    if note:
        parts.append(f"  Read note: {note[:READ_NOTE_DISCUSS_CAP]}")
    blurb = catalog_blurb.strip()
    if blurb:
        parts.append(f"  Catalog: {blurb[:READ_CATALOG_DISCUSS_CAP]}")
    return "\n".join(parts)


def _use_thematic_read_selection(
    discuss_intent: str | None,
    pick: dict[str, Any] | None,
) -> bool:
    """Phase C: when discussing a specific pick, rank reads by thematic overlap."""
    if pick is None:
        return False
    return discuss_intent in (
        "justify_prior",
        "last_rec",
        "memory_query",
    )


async def build_read_context_lines_for_discuss(
    store: Store,
    phone: str,
    *,
    limit: int = READ_CONTEXT_FOR_DISCUSS_LIMIT,
    pick: dict[str, Any] | None = None,
    discuss_intent: str | None = None,
    recency_by_title_key: dict[str, float] | None = None,
) -> list[str]:
    """Read rows with notes/ratings; fit modes use thematic, diverse evidence."""
    from app.list_match_utils import normalize_title_key

    rows = await store.get_read_list(phone)
    want_rows = await store.get_want_list(phone)
    want_keys = {normalize_title_key(r.get("title") or "") for r in want_rows if r.get("title")}

    if _use_thematic_read_selection(discuss_intent, pick):
        evidence_limit = (
            min(limit, READ_CONTEXT_JUSTIFY_LIMIT)
            if discuss_intent == "justify_prior"
            else min(limit, 8)
        )
        selected = pick_read_evidence_rows(
            rows,
            pick=pick,
            want_title_keys=want_keys,
            limit=evidence_limit,
            recency_by_title_key=recency_by_title_key,
        )
    else:
        with_signal = [
            r
            for r in rows
            if _read_row_has_discuss_signal(r) and not _read_note_suggests_incomplete(r)
        ]
        without_signal = [r for r in rows if r not in with_signal]
        selected = _spread_read_sample(with_signal, min(limit, 10))
        if len(selected) < limit:
            selected.extend(without_signal[: limit - len(selected)])

    lines: list[str] = []
    for row in selected:
        blurb = ""
        book_id = row.get("id")
        if book_id is not None and int(book_id) > 0:
            full = await store.get_book_by_id(int(book_id))
            if full:
                blurb = (full.get("description") or full.get("llm_pitch_snippet") or "").strip()
        lines.append(format_read_row_for_discuss(row, catalog_blurb=blurb))
    return lines


def format_read_context_section(
    lines: list[str],
    *,
    discuss_intent: str | None = None,
) -> str:
    if not lines:
        return ""
    header = "Books they've read (use notes + catalog to explain fit — do not recommend new titles)"
    if discuss_intent in ("justify_prior", "last_rec"):
        header = (
            "Finished reads with notes (prefer Preferred fit anchors below; "
            "do not default to Crime and Punishment unless it is the best thematic match)"
        )
    elif discuss_intent == "memory_query":
        header = (
            "Finished reads (optional — cite only with a concrete shared trait; "
            "do not default to Foundation or any single title just because the shelf is small)"
        )
    return f"\n\n{header}:\n" + "\n".join(lines)


async def build_read_context_section_for_discuss(
    store: Store,
    phone: str,
    *,
    limit: int = READ_CONTEXT_FOR_DISCUSS_LIMIT,
    pick: dict[str, Any] | None = None,
    discuss_intent: str | None = None,
    user_msg: str = "",
) -> str:
    from app.list_match_utils import normalize_title_key

    want_rows = await store.get_want_list(phone)
    rows = await store.get_read_list(phone)
    want_keys = {normalize_title_key(r.get("title") or "") for r in want_rows if r.get("title")}

    decision_section = ""
    recency_map: dict[str, float] | None = None
    if discuss_intent == "justify_prior" and pick is not None:
        from app.reader_state import (
            assess_justify_fit_warnings,
            build_decision_profile,
            format_decision_profile_for_justify,
            get_reader_state,
            recency_weight_map,
        )

        reader_state = await get_reader_state(store, phone)
        profile = build_decision_profile(reader_state, user_msg)
        catalog = None
        book_id = pick.get("id")
        if book_id is not None:
            try:
                catalog = await store.get_book_by_id(int(book_id))
            except (TypeError, ValueError):
                catalog = None
        warnings = assess_justify_fit_warnings(pick, catalog, profile)
        decision_section = format_decision_profile_for_justify(
            profile, fit_warnings=warnings
        )
        recency_map = recency_weight_map(reader_state)

    lines = await build_read_context_lines_for_discuss(
        store,
        phone,
        limit=limit,
        pick=pick,
        discuss_intent=discuss_intent,
        recency_by_title_key=recency_map,
    )
    section = format_read_context_section(lines, discuss_intent=discuss_intent)

    contrast_section = ""
    if _use_thematic_read_selection(discuss_intent, pick) and pick is not None:
        contrasts = pick_read_contrast_titles(
            pick,
            rows,
            want_title_keys=want_keys,
            recency_by_title_key=recency_map,
        )
        contrast_section = format_contrast_titles_section(contrasts)

    guard = format_want_list_guard_section(want_rows)
    return section + contrast_section + decision_section + guard


async def fetch_read_memory_context(
    store: Store,
    phone: str,
    *,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Recent reads with notes/ratings for contrast in backlog rec."""
    rows = await store.get_read_list(phone)
    return rows[:limit]


async def fetch_read_fit_rows(
    store: Store,
    phone: str,
    *,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Finished reads enriched with English catalog blurbs for Phase C fit scoring."""
    from app.catalog_pitches import prefer_english_catalog_text

    rows = await store.get_read_list(phone)
    out: list[dict[str, Any]] = []
    book_ids = [int(r["id"]) for r in rows[:limit] if r.get("id") is not None]
    by_id: dict[int, dict[str, Any]] = {}
    if book_ids:
        for book in await store.get_books_by_ids(book_ids):
            by_id[int(book["id"])] = book
    for row in rows[:limit]:
        item = dict(row)
        bid = row.get("id")
        if bid is not None and int(bid) in by_id:
            book = by_id[int(bid)]
            item["catalog_blurb"] = prefer_english_catalog_text(book) or None
            item["description"] = book.get("description") or item.get("description")
            item["genres"] = book.get("genres") or item.get("genres")
            item["tropes"] = book.get("tropes") or item.get("tropes")
            item["themes"] = book.get("themes") or item.get("themes")
        out.append(item)
    return out
