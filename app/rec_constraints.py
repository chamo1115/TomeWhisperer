"""Recommendation constraints: want/avoid parsing, retrieve query, candidate ranking."""

from __future__ import annotations

import re
from typing import Any

from app.list_match_utils import normalize_title_key, title_matches_query
from app.work_match import normalize_work_key, titles_refer_to_same_work, work_key_for_book

# Terms commonly used when downranking biblical / Christian retellings.
BIBLE_AVOID_TERMS = frozenset(
    {
        "bible",
        "biblical",
        "cain",
        "abel",
        "genesis",
        "gospel",
        "christian",
        "catholic",
        "protestant",
        "jesus",
        "moses",
        "noah",
        "exodus",
        "old testament",
        "new testament",
        "torah",
        "apocrypha",
        "saramago",
    }
)


def infer_requested_pick_count(
    user_msg: str,
    entities: dict[str, Any] | None = None,
) -> tuple[int, int]:
    """Return (min_picks, max_picks) from the user's message and rec entities."""
    entities = entities or {}
    text = f"{user_msg} {entities.get('rec_want') or ''}".lower()
    if re.search(
        r"\b(three|3)\b.{0,40}\b(book|books|read|reads|pick|picks|recommend|title|titles)\b",
        text,
    ) or re.search(
        r"\b(book|books|read|reads|pick|picks|recommend|title|titles)\b.{0,40}\b(three|3)\b",
        text,
    ):
        return 3, 3
    if re.search(
        r"\b(two|2)\b.{0,40}\b(book|books|read|reads|pick|picks|recommend)\b",
        text,
    ) or re.search(
        r"\b(book|books|read|reads|pick|picks|recommend)\b.{0,40}\b(two|2)\b",
        text,
    ):
        return 2, 2
    return 2, 3


def build_rec_query(entities: dict[str, Any]) -> str:
    want = (entities.get("rec_want") or "").strip()
    avoid = (entities.get("rec_avoid") or "").strip()
    parts: list[str] = []
    if want:
        parts.append(want)
    if avoid:
        parts.append(f"Exclude: {avoid}")
    if parts:
        return ". ".join(parts)
    return (entities.get("rec_query") or "").strip()


def parse_avoid_terms(rec_avoid: str | None) -> list[str]:
    if not rec_avoid or not str(rec_avoid).strip():
        return []
    text = str(rec_avoid).lower()
    terms: set[str] = set()
    for chunk in re.split(r"[,;]|\band\b", text):
        term = chunk.strip()
        if len(term) >= 3:
            terms.add(term)
    if any(t in text for t in ("bible", "biblical", "christian", "catholic", "cain")):
        terms |= BIBLE_AVOID_TERMS
    return sorted(terms)


def _book_search_text(book: dict[str, Any]) -> str:
    return " ".join(
        str(book.get(k) or "")
        for k in ("title", "author", "genres", "description")
    ).lower()


def avoid_hit_count(book: dict[str, Any], avoid_terms: list[str]) -> int:
    if not avoid_terms:
        return 0
    text = _book_search_text(book)
    return sum(1 for term in avoid_terms if term in text)


def infer_avoid_from_message(user_msg: str) -> str | None:
    """Session-level avoid phrases in the user's message."""
    lower = user_msg.lower()
    parts: list[str] = []
    if re.search(r"\b(stay away from|avoid|skip|no more|not)\b.{0,30}\bdune\b", lower):
        parts.append("Dune series, Dune books, Frank Herbert Dune")
    if re.search(r"\bdon'?t\b.{0,20}\bdune\b", lower):
        parts.append("Dune")
    return "; ".join(parts) if parts else None


def infer_genre_want_from_message(user_msg: str) -> str | None:
    lower = user_msg.lower()
    if "non-fiction" in lower or "nonfiction" in lower:
        return "Non-fiction books grounded in real history, science, or memoir"
    if "fiction" in lower and "non" not in lower and "science fiction" not in lower:
        return None
    return None


def filter_candidates_for_request(
    candidates: list[dict[str, Any]],
    entities: dict[str, Any],
    user_msg: str,
) -> list[dict[str, Any]]:
    """Hard filters before the recommend LLM sees candidates."""
    if not candidates:
        return candidates

    avoid_text = " ".join(
        filter(
            None,
            [
                str(entities.get("rec_avoid") or ""),
                infer_avoid_from_message(user_msg) or "",
            ],
        )
    ).lower()
    terms = parse_avoid_terms(avoid_text)

    filtered = list(candidates)
    if any("dune" in t for t in terms) or "dune" in avoid_text:
        without_dune = [c for c in filtered if "dune" not in (c.get("title") or "").lower()]
        if without_dune:
            filtered = without_dune

    genre_want = (entities.get("rec_want") or "") + " " + user_msg
    if "non-fiction" in genre_want.lower() or "nonfiction" in genre_want.lower():
        nf = [
            c
            for c in filtered
            if "non-fiction" in (c.get("genres") or "").lower()
            or "nonfiction" in (c.get("genres") or "").lower()
            or "history" in (c.get("genres") or "").lower()
            or "biograph" in (c.get("genres") or "").lower()
        ]
        if len(nf) >= 3:
            filtered = nf

    return filtered


