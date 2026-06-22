"""M1.75f: JSONL catalog hygiene — title fixes, dedupe, canonical seeds, IP tags."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from app.books_ol_enrichment import parse_json_list_field
from app.author_normalize import normalize_author_field, normalize_catalog_row_authors
from app.catalog_text_hygiene import sanitize_catalog_row
from app.catalog_ip_tags import apply_ip_tags_to_row, is_juvenile_title_row, refresh_search_blob_ip
from app.catalog_rules_enrich import rules_enrich_row

# ol_work_key → canonical title (OL mislabels / edition pollution)
OL_WORK_TITLE_FIXES: dict[str, str] = {
    "/works/OL19618275W": "Dune: House Atreides",
    "/works/OL20832265W": "The Winds of Dune",
    "/works/OL27776707W": "Dune: The Butlerian Jihad",
}

# Description sniffing when title is generic but description names the real work.
_DESCRIPTION_TITLE_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"house\s+atreides", "Dune: House Atreides"),
    (r"butlerian\s+jihad", "Dune: The Butlerian Jihad"),
    (r"winds\s+of\s+dune", "The Winds of Dune"),
    (r"house\s+harkonnen", "Dune: House Harkonnen"),
    (r"house\s+corrino", "Dune: House Corrino"),
)

CANONICAL_SEED_ROWS: list[dict[str, Any]] = [
    {
        "ol_work_key": "/works/OL45804W",
        "title": "Dune",
        "author": "Frank Herbert",
        "isbn13": "9780441172719",
        "genres": "science fiction, fantasy, space opera, political fiction, adventure",
        "subjects": "science fiction, space opera, desert planets, political intrigue, ecology, religion, survival",
        "avg_rating": 4.5,
        "first_publish_year": 1965,
        "description": (
            "Set on the desert planet Arrakis, Dune is the story of Paul Atreides, heir to a noble "
            "family tasked with ruling an inhospitable world where the only thing of value is the "
            "spice melange, a drug that extends life and enhances consciousness. When House Atreides "
            "is betrayed, Paul must lead a rebellion and fulfill a destiny that will reshape the "
            "galaxy. Frank Herbert's landmark novel blends ecology, politics, religion, and mysticism "
            "in a sweeping space-opera epic."
        ),
        "language_code": "eng",
        "source": "openlibrary",
        "source_id": "/works/OL45804W",
    },
    {
        "ol_work_key": "/works/OL47165W",
        "title": "Crime and Punishment",
        "author": "Fyodor Dostoevsky",
        "isbn13": "9780143058144",
        "genres": "fiction, literary fiction, psychological fiction, classic literature",
        "subjects": "fiction, literary fiction, crime, guilt, redemption, poverty, philosophy, Russia",
        "avg_rating": 4.2,
        "first_publish_year": 1866,
        "description": (
            "Raskolnikov, a destitute former student in St. Petersburg, commits a brutal murder and "
            "must grapple with guilt, paranoia, and moral philosophy as a clever investigator closes "
            "in. Dostoevsky's psychological masterpiece explores conscience, suffering, and the "
            "possibility of redemption through a tense, interior portrait of a man at war with himself."
        ),
        "language_code": "eng",
        "source": "openlibrary",
        "source_id": "/works/OL47165W",
    },
]


def _primary_author(author: str | None) -> str:
    return (author or "").split(",")[0].strip().lower()


def _row_quality_score(row: dict[str, Any]) -> tuple[int, int, int, int, float]:
    tier = (row.get("enrichment_tier") or "").upper()
    tier_rank = {"A": 3, "B": 2, "C": 1}.get(tier, 0)
    tropes = row.get("tropes") or []
    if isinstance(tropes, str):
        tropes = parse_json_list_field(tropes)
    desc_len = len((row.get("description") or "").strip())
    rating = float(row.get("avg_rating") or 0)
    blob = len((row.get("search_text_blob") or "").strip())
    version_boost = 1 if (row.get("enrichment_version") or "").startswith("m1.75f") else 0
    return (version_boost, tier_rank, len(tropes), desc_len + blob // 10, rating)


def fix_title(row: dict[str, Any]) -> dict[str, Any]:
    row = dict(row)
    key = row.get("ol_work_key") or ""
    if key in OL_WORK_TITLE_FIXES:
        row["title"] = OL_WORK_TITLE_FIXES[key]
        return row

    desc = (row.get("description") or "").lower()
    title = (row.get("title") or "").strip()
    if title.lower() == "dune" and "frank herbert" not in (row.get("author") or "").lower():
        for pattern, fixed_title in _DESCRIPTION_TITLE_PATTERNS:
            if re.search(pattern, desc, re.I):
                row["title"] = fixed_title
                return row
    return row


def is_picture_board_book(row: dict[str, Any]) -> bool:
    text = " ".join(
        [
            row.get("title") or "",
            row.get("description") or "",
            row.get("subjects") or "",
            row.get("genres") or "",
        ]
    ).lower()
    if re.search(
        r"\bpicture\s+books?\b|\bboard\s+books?\b|\bstories\s+in\s+rhyme\b|\bmovable\s+books?\b",
        text,
        re.I,
    ):
        return True
    title = (row.get("title") or "").lower()
    if is_juvenile_title_row(row):
        return True
    return False


def dedupe_rows(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Keep best row per (title, primary author, first_publish_year)."""
    groups: dict[tuple[str, str, Any], list[dict[str, Any]]] = {}
    for row in rows:
        key = (
            (row.get("title") or "").strip().lower(),
            _primary_author(row.get("author")),
            row.get("first_publish_year"),
        )
        groups.setdefault(key, []).append(row)

    out: list[dict[str, Any]] = []
    removed = 0
    for _key, items in groups.items():
        if len(items) == 1:
            out.append(items[0])
            continue
        best = max(items, key=_row_quality_score)
        out.append(best)
        removed += len(items) - 1
    return out, removed


