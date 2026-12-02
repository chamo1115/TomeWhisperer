"""Normalize title/author inputs for list ingest (add want / read / import).

Guarantees:
- ``Title by Author`` is always split before catalog search or custom save
- Accents are folded for matching (Máster → Master) so typos/autocorrect still hit
"""

from __future__ import annotations

import unicodedata

from app.book_match import parse_title_author


def fold_accents(text: str) -> str:
    """NFKD + strip combining marks (Máster → Master). Preserves letters/spaces."""
    folded = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in folded if not unicodedata.combining(ch))


def normalize_title_author_input(
    title: str | None,
    author: str | None = None,
) -> tuple[str, str | None]:
    """Return ``(title, author)`` with embedded ``by`` split out.

    Never leave ``by Author`` glued into the title field.
    """
    raw_title = (title or "").strip().strip(" \"'")
    raw_author = (author or "").strip().strip(" \"'") or None
    if not raw_title:
        return "", raw_author

    parsed_title, parsed_author = parse_title_author(raw_title)
    out_title = (parsed_title or raw_title).strip()
    out_author = raw_author or parsed_author
    # If caller passed author separately but title still contains a by-clause,
    # prefer the explicit author and the parsed title.
    if " by " in out_title.lower():
        again_title, again_author = parse_title_author(out_title)
        out_title = again_title
        out_author = out_author or again_author
    return out_title, out_author


def title_for_catalog_search(title: str) -> str:
    """Accent-fold title for SQL / catalog lookup."""
    return fold_accents((title or "").strip())


def sanitize_title_author_entities(entities: dict) -> dict:
    """Return a copy of entities with ``title`` / ``author`` split cleanly."""
    out = dict(entities or {})
    title, author = normalize_title_author_input(out.get("title"), out.get("author"))
    if title:
        out["title"] = title
    if author:
        out["author"] = author
    elif "author" in out and not author:
        out.pop("author", None)
    finished = out.get("finished_book")
    if isinstance(finished, dict):
        ft, fa = normalize_title_author_input(
            finished.get("title"), finished.get("author")
        )
        cleaned = dict(finished)
        if ft:
            cleaned["title"] = ft
        if fa:
            cleaned["author"] = fa
        out["finished_book"] = cleaned
    titles = out.get("book_titles")
    if isinstance(titles, list) and titles:
        cleaned_titles: list[str] = []
        for raw in titles:
            t, _a = normalize_title_author_input(str(raw) if raw is not None else "", None)
            if t:
                cleaned_titles.append(t)
        if cleaned_titles:
            out["book_titles"] = cleaned_titles
    return out
