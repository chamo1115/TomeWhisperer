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

    if re.search(
        r"\b(list|show|display)\s+(?:me\s+)?(?:my\s+)?"
        r"(read|want|saved|tbrs?|unread|backlog)\b",
        msg,
    ):
        return True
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


# Collapse catalog spelling variants before bucketing.
_GENRE_ALIASES: dict[str, str] = {
    "non-fiction": "nonfiction",
    "non fiction": "nonfiction",
    "sci-fi": "science fiction",
    "scifi": "science fiction",
    "science-fiction": "science fiction",
    "classic": "classics",
    "ya": "young adult",
    "y.a.": "young adult",
}

# Coarse buckets; first matching rule wins so one book → one primary genre.
_GENRE_BUCKETS: tuple[tuple[str, frozenset[str]], ...] = (
    (
        "Business",
        frozenset(
            {
                "business",
                "business-books",
                "startup",
                "startups",
                "entrepreneurship",
                "entrepreneur",
                "marketing",
                "management",
                "finance",
                "personal-finance",
                "investing",
                "personal-mba",
                "product-management",
            }
        ),
    ),
    (
        "History",
        frozenset(
            {
                "history",
                "world-history",
                "historical",
                "biography",
                "autobiography",
                "memoir",
                "china",
                "asia",
            }
        ),
    ),
    (
        "Science fiction",
        frozenset(
            {
                "science fiction",
                "space opera",
                "dystopia",
                "cyberpunk",
                "speculative fiction",
            }
        ),
    ),
    (
        "Fantasy",
        frozenset({"fantasy", "epic fantasy", "urban fantasy", "magic"}),
    ),
    (
        "Thriller & mystery",
        frozenset(
            {
                "thriller",
                "mystery",
                "crime",
                "suspense",
                "horror",
                "mystery thriller",
                "psychological thriller",
            }
        ),
    ),
    (
        "Self-help",
        frozenset(
            {
                "self-help",
                "self help",
                "personal development",
                "psychology",
                "happiness",
                "motivation",
            }
        ),
    ),
    (
        "Science & tech",
        frozenset(
            {
                "science",
                "technology",
                "tech",
                "computers",
                "artificial intelligence",
                "ai",
                "machine learning",
                "deep learning",
                "engineering",
                "physics",
                "biology",
                "neuroscience",
                "sleep",
            }
        ),
    ),
    (
        "Philosophy",
        frozenset({"philosophy", "religion", "spirituality", "ethics"}),
    ),
    (
        "Classics",
        frozenset({"classics", "classic literature", "literary classics"}),
    ),
    (
        "Literary fiction",
        frozenset({"literary fiction", "literary", "novels", "contemporary fiction"}),
    ),
    (
        "Nonfiction",
        frozenset({"nonfiction", "essays", "culture", "politics", "journalism"}),
    ),
)

_SKIP_LABELS = frozenset(
    {
        "fiction",
        "literature",
        "general",
        "books",
        "to-read",
        "owned",
        "kindle",
        "audible",
        "audiobook",
        "ebook",
    }
)


def _genre_labels_from_book(book: dict[str, Any]) -> list[str]:
    """Prefer comma-separated genre labels over whitespace tokens."""
    raw = (book.get("genres") or book.get("subjects") or "").strip()
    if not raw:
        return []
    labels: list[str] = []
    seen: set[str] = set()
    for part in raw.split(","):
        g = re.sub(r"\s+", " ", part.strip().lower())
        if len(g) < 3 or g in _SKIP_LABELS:
            continue
        g = _GENRE_ALIASES.get(g, g)
        if g in seen:
            continue
        seen.add(g)
        labels.append(g)
    return labels


def _short_example_title(title: str) -> str:
    """Drop subtitle after colon for compact Telegram replies."""
    text = (title or "").strip()
    if ":" in text:
        text = text.split(":", 1)[0].strip()
    if len(text) > 48:
        text = text[:45].rstrip() + "…"
    return text


def primary_genre_bucket(book: dict[str, Any]) -> str | None:
    """Assign one coarse genre bucket per book (most specific first)."""
    labels = set(_genre_labels_from_book(book))
    if not labels:
        return None
    for bucket, members in _GENRE_BUCKETS:
        if labels & members:
            return bucket
    return None


_BUCKET_CORE_TAGS: dict[str, frozenset[str]] = {
    "Business": frozenset(
        {"business", "startup", "startups", "entrepreneurship", "entrepreneur"}
    ),
    "History": frozenset({"history", "world-history", "biography", "memoir"}),
    "Science fiction": frozenset({"science fiction", "space opera"}),
    "Fantasy": frozenset({"fantasy"}),
    "Thriller & mystery": frozenset({"thriller", "mystery", "crime"}),
    "Self-help": frozenset({"self-help", "self help", "personal development"}),
    "Science & tech": frozenset({"science", "technology", "ai", "engineering"}),
    "Philosophy": frozenset({"philosophy"}),
    "Classics": frozenset({"classics"}),
    "Literary fiction": frozenset({"literary fiction", "literary"}),
    "Nonfiction": frozenset({"nonfiction", "essays"}),
}


def aggregate_enjoyed_genres(
    catalog_books: list[dict[str, Any]],
    *,
    limit: int = 6,
) -> list[tuple[str, int, list[str]]]:
    """
    Rank coarse genre buckets from finished catalog rows.

    Each book contributes to exactly one primary bucket so examples do not
    repeat across Nonfiction vs History (etc.).

    Returns [(genre, count, example_titles), ...] most common first.
    """
    genre_counts: Counter[str] = Counter()
    genre_candidates: dict[str, list[tuple[int, str]]] = {}
    for book in catalog_books:
        bucket = primary_genre_bucket(book)
        if not bucket:
            continue
        genre_counts[bucket] += 1
        title = _short_example_title(book.get("title") or "")
        if not title:
            continue
        labels = set(_genre_labels_from_book(book))
        core = _BUCKET_CORE_TAGS.get(bucket, frozenset())
        score = len(labels & core)
        genre_candidates.setdefault(bucket, []).append((score, title))

    ranked: list[tuple[str, int, list[str]]] = []
    for g, count in genre_counts.most_common(limit):
        examples: list[str] = []
        for _score, title in sorted(
            genre_candidates.get(g, []), key=lambda item: (-item[0], len(item[1]))
        ):
            if title not in examples:
                examples.append(title)
            if len(examples) >= 3:
                break
        ranked.append((g, count, examples))
    return ranked


def format_genres_enjoyed_reply(
    ranked: list[tuple[str, int, list[str]]],
    *,
    read_count: int,
) -> str:
    """Deterministic English reply for 'What genres do I seem to enjoy?'"""
    if not ranked or read_count <= 0:
        return (
            "I don't have finished books with genre tags on file yet — "
            "paste a reading list or log a few books you've finished, "
            "then ask again."
        )
    lines = [
        f"From the **{read_count}** finished book(s) on file, you seem to lean toward:",
        "",
    ]
    for genre, count, examples in ranked[:5]:
        if examples:
            sample = ", ".join(f"*{t}*" for t in examples[:2])
            lines.append(f"• **{genre}** ({count}) — e.g. {sample}")
        else:
            lines.append(f"• **{genre}** ({count})")
    lines.extend(
        [
            "",
            "Ask *what should I read next?* if you want a pick that leans into those patterns.",
        ]
    )
    return "\n".join(lines)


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
