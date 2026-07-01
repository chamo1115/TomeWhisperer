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
    "not on my want",
    "not on my tbr",
    "not on my list",
    "beyond my want",
    "beyond my tbr",
    "new to me",
    "from the catalog",
    "from your catalog",
    "in the catalog",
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
    lower = user_msg.lower().strip()
    if not lower:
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
    lower = user_msg.lower().strip()
    if not lower:
        return False
    if re.search(r"\bwhy\s+did\s+i\s+(?:save|add|keep|put)\b", lower):
        return True
    if re.search(r"\bwhy\s+(?:do you think|should i read|did you pick|would you pick)\b", lower):
        return True
    if re.search(r"\bwhy\b", lower) and re.search(
        r"\b(?:fits?|fit my|for my mood|from my want|from my backlog|from my tbr)\b", lower
    ):
        return True
    if re.search(r"\bcompare\b", lower) and re.search(
        r"\b(?:want\s+list|my\s+want|backlog|unread|tbr)\b", lower
    ):
        return True
    if re.search(r"\bwhat\s+did\s+\w+\s+recommend\b", lower):
        return True
    return False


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
        if wants_rec_from_reading_history(message):
            return "read_history"
        count = want_count if want_count is not None else _parse_want_count_from_context(
            profile_or_context
        )
        if count is not None and count >= MIN_WANT_FOR_BACKLOG_DEFAULT:
            if not looks_like_explicit_catalog_request(message):
                return "backlog"
        return "catalog"

    if wants_rec_from_reading_history(message):
        return "read_history"

    if looks_like_explicit_catalog_request(message):
        return "catalog"

    count = want_count
    if count is None:
        count = _parse_want_count_from_context(profile_or_context)

    if count is not None and count >= MIN_WANT_FOR_BACKLOG_DEFAULT:
        return "backlog"

    if count is not None and count < MIN_WANT_FOR_BACKLOG_DEFAULT:
        return "catalog"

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
                blurb = (books[0].get("description") or "").strip() or None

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


def build_evidence_bundle(candidate: BacklogCandidate, user: str | None = None) -> list[str]:
    """Flatten stored evidence for one backlog row (want_note; friend rec in Phase 4)."""
    _ = user
    lines: list[str] = []
    if candidate.want_note:
        lines.append(f"Your note: {candidate.want_note}")
    return lines


async def fetch_read_memory_context(
    store: Store,
    phone: str,
    *,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Recent reads with notes/ratings for contrast in backlog rec."""
    rows = await store.get_read_list(phone)
    return rows[:limit]
