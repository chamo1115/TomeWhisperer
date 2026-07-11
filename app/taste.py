"""Use read-list history to steer vector search and recommendation prompts."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

import numpy as np

from app.read_list_catalog import resolve_catalog_books_for_read_list
from app.store import Store, blob_to_embedding

_WANT_BACKLOG_SIGNALS = (
    re.compile(r"\bwant\s+list\b", re.I),
    re.compile(r"\btbr\b", re.I),
    re.compile(r"\bto-?read(?:\s+list)?\b", re.I),
    re.compile(r"\bunread\s+list\b", re.I),
    re.compile(r"\bmy\s+backlog\b", re.I),
    re.compile(r"\bfrom my want\b", re.I),
    re.compile(r"\bon my want\b", re.I),
    re.compile(r"\bsaved\s+books\b", re.I),
)

# Vague next-read asks default to backlog when the user has a TBR — not read-history catalog.
_VAGUE_NEXT_READ_SIGNALS = (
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


def mentions_want_backlog_for_rec(user_msg: str) -> bool:
    """User is asking about their TBR / want list — not read-history discovery."""
    return any(p.search(user_msg) for p in _WANT_BACKLOG_SIGNALS)


def wants_rec_from_reading_history(user_msg: str) -> bool:
    """User wants new picks informed by books they have read — not a list display."""
    import re

    from app.discuss_utils import looks_like_justify_prior_pick, refers_to_prior_recommendation

    lower = user_msg.lower()
    if looks_like_justify_prior_pick(user_msg):
        return False
    if refers_to_prior_recommendation(user_msg):
        return False
    if "this recommendation" in lower or "your recommendation" in lower:
        return False
    if lower.strip().startswith(("is this ", "is that ", "does this ", "does that ")):
        return False
    if mentions_want_backlog_for_rec(user_msg):
        return False

    history_signals = (
        "using my list",
        "use my list",
        "my read list",
        "read books",
        "books i've read",
        "books i have read",
        "from my reading",
        "from what i've read",
        "from what i have read",
        "based on my",
        "based on what i",
        "learn from my",
        "according to my taste",
        "knowing what i",
    )
    rec_signals = (
        r"\brecommend\b",
        "suggest",
        "what should i read",
        "what can i read",
        "what to read",
        "what book should i read",
        "which book should i read",
        "read next",
        "next book",
        "next best read",
        "next best book",
        "my next best",
        "give me my next",
        "another book",
        "another recommendation",
        "pick for me",
        "help me choose",
        "give me a book",
    )
    has_history = any(s in lower for s in history_signals) or any(
        s in lower
        for s in (
            "completed list",
            "current list",
            "my reads",
            "reading history",
            "what i've read",
            "what i have read",
        )
    )
    has_rec = any(
        re.search(p, lower) if p.startswith(r"\b") else p in lower for p in rec_signals
    )
    if has_history and has_rec:
        return True
    # Implicit read-history rec — must not steal want-list / TBR phrasing.
    read_history_implicit = (
        "based on my",
        "based on what i",
        "from my read",
        "from my reading",
        "from what i've read",
        "from what i have read",
        "completed list",
        "my read list",
        "read list",
        "books i've read",
        "books i have read",
    )
    if has_rec and any(s in lower for s in read_history_implicit):
        return True
    if any(p.search(user_msg) for p in _VAGUE_NEXT_READ_SIGNALS):
        return False
    if "what book" in lower and "read" in lower and not _looks_like_list_display(lower):
        if any(s in lower for s in read_history_implicit):
            return True
        return False
    return False


def _looks_like_list_display(msg: str) -> bool:
    import re

    if re.search(r"\b(list|show|display)\s+(my\s+)?(read|want|saved)", msg):
        return True
    if "list my" in msg or "show my" in msg or "can you list" in msg:
        return True
    return False


async def build_read_taste_context(
    store: Store,
    read_list: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Summarize logged reads for retrieval + recommend prompts.
    No extra LLM calls — uses catalog metadata when book_id is present.
    """
    catalog_ids = [int(b["id"]) for b in read_list if b.get("id")]
    catalog_books = await resolve_catalog_books_for_read_list(store, read_list)
    if not catalog_books and catalog_ids:
        catalog_books = await store.get_books_by_ids(catalog_ids)
    custom = [b for b in read_list if not b.get("id")]

    titles: list[str] = []
    authors: list[str] = []
    genre_counts: Counter[str] = Counter()

    for book in catalog_books:
        titles.append(book["title"])
        authors.append(book["author"])
        raw = (book.get("genres") or "").replace(",", " ")
        for g in raw.split():
            g = g.strip().lower()
            if g and len(g) > 2:
                genre_counts[g] += 1

    for book in custom:
        titles.append(book["title"])
        if book.get("author") and book["author"] != "Unknown":
            authors.append(book["author"])

    top_genres = [g for g, _ in genre_counts.most_common(6)]
    lines: list[str] = []
    search_lines: list[str] = []
    if titles:
        lines.append("Titles read: " + "; ".join(titles[:12]))
    if authors:
        unique_authors = list(dict.fromkeys(authors))[:8]
        lines.append("Authors enjoyed: " + ", ".join(unique_authors))
        search_lines.append("Authors enjoyed: " + ", ".join(unique_authors))
    if top_genres:
        lines.append("Recurring genres: " + ", ".join(top_genres))
        search_lines.append("Recurring genres: " + ", ".join(top_genres))

    return {
        "titles": titles,
        "authors": authors,
        "top_genres": top_genres,
        "summary": ". ".join(lines),
        "search_summary": ". ".join(search_lines),
        "catalog_books": catalog_books,
    }


def blend_query_with_read_embeddings(
    query_vec: np.ndarray,
    catalog_books: list[dict[str, Any]],
    *,
    read_weight: float = 0.35,
) -> np.ndarray:
    """Blend search vector toward mean embedding of books the user has read."""
    if not catalog_books:
        return query_vec

    vectors: list[np.ndarray] = []
    for book in catalog_books:
        blob = book.get("embedding")
        if blob:
            vectors.append(blob_to_embedding(blob))

    if not vectors:
        return query_vec

    mean_read = np.mean(np.vstack(vectors), axis=0).astype(np.float32)
    norm = np.linalg.norm(mean_read) + 1e-8
    mean_read = mean_read / norm

    q = query_vec.astype(np.float32)
    q = q / (np.linalg.norm(q) + 1e-8)
    blended = (1.0 - read_weight) * q + read_weight * mean_read
    blended = blended / (np.linalg.norm(blended) + 1e-8)
    return blended
