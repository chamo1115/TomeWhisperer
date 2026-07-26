"""Memory-first retrieval: backlog candidates, evidence bundles, recommend routing (M1.7a)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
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
    if has_justify and uses_read_history:
        return False
    if has_justify and re.search(r"\b(?:this|that|it)\b", lower):
        return False
    if re.search(r"\bwhy\s+did\s+i\s+(?:save|add|keep|put)\b", lower):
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
    if re.search(r"\bwhy\s+(?:do you think|should i read|did you pick|would you pick)\b", lower):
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
    limit: int = 12,
) -> list[dict[str, Any]]:
    """Reading events for one book (catalog id or custom title)."""
    if book_id is not None:
        return await store.get_reading_events(phone, book_id=int(book_id), limit=limit)
    if title:
        return await store.get_reading_events(phone, custom_title=title, limit=limit)
    return []


def format_events_for_prompt(events: list[dict[str, Any]]) -> str:
    """Compact event history for discuss prompts."""
    if not events:
        return ""
    lines: list[str] = []
    for ev in events[-8:]:
        etype = ev.get("event_type") or "event"
        text = (ev.get("event_text") or "").strip()
        meta = ev.get("metadata") or {}
        rating = meta.get("rating")
        chunk = f"- {etype}"
        if etype == "recommended_by_friend" and meta.get("sender_name"):
            chunk += f" from {meta['sender_name']}"
        if rating is not None:
            chunk += f" (rating {rating})"
        if text:
            chunk += f": {text[:200]}"
        lines.append(chunk)
    return "\n".join(lines)


_FRIEND_WHISPER_DESC_RE = re.compile(
    r'Friend recommendation from ([^(]+?) \(whisper\):\s*"([^"]+)"',
    re.I,
)

_USER_NOTE_ATTRIBUTION_RE = re.compile(
    r"\byou\s+(?:noted|saved|wrote|said|added|put|mentioned)\b",
    re.I,
)


def extract_friend_whisper_from_description(description: str) -> tuple[str, str] | None:
    """Parse friend name + whisper note from a discuss/memory description block."""
    match = _FRIEND_WHISPER_DESC_RE.search(description or "")
    if not match:
        return None
    name = match.group(1).strip()
    note = match.group(2).strip()
    if name and note:
        return name, note
    return None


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
    """Nudge thin friend-whisper replies toward fuller synthesis."""
    if not reply or not books or len(reply) >= 280:
        return reply
    desc = str(books[0].get("description") or "")
    if not extract_friend_whisper_from_description(desc):
        return reply
    # Require ~3 sentences when catalog exists; allow short replies only if already rich.
    sentence_n = len(re.findall(r"[.!?]+", reply))
    if sentence_n >= 3 and len(reply) >= 180:
        return reply
    if "Catalog:" not in desc and sentence_n >= 2 and len(reply) >= 120:
        return reply
    title = str(books[0].get("title") or "this book").strip()
    parsed = extract_friend_whisper_from_description(desc)
    if not parsed:
        return reply
    friend_name, friend_note = parsed
    catalog = ""
    if "Catalog:" in desc:
        catalog = desc.split("Catalog:", 1)[1].strip().split("\n")[0][:280]
    extra = (
        f"\n\nGiven your read list, *{title}* fits the literary, character-driven fiction you gravitate toward."
    )
    if catalog:
        extra += f" {catalog.rstrip('.')}."
    if friend_name.lower() not in reply.lower():
        lead = f"*{friend_name}* thinks you'll like *{title}* because {friend_note.rstrip('.')}."
        return f"{lead}{extra}"
    return f"{reply.rstrip()}{extra}"


async def get_friend_whisper_for_book(
    store: Store,
    phone: str,
    *,
    book_id: int | None = None,
    title: str | None = None,
) -> dict[str, str] | None:
    """Friend whisper attribution for a want-list title, if on file."""
    from app.reading_events import EVENT_RECOMMENDED_BY_FRIEND

    events = await get_events_for_book(
        store,
        phone,
        book_id=book_id,
        title=title if book_id is None else None,
    )
    for ev in events:
        if ev.get("event_type") != EVENT_RECOMMENDED_BY_FRIEND:
            continue
        meta = ev.get("metadata") or {}
        sender = str(meta.get("sender_name") or "").strip()
        if not sender:
            sender_phone = str(meta.get("sender_phone") or "").strip()
            if sender_phone:
                sender = await resolve_sender_display_name(store, sender_phone)
        message = str(ev.get("event_text") or "").strip()
        if sender or message:
            return {
                "sender_name": sender or "A friend",
                "message": message,
            }

    recs = await store.list_friend_recommendations(phone)
    for rec in recs:
        if book_id is not None and rec.get("book_id") == book_id:
            sender = await resolve_sender_display_name(
                store, str(rec.get("sender_phone") or "")
            )
            message = str(rec.get("message") or "").strip()
            return {"sender_name": sender, "message": message}
        rec_title = str(rec.get("custom_title") or "").strip()
        if title and rec_title and rec_title.lower() == title.lower():
            sender = await resolve_sender_display_name(
                store, str(rec.get("sender_phone") or "")
            )
            message = str(rec.get("message") or "").strip()
            return {"sender_name": sender, "message": message}
    return None


def format_want_note_for_prompt(
    want_note: str,
    *,
    friend_whisper: dict[str, str] | None = None,
) -> str | None:
    """Label want-list note as the user's or a friend's whisper."""
    note = (want_note or "").strip()
    if friend_whisper:
        sender = friend_whisper.get("sender_name") or "A friend"
        friend_msg = (friend_whisper.get("message") or note).strip()
        if friend_msg:
            return (
                f"Friend recommendation from {sender} (whisper): \"{friend_msg}\" "
                f"— attribute this to {sender}, NOT the user. "
                f"Say *{sender}* thinks you'll like it because…"
            )
    if note:
        return f"Your note: {note}"
    return None


async def build_memory_context_for_book(
    store: Store,
    phone: str,
    row: dict[str, Any],
) -> str:
    """Flatten want/read notes + reading_events for one list row."""
    parts: list[str] = []
    want_note = (row.get("want_note") or "").strip()
    read_note = (row.get("read_note") or "").strip()
    rating = row.get("rating")
    book_id = row.get("id")
    title = row.get("title")
    friend_whisper = await get_friend_whisper_for_book(
        store,
        phone,
        book_id=int(book_id) if book_id is not None else None,
        title=title if book_id is None else None,
    )
    want_line = format_want_note_for_prompt(want_note, friend_whisper=friend_whisper)
    if want_line:
        parts.append(want_line)
    if read_note:
        parts.append(f"Read note: {read_note}")
    if rating is not None:
        parts.append(f"Rating: {rating}/5")

    events = await get_events_for_book(
        store,
        phone,
        book_id=int(book_id) if book_id is not None else None,
        title=title if book_id is None else None,
    )
    event_text = format_events_for_prompt(events)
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
    from app.find_book_context import load_find_book_session
    from app.list_match_utils import title_matches_query

    lower = user_msg.lower().strip()
    if not lower:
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
    )
    if looks_like_friend_rec_query(user_msg):
        return None
    has_pronoun = bool(re.search(r"\b(?:it|this|that|the book|the one)\b", lower))
    if not reflect and not has_pronoun:
        return None

    read_rows = await store.get_read_list(phone)
    want_rows = await store.get_want_list(phone)
    saved_rows = read_rows + want_rows

    session = await load_find_book_session(store, phone)
    focus = (session.get("focus_title") or "").strip()
    if focus:
        for row in saved_rows:
            if title_matches_query(focus, row.get("title") or ""):
                return row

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
    limit: int = 15,
) -> list[BacklogCandidate]:
    """Load want-list rows (catalog + custom) as ranked candidates."""
    rows = await store.get_want_list(phone)
    candidates: list[BacklogCandidate] = []
    custom_idx = 0

    for row in rows[:limit]:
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
        if book_id is not None:
            books = await store.get_books_by_ids([int(book_id)])
            if books:
                from app.catalog_pitches import prefer_english_catalog_text

                blurb = prefer_english_catalog_text(books[0]) or None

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
        candidates.append(candidate)

    return candidates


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
    return (
        1.0 * len(toks & note_toks)
        + 0.6 * len(toks & catalog_toks)
        + 0.35 * len(toks & genres_toks)
        + 0.2 * len(toks & title_toks)
        + 0.1 * rating
    )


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
) -> list[dict[str, Any]]:
    """
    Top finished reads that thematically support the current pick (Phase C).

    Returns row dicts with `_contrast_score` attached. Empty when no read clears
    ``min_score`` — callers should then avoid forcing a weak read citation.
    """
    eligible = _eligible_read_evidence_rows(read_rows, want_title_keys=want_title_keys)
    if not eligible or not pick:
        return []

    pick_toks = _pick_evidence_tokens(pick)
    scored: list[tuple[float, dict[str, Any]]] = []
    for row in eligible:
        score = score_read_against_pick(row, pick, pick_toks=pick_toks)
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
) -> list[dict[str, Any]]:
    """Choose diverse, thematic read rows for justify — not the same default every time."""
    eligible = _eligible_read_evidence_rows(read_rows, want_title_keys=want_title_keys)

    if not eligible:
        return read_rows[:limit]

    if pick is None:
        return _spread_read_sample(eligible, limit)

    pick_toks = _pick_evidence_tokens(pick)
    scored: list[tuple[float, dict[str, Any]]] = []
    for row in eligible:
        scored.append((score_read_against_pick(row, pick, pick_toks=pick_toks), row))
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
    return f"\n\n{header}:\n" + "\n".join(lines)


async def build_read_context_section_for_discuss(
    store: Store,
    phone: str,
    *,
    limit: int = READ_CONTEXT_FOR_DISCUSS_LIMIT,
    pick: dict[str, Any] | None = None,
    discuss_intent: str | None = None,
) -> str:
    from app.list_match_utils import normalize_title_key

    want_rows = await store.get_want_list(phone)
    rows = await store.get_read_list(phone)
    want_keys = {normalize_title_key(r.get("title") or "") for r in want_rows if r.get("title")}

    lines = await build_read_context_lines_for_discuss(
        store,
        phone,
        limit=limit,
        pick=pick,
        discuss_intent=discuss_intent,
    )
    section = format_read_context_section(lines, discuss_intent=discuss_intent)

    contrast_section = ""
    if _use_thematic_read_selection(discuss_intent, pick) and pick is not None:
        contrasts = pick_read_contrast_titles(
            pick,
            rows,
            want_title_keys=want_keys,
        )
        contrast_section = format_contrast_titles_section(contrasts)

    guard = format_want_list_guard_section(want_rows)
    return section + contrast_section + guard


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
