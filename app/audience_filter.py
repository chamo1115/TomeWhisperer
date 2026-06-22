"""Reading-level / audience gates for retrieval (D11)."""

from __future__ import annotations

import re
from typing import Any

AUDIENCE_RANK: dict[str, int] = {
    "Middle Grade": 0,
    "Young Adult": 1,
    "Adult": 2,
}

# Titles that strongly signal an adult reader when on the custom read list.
_ADULT_READ_TITLE_SIGNALS = (
    "animal farm",
    "fahrenheit",
    "1984",
    "crime and punishment",
    "demon copperhead",
    "midnight library",
    "ishmael",
    "inferno",
    "sapiens",
    "dune",
    "martian",
    "catch-22",
    "brave new world",
    "handmaid",
    "beloved",
    "kafka",
    "dostoevsky",
)

_JUVENILE_TEXT_RE = re.compile(
    r"\b("
    r"picture\s+books?|board\s+books?|early\s+reader|early\s+chapter|"
    r"chapter\s+books?|juvenile|children'?s\s+books?|"
    r"ages?\s+[0-9]\s*[-–]\s*[0-9]|grades?\s+[k0-9]|"
    r"my\s+weird\s+school|royal\s+diaries|magic\s+tree\s+house|"
    r"beginning\s+readers?|learn\s+to\s+read|phonics"
    r")\b",
    re.I,
)

_JUVENILE_TITLE_SIGNALS = (
    "what grandmas do best",
    "what grandpas do best",
    "ms. coco is loco",
    "my weird school",
    "royal diaries",
    "magic tree house",
    "llama llama",
    "pigeon drive",
    "gossie and gertie",
    "grumpy monkey",
    "if you give a",
    "very hungry caterpillar",
    "cat in the hat",
)


_JUVENILE_FRANCHISE_KEYS = frozenset(
    {"my_weird_school", "magic_tree_house", "royal_diaries"}
)


def is_juvenile_catalog_row(book: dict[str, Any]) -> bool:
    """True for picture books, early readers, and obvious children's series."""
    franchise = book.get("franchise_key")
    if franchise in _JUVENILE_FRANCHISE_KEYS:
        return True

    audience = str(book.get("target_audience") or "")
    if audience == "Middle Grade":
        return True

    title = (book.get("title") or "").lower()
    if any(sig in title for sig in _JUVENILE_TITLE_SIGNALS):
        return True

    text = " ".join(
        filter(
            None,
            [
                book.get("title"),
                book.get("description"),
                book.get("subjects"),
                book.get("genres"),
                book.get("llm_pitch_snippet"),
            ],
        )
    )
    if _JUVENILE_TEXT_RE.search(text):
        return True
    return False


def infer_reader_audience_floor(read_list: list[dict[str, Any]]) -> str | None:
    """
    Minimum audience tier implied by the user's read history.
    Returns Middle Grade / Young Adult / Adult, or None when unknown.
    """
    if not read_list:
        return None

    ranked: list[int] = []
    for book in read_list:
        aud = book.get("target_audience")
        if aud in AUDIENCE_RANK:
            ranked.append(AUDIENCE_RANK[aud])

    if ranked:
        floor_rank = max(ranked)
        for label, rank in AUDIENCE_RANK.items():
            if rank == floor_rank:
                return label

    titles_blob = " ".join((b.get("title") or "").lower() for b in read_list)
    if any(sig in titles_blob for sig in _ADULT_READ_TITLE_SIGNALS):
        return "Adult"

    if len(read_list) >= 2:
        return "Adult"

    return None


def filter_by_reader_audience(
    candidates: list[dict[str, Any]],
    read_list: list[dict[str, Any]],
    *,
    explicit_audience: str | None = None,
) -> list[dict[str, Any]]:
    """Drop juvenile rows when the reader profile is YA or Adult."""
    floor = explicit_audience or infer_reader_audience_floor(read_list)
    if not floor or floor == "Middle Grade":
        return candidates

    floor_rank = AUDIENCE_RANK.get(floor, 2)
    kept: list[dict[str, Any]] = []
    for book in candidates:
        if is_juvenile_catalog_row(book):
            continue
        aud = str(book.get("target_audience") or "Adult")
        if AUDIENCE_RANK.get(aud, 2) < floor_rank:
            continue
        kept.append(book)

    return kept if kept else candidates
