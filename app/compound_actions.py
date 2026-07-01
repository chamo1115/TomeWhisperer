"""Detect and plan compound turns (e.g. log reads + recommend in one message)."""

from __future__ import annotations

import re
from typing import Any

from app.actions import prioritize_actions
from app.intent_utils import looks_like_rec_request
from app.multi_book_log import extract_book_titles_from_clause
from app.read_log import READ_SIGNALS, truncate_read_clause_preference_tail

# Split log clause from recommendation ask (order matters — earlier match wins).
_REC_CLAUSE_MARKERS = (
    r"\bwhat should i read\b",
    r"\bwhat can i read\b",
    r"\bwhat book should i read\b",
    r"\bwhat to read\b",
    r"\bwhat is my next\b",
    r"\bwhat's my next\b",
    r"\bnext best read\b",
    r"\bnext best book\b",
    r"\bgive me my next\b",
    r"\bread next\b",
    r"\bnext book\b",
    r"\bfor my next read\b",
    r"\bcan you recommend\b",
    r"\bcould you recommend\b",
    r"\bplease recommend\b",
    r"\brecommendation list\b",
    r"\brecommendation\b",
    r"\bupdate.{0,40}\brecommend",
    r"\bbased on this mood\b",
    r"\bbased on my mood\b",
    r"\brefresh.{0,30}\bpick",
    r"\bsomething\s+(?:shorter|lighter|longer|easier|similar|different)\b",
    r"\s+and\s+(?:i\s+)?(?:want(?:ed|s)?|need(?:ed|s)?)\s+(?:something|a\b)",
    r"\bfor my next read\b",
    r"\brecommend\b",
    r"\bsuggest\b",
)


def _looks_like_implicit_rec_after_log(user_msg: str) -> bool:
    """Finished-book message that also asks for next picks without explicit 'recommend'."""
    lower = user_msg.lower()
    if re.search(
        r"\b(?:want(?:ed|s)?|need(?:ed|s)?|looking for)\s+(?:something|a\s+(?:book|read|novel))\b",
        lower,
    ):
        return True
    if re.search(r"\bsomething\s+(?:shorter|lighter|longer|easier|similar|different)\b", lower):
        return True
    if re.search(r"\bfor my next read\b", lower):
        return True
    return False


def split_log_clause(user_msg: str) -> str:
    """Portion of the message about books finished/read, before the rec ask."""
    msg = user_msg.strip()
    if not msg:
        return ""
    lower = msg.lower()
    cut = len(msg)

    # Sentence boundary before a recommendation ask ("I finished X. What is my next…")
    m = re.search(
        r"\.\s+(?=(?:what|which)\s+(?:is|are|should|can|would|do)\b)",
        lower,
    )
    if m and m.start() > 0:
        cut = min(cut, m.start() + 1)

    m = re.search(
        r"\.\s+(?=(?:can you|could you|please)\s+(?:recommend|suggest)\b)",
        lower,
    )
    if m and m.start() > 0:
        cut = min(cut, m.start() + 1)  # keep through period / end of title sentence

    for pat in _REC_CLAUSE_MARKERS:
        m = re.search(pat, lower)
        if m and m.start() > 0 and m.start() < cut:
            cut = m.start()

    clause = msg[:cut].strip().rstrip(".,;—–-?! ")
    return truncate_read_clause_preference_tail(clause)


def _log_clause_mentions_read(clause: str) -> bool:
    lower = clause.lower()
    return any(signal in lower for signal in READ_SIGNALS)


def extract_log_titles_for_compound(
    user_msg: str,
    entities: dict[str, Any] | None = None,
) -> list[str]:
    entities = entities or {}
    titles: list[str] = []

    finished = entities.get("finished_book")
    if isinstance(finished, dict) and finished.get("title"):
        titles.append(str(finished["title"]).strip())

    raw = entities.get("book_titles")
    if isinstance(raw, list):
        for t in raw:
            s = str(t).strip()
            if s and s not in titles:
                titles.append(s)

    if titles:
        return titles[:8]

    clause = split_log_clause(user_msg)
    if clause:
        titles = extract_book_titles_from_clause(clause)
        if titles:
            return titles

    return extract_book_titles_from_clause(user_msg)


def looks_like_compound_log_and_recommend(user_msg: str) -> bool:
    """User finished book(s) and asks for next picks in the same message."""
    if not looks_like_rec_request(user_msg) and not _looks_like_implicit_rec_after_log(
        user_msg
    ):
        return False
    clause = split_log_clause(user_msg)
    if not _log_clause_mentions_read(clause):
        return False
    return len(extract_log_titles_for_compound(user_msg)) >= 1


def apply_compound_log_recommend(
    user_msg: str,
    action_plan: list[str],
    entities: dict[str, Any] | None = None,
) -> tuple[list[str], dict[str, Any]] | None:
    """
    Merge recommend + log_read for compound messages.
    User-facing order: recommend first, log_read after (via prioritize_actions).
    """
    if not looks_like_compound_log_and_recommend(user_msg):
        return None

    entities = dict(entities or {})
    titles = extract_log_titles_for_compound(user_msg, entities)
    if not titles:
        return None

    if len(titles) >= 2:
        entities["book_titles"] = titles
        entities["multiple_books"] = True
    else:
        from app.book_match import parse_title_author
        from app.read_log import infer_finished_title_and_author

        title, author = infer_finished_title_and_author(user_msg)
        if not title:
            title, author = parse_title_author(titles[0])
        entities["title"] = title
        if author:
            entities["author"] = author
        entities.setdefault(
            "finished_book",
            {"title": title, "author": author or entities.get("author")},
        )

    merged = set(action_plan or [])
    merged.add("recommend")
    merged.add("log_read")
    merged.discard("discuss")
    merged.discard("help")
    return prioritize_actions(list(merged)), entities


async def augment_read_list_for_pending_logs(
    store: Any,
    read_list: list[dict[str, Any]],
    entities: dict[str, Any],
) -> list[dict[str, Any]]:
    """
    For compound log+rec: include books user is logging this turn in taste/retrieve
    before log_read runs (so rec reflects what they just said they read).
    """
    titles: list[str] = []
    raw = entities.get("book_titles")
    if isinstance(raw, list):
        titles.extend(str(t).strip() for t in raw if str(t).strip())
    finished = entities.get("finished_book")
    if isinstance(finished, dict) and finished.get("title"):
        t = str(finished["title"]).strip()
        if t and t not in titles:
            titles.insert(0, t)
    elif entities.get("title"):
        t = str(entities["title"]).strip()
        if t and t not in titles:
            titles.insert(0, t)

    if not titles:
        return read_list

    combined = list(read_list)
    seen_ids = {b.get("id") for b in combined if b.get("id")}
    seen_titles = {str(b.get("title", "")).lower() for b in combined}

    for title in titles:
        if title.lower() in seen_titles:
            continue
        matches = await store.search_books_by_title_author(title, None, limit=3)
        if matches:
            book = matches[0]
            bid = book.get("id")
            if bid not in seen_ids:
                combined.append(
                    {
                        "id": bid,
                        "title": book["title"],
                        "author": book["author"],
                        "isbn13": book.get("isbn13"),
                    }
                )
                seen_ids.add(bid)
                seen_titles.add(book["title"].lower())
        else:
            combined.append({"title": title, "author": "Unknown"})
            seen_titles.add(title.lower())

    return combined