def merge_canonical_seeds(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    existing = {r.get("ol_work_key") for r in rows}
    added = 0
    out = list(rows)
    now = datetime.now(timezone.utc).isoformat()
    for seed in CANONICAL_SEED_ROWS:
        key = seed["ol_work_key"]
        if key in existing:
            continue
        row = dict(seed)
        row.setdefault("ingested_at", now)
        row.setdefault("updated_at", now)
        out.append(rules_enrich_row(row))
        added += 1
    return out, added


def hygiene_pass(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Full hygiene pipeline on JSONL rows."""
    stats: dict[str, int] = {
        "input": len(rows),
        "titles_fixed": 0,
        "reenriched": 0,
        "ip_tagged": 0,
        "picture_removed": 0,
        "text_sanitized": 0,
        "dedupe_removed": 0,
        "canonical_added": 0,
    }

    step: list[dict[str, Any]] = []
    for row in rows:
        fixed = sanitize_catalog_row(normalize_catalog_row_authors(fix_title(row)))
        if fixed.get("description") != row.get("description") or fixed.get("llm_pitch_snippet") != row.get(
            "llm_pitch_snippet"
        ):
            stats["text_sanitized"] += 1
        if fixed.get("title") != row.get("title"):
            stats["titles_fixed"] += 1
        if is_picture_board_book(fixed):
            stats["picture_removed"] += 1
            continue
        step.append(fixed)

    step, dedupe_removed = dedupe_rows(step)
    stats["dedupe_removed"] = dedupe_removed

    step, added = merge_canonical_seeds(step)
    stats["canonical_added"] = added

    final: list[dict[str, Any]] = []
    for row in step:
        from app.catalog_rules_enrich import needs_rules_reenrich

        if needs_rules_reenrich(row):
            final.append(rules_enrich_row(row))
            stats["reenriched"] += 1
        else:
            tagged = refresh_search_blob_ip(apply_ip_tags_to_row(row))
            if not row.get("work_origin"):
                stats["ip_tagged"] += 1
            final.append(tagged)

    stats["output"] = len(final)
    return {"rows": final, "stats": stats}