def downrank_candidates(
    candidates: list[dict[str, Any]],
    rec_avoid: str | None,
    *,
    hard_drop_at: int = 3,
) -> list[dict[str, Any]]:
    """Push books matching avoid terms to the end; drop heavy matches when possible."""
    terms = parse_avoid_terms(rec_avoid)
    if not terms or not candidates:
        return candidates

    scored: list[tuple[int, float, dict[str, Any]]] = []
    for book in candidates:
        hits = avoid_hit_count(book, terms)
        score = float(book.get("score", 0.0))
        scored.append((hits, score, book))

    kept = [b for h, _, b in scored if h < hard_drop_at]
    dropped = [b for h, _, b in scored if h >= hard_drop_at]
    if not kept:
        kept = [b for _, _, b in sorted(scored, key=lambda x: (x[0], -x[1]))[: max(5, len(candidates) // 4)]]

    kept.sort(key=lambda b: (avoid_hit_count(b, terms), -float(b.get("score", 0.0))))
    dropped.sort(key=lambda b: (avoid_hit_count(b, terms), -float(b.get("score", 0.0))))
    return kept + dropped


def build_retrieve_query(
    entities: dict[str, Any],
    user_msg: str,
    *,
    taste_search_summary: str = "",
    retrieve_query_blob: str = "",
) -> str:
    """Embedding query text — prefers M1.6 retrieve_query_blob when set."""
    if retrieve_query_blob.strip():
        avoid = (entities.get("rec_avoid") or "").strip()
        if avoid and avoid.lower() not in retrieve_query_blob.lower():
            return f"{retrieve_query_blob.strip()}. Must not be about: {avoid}"
        return retrieve_query_blob.strip()

    want = (entities.get("rec_want") or "").strip()
    legacy = (entities.get("rec_query") or "").strip()
    base = want or legacy or user_msg.strip()
    parts = [base]

    avoid = (entities.get("rec_avoid") or "").strip()
    if taste_search_summary:
        parts.append(f"Reader taste profile: {taste_search_summary}")
    elif "read history" in base.lower() or "reading taste" in base.lower():
        parts.append(
            "Find books with similar themes, genres, and reading experience — not books already read"
        )

    if avoid:
        parts.append(f"Must not be about: {avoid}")

    return ". ".join(parts)


def _extract_topic_rec_want(user_msg: str) -> str | None:
    """Pull an explicit topic from 'books about X' style asks."""
    import re

    lower = user_msg.strip().lower()
    patterns = (
        r"books?\s+(?:that\s+)?(?:talk|discuss|cover|explore)\s+about\s+(.+?)[\.\?]?\s*$",
        r"books?\s+about\s+(.+?)[\.\?]?\s*$",
        r"books?\s+on\s+(.+?)[\.\?]?\s*$",
        r"any\s+books?\s+(?:that\s+)?(?:about|on)\s+(.+?)[\.\?]?\s*$",
    )
    for pat in patterns:
        m = re.search(pat, lower, re.IGNORECASE)
        if m:
            topic = m.group(1).strip().rstrip(".?")
            if len(topic) >= 8:
                return f"Books about {topic}"
    return None


def infer_rec_constraints(user_msg: str, entities: dict[str, Any]) -> dict[str, Any]:
    """Fill rec_want / rec_avoid when the planner omitted them but the message is clear."""
    entities = dict(entities or {})
    lower = user_msg.lower()

    avoid_msg = infer_avoid_from_message(user_msg)
    if avoid_msg:
        existing = (entities.get("rec_avoid") or "").strip()
        entities["rec_avoid"] = f"{existing}; {avoid_msg}".strip("; ") if existing else avoid_msg

    genre = infer_genre_want_from_message(user_msg)
    if genre:
        entities.setdefault("rec_want", genre)

    topic_want = _extract_topic_rec_want(user_msg)
    if topic_want:
        entities.setdefault("rec_want", topic_want)

    if entities.get("rec_want") and entities.get("rec_avoid"):
        entities["rec_query"] = build_rec_query(entities)
        return entities

    from app.discuss_utils import looks_like_justify_prior_pick
    from app.taste import wants_rec_from_reading_history

    if looks_like_justify_prior_pick(user_msg):
        return entities

    if wants_rec_from_reading_history(user_msg):
        entities.setdefault(
            "rec_want",
            "New book recommendations informed by the user's read history and taste",
        )
        entities["rec_query"] = build_rec_query(entities)

    wants_different_tradition = any(
        p in lower
        for p in (
            "different religion",
            "another religion",
            "other religion",
            "don't know about that story",
            "do not know about that story",
            "wouldn't know",
            "unfamiliar",
            "not biblical",
            "less biblical",
            "non-biblical",
            "non biblical",
            "not christian",
            "non-christian",
        )
    )
    mentions_ishmael_catholic = "ishmael" in lower or "catholic" in lower or "cain" in lower

    if wants_different_tradition or (
        mentions_ishmael_catholic and "challenge" in lower and "religion" in lower
    ):
        entities.setdefault(
            "rec_want",
            "Philosophical fiction that reframes an unfamiliar religious, mythic, or "
            "spiritual tradition; thought-provoking; readable without prior knowledge of "
            "that tradition's core stories",
        )
        entities.setdefault(
            "rec_avoid",
            "Bible, biblical retellings, Cain and Abel, Genesis, Christian or Catholic "
            "doctrine fiction, books titled Cain or focused on scripture",
        )

    if entities.get("rec_want") or entities.get("rec_avoid"):
        entities["rec_query"] = build_rec_query(entities)
    elif not entities.get("rec_query"):
        entities["rec_query"] = user_msg.strip()

    return entities


def finalize_rec_entities(user_msg: str, entities: dict[str, Any], *, has_recommend: bool) -> dict[str, Any]:
    if not has_recommend:
        return dict(entities or {})
    entities = infer_rec_constraints(user_msg, entities)

    from app.discuss_utils import (
        extract_refined_rec_want,
        looks_like_alternate_rec_request,
        looks_like_rec_refinement_request,
        looks_like_refined_rec_request,
    )

    if looks_like_refined_rec_request(user_msg):
        entities.setdefault("rec_want", extract_refined_rec_want(user_msg) or user_msg.strip())
        entities["rec_query"] = build_rec_query(entities)
        entities["exclude_prior_recommendations"] = True

    if looks_like_rec_refinement_request(user_msg):
        entities.setdefault("rec_want", user_msg.strip())
        entities["rec_query"] = build_rec_query(entities)
        entities["exclude_prior_recommendations"] = True

    if looks_like_alternate_rec_request(user_msg):
        entities["exclude_prior_recommendations"] = True
        if not entities.get("rec_want"):
            topic = _extract_topic_rec_want(user_msg)
            if topic:
                entities["rec_want"] = topic

    if not entities.get("rec_query"):
        entities["rec_query"] = build_rec_query(entities) or user_msg.strip()
    return entities


def enforce_recommendation_constraints(
    book_ids: list[int],
    candidates: list[dict[str, Any]],
    entities: dict[str, Any],
    user_msg: str,
) -> list[int]:
    """Drop IDs that violate hard session constraints (post-LLM safety net)."""
    by_id = {c["id"]: c for c in candidates}
    avoid_text = " ".join(
        filter(
            None,
            [str(entities.get("rec_avoid") or ""), infer_avoid_from_message(user_msg) or ""],
        )
    ).lower()
    out: list[int] = []
    for bid in book_ids:
        book = by_id.get(bid)
        if not book:
            continue
        title = (book.get("title") or "").lower()
        if "dune" in avoid_text and "dune" in title:
            continue
        out.append(bid)
    return out


def _normalize_rec_title(title: str, author: str | None = None) -> str:
    """Collapse editions/series suffixes so the same work dedupes once."""
    return normalize_work_key(title, author)


def is_already_read(book: dict[str, Any], read_list: list[dict[str, Any]]) -> bool:
    """True when this catalog row matches any entry on the user's read list."""
    if not read_list:
        return False
    bid = book.get("id")
    title = book.get("title") or ""
    for entry in read_list:
        entry_id = entry.get("id")
        if bid is not None and entry_id is not None and int(entry_id) == int(bid):
            return True
        read_title = entry.get("title") or ""
        if read_title and title and titles_refer_to_same_work(
            read_title,
            title,
            author_a=entry.get("author"),
            author_b=book.get("author"),
        ):
            return True
    return False


def is_prior_recommended(book: dict[str, Any], prior_books: list[dict[str, Any]]) -> bool:
    """True when this row matches any book recommended earlier in the session."""
    if not prior_books:
        return False
    title = book.get("title") or ""
    for prior in prior_books:
        if book.get("id") is not None and prior.get("id") == book.get("id"):
            return True
        prior_title = prior.get("title") or ""
        if prior_title and title and titles_refer_to_same_work(
            prior_title,
            title,
            author_a=prior.get("author"),
            author_b=book.get("author"),
        ):
            return True
    return False


def filter_out_prior_recommendations(
    candidates: list[dict[str, Any]],
    prior_books: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Drop rows for works already recommended to this user."""
    if not prior_books:
        return candidates
    return [book for book in candidates if not is_prior_recommended(book, prior_books)]


def filter_out_read_books(
    candidates: list[dict[str, Any]],
    read_list: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Drop candidate rows for books the user has already read (any edition)."""
    if not read_list:
        return candidates
    return [book for book in candidates if not is_already_read(book, read_list)]


def drop_already_read_ids(
    book_ids: list[int],
    candidates: list[dict[str, Any]],
    read_list: list[dict[str, Any]],
) -> list[int]:
    """Remove recommended ids that match the read list by id or title."""
    if not read_list:
        return book_ids
    by_id = {c["id"]: c for c in candidates}
    out: list[int] = []
    for bid in book_ids:
        book = by_id.get(bid)
        if not book or is_already_read(book, read_list):
            continue
        out.append(bid)
    return out


def drop_prior_recommended_ids(
    book_ids: list[int],
    candidates: list[dict[str, Any]],
    prior_books: list[dict[str, Any]],
) -> list[int]:
    """Remove recommended ids that match any prior session pick by id or work."""
    if not prior_books:
        return book_ids
    by_id = {c["id"]: c for c in candidates}
    out: list[int] = []
    for bid in book_ids:
        book = by_id.get(bid)
        if not book or is_prior_recommended(book, prior_books):
            continue
        out.append(bid)
    return out


def dedupe_recommendation_ids(
    book_ids: list[int],
    candidates: list[dict[str, Any]],
) -> list[int]:
    """Drop duplicate picks — same title/work or repeated id."""
    by_id = {c["id"]: c for c in candidates}
    seen_ids: set[int] = set()
    accepted: list[dict[str, Any]] = []
    out: list[int] = []
    for bid in book_ids:
        if bid in seen_ids:
            continue
        book = by_id.get(bid)
        if not book:
            continue
        if any(
            titles_refer_to_same_work(
                book.get("title") or "",
                prior.get("title") or "",
                author_a=book.get("author"),
                author_b=prior.get("author"),
            )
            for prior in accepted
        ):
            continue
        accepted.append(book)
        seen_ids.add(bid)
        out.append(bid)
    return out


def backfill_recommendation_ids(
    book_ids: list[int],
    candidates: list[dict[str, Any]],
    *,
    min_count: int = 2,
    max_count: int = 3,
    exclude_ids: set[int] | None = None,
    read_list: list[dict[str, Any]] | None = None,
    prior_books: list[dict[str, Any]] | None = None,
) -> list[int]:
    """Fill to min_count..max_count with next diverse candidates after dedupe."""
    read_list = read_list or []
    prior_books = prior_books or []
    book_ids = dedupe_recommendation_ids(book_ids, candidates)
    exclude_ids = exclude_ids or set()
    by_id = {c["id"]: c for c in candidates}
    out = list(book_ids)
    accepted = [by_id[b] for b in out if b in by_id]
    used_ids = set(out) | exclude_ids
    target = min(max_count, len(candidates))
    min_target = min(min_count, target)

    for book in candidates:
        if len(out) >= target:
            break
        bid = book["id"]
        if bid in used_ids or is_already_read(book, read_list) or is_prior_recommended(book, prior_books):
            continue
        if any(
            titles_refer_to_same_work(
                book.get("title") or "",
                prior.get("title") or "",
                author_a=book.get("author"),
                author_b=prior.get("author"),
            )
            for prior in accepted
        ):
            continue
        out.append(bid)
        accepted.append(book)
        used_ids.add(bid)

    if len(out) < min_target:
        return out[:target]
    return out[:target]


def finalize_recommendation_ids(
    book_ids: list[int],
    candidates: list[dict[str, Any]],
    entities: dict[str, Any],
    user_msg: str,
    *,
    read_list: list[dict[str, Any]] | None = None,
    prior_books: list[dict[str, Any]] | None = None,
    min_count: int = 2,
    max_count: int = 3,
) -> list[int]:
    read_list = read_list or []
    prior_books = prior_books or []
    filtered = enforce_recommendation_constraints(book_ids, candidates, entities, user_msg)
    filtered = drop_already_read_ids(filtered, candidates, read_list)
    filtered = drop_prior_recommended_ids(filtered, candidates, prior_books)
    deduped = dedupe_recommendation_ids(filtered, candidates)
    read_ids = {int(b["id"]) for b in read_list if b.get("id")}
    return backfill_recommendation_ids(
        deduped,
        candidates,
        min_count=min_count,
        max_count=max_count,
        exclude_ids=read_ids,
        read_list=read_list,
        prior_books=prior_books,
    )
