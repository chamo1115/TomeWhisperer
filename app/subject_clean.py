"""Normalize and dedupe Open Library subject/genre tags."""

from __future__ import annotations

import re
from typing import Any

# Standalone tags that add noise when repeated many times in OL exports.
_REDUNDANT_STANDALONE = frozenset({"fiction", "general", "juvenile fiction"})

# NYT / list-metadata that OL sometimes stores as "subjects" (not genres).
_DATE_META_RE = re.compile(r"^=?\d{4}-\d{2}-\d{2}$")
_NYT_META_RE = re.compile(
    r"(?:^nyt:|"
    r"new york times(?:\s+(?:reviewed|bestseller|best[- ]selling?))?$|"
    r"bestseller list)",
    re.I,
)
# Too generic / structural for a card teaser chip.
_TEASER_SKIP = frozenset(
    {
        "fiction",
        "general",
        "literature",
        "american literature",
        "english literature",
        "juvenile fiction",
        "children's fiction",
    }
)


def normalize_tag(tag: str) -> str:
    """Collapse OL noise like 'Love, fiction' -> 'Love' (fiction is implied in fiction catalog)."""
    t = " ".join(tag.split())
    if not t:
        return ""
    low = t.lower()
    if low.endswith(", fiction"):
        base = t[: -len(", fiction")].strip()
        return base or "Fiction"
    if low in _REDUNDANT_STANDALONE:
        return "Fiction" if low == "fiction" else t
    return t


def is_genre_teaser_tag(tag: str) -> bool:
    """True when a tag is suitable for the book-card genre line (not NYT/date meta)."""
    t = " ".join((tag or "").split())
    if not t or len(t) > 40:
        return False
    if t.startswith("=") or _DATE_META_RE.match(t):
        return False
    if _NYT_META_RE.search(t):
        return False
    if "/" in t:  # BISAC paths like "JUVENILE FICTION / Bedtime & Dreams"
        return False
    if t.casefold() in _TEASER_SKIP:
        return False
    # Drop bare parenthetical psychology/topic subjects that aren't genre-like.
    if t.startswith("(") or t.endswith(")"):
        return False
    return True


def genre_teaser_tags(raw: Any, *, max_tags: int = 3) -> list[str]:
    """First few displayable genre chips from a genres/subjects field."""
    tags = dedupe_subject_tags(subject_tags_from_raw(raw), max_tags=max_tags * 4)
    out: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        if not is_genre_teaser_tag(tag):
            continue
        key = tag.casefold()
        if key in seen:
            continue
        seen.add(key)
        out.append(tag)
        if len(out) >= max_tags:
            break
    return out


def _split_legacy_string(raw: str) -> list[str]:
    """Parse comma-joined subject strings (fallback when only a string is stored)."""
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    merged: list[str] = []
    for part in parts:
        if part.lower() == "fiction" and merged:
            prev = merged[-1]
            if "fiction" not in prev.lower():
                merged[-1] = f"{prev}, fiction"
            continue
        merged.append(part)
    return [normalize_tag(p) for p in merged if normalize_tag(p)]


def subject_tags_from_raw(raw: Any) -> list[str]:
    """Turn OL subject field (list or string) into individual tags."""
    if raw is None:
        return []
    if isinstance(raw, list):
        tags: list[str] = []
        for item in raw:
            normalized = normalize_tag(str(item))
            if normalized:
                tags.append(normalized)
        return tags
    if isinstance(raw, str):
        s = raw.strip()
        if not s:
            return []
        return _split_legacy_string(s)
    return []


def dedupe_subject_tags(tags: list[str], *, max_tags: int = 12) -> list[str]:
    """Case-insensitive exact dedupe; drop repeated standalone 'fiction' noise."""
    seen: set[str] = set()
    out: list[str] = []
    fiction_seen = False

    for tag in tags:
        normalized = normalize_tag(tag)
        if not normalized:
            continue
        key = normalized.lower()
        if key in seen:
            continue
        if key == "fiction":
            if fiction_seen:
                continue
            fiction_seen = True
        seen.add(key)
        out.append(normalized)
        if len(out) >= max_tags:
            break
    return out


def clean_subjects_field(raw: Any, *, max_tags: int = 12) -> str | None:
    """Single canonical comma-separated subject string for storage and embed."""
    tags = dedupe_subject_tags(subject_tags_from_raw(raw), max_tags=max_tags)
    if not tags:
        return None
    return ", ".join(tags)


def apply_clean_genres_subjects(row: dict[str, Any], *, max_tags: int = 12) -> dict[str, Any]:
    """Set genres and subjects to the same deduped value (no duplicate columns)."""
    combined: list[str] = []
    for key in ("subjects", "genres", "subject"):
        combined.extend(subject_tags_from_raw(row.get(key)))
    cleaned = clean_subjects_field(combined, max_tags=max_tags)
    row = dict(row)
    row["subjects"] = cleaned
    row["genres"] = cleaned
    return row


def strip_spam_description(text: str | None) -> str | None:
    """Remove obvious junk (markdown link spam, API tags) from OL descriptions."""
    from app.catalog_text_hygiene import strip_junk_tokens

    return strip_junk_tokens(text)
