"""Normalize and dedupe author strings from catalog / Open Library intake."""

from __future__ import annotations

from typing import Any


def dedupe_author_names(names: list[str]) -> list[str]:
    """Drop empty and case-insensitive duplicate author tokens."""
    seen: set[str] = set()
    out: list[str] = []
    for name in names:
        cleaned = " ".join(str(name).split()).strip()
        if not cleaned:
            continue
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(cleaned)
    return out


def normalize_author_field(author: str | list[str] | None) -> str:
    """Comma-join unique authors; OL often repeats the same name 2–3×."""
    if author is None:
        return "Unknown"
    if isinstance(author, list):
        parts = dedupe_author_names([str(a) for a in author])
        return ", ".join(parts) if parts else "Unknown"
    text = str(author).strip()
    if not text:
        return "Unknown"
    parts = dedupe_author_names([p.strip() for p in text.split(",") if p.strip()])
    return ", ".join(parts) if parts else "Unknown"


def normalize_catalog_row_authors(row: dict[str, Any]) -> dict[str, Any]:
    """Apply author dedup to a JSONL or DB catalog row."""
    out = dict(row)
    if "author" in out:
        out["author"] = normalize_author_field(out.get("author"))
    return out
