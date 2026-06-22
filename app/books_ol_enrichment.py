"""M1.6: persist and normalize M1.75c enrichment fields on books_ol rows."""

from __future__ import annotations

import json
from typing import Any

# Columns added to books_ol (not on legacy Goodreads `books` table).
ENRICHMENT_DB_COLUMNS: tuple[str, ...] = (
    "target_audience",
    "structural_complexity",
    "content_intensity",
    "pacing",
    "tropes",
    "themes",
    "search_text_blob",
    "llm_pitch_snippet",
    "enrichment_version",
    "enrichment_source",
    "enrichment_tier",
    "work_origin",
    "franchise_key",
)

# Pool/detail fetches include these alongside core catalog columns.
BOOKS_OL_POOL_EXTRA_COLUMNS: tuple[str, ...] = (
    "ol_work_key",
    "subjects",
    *ENRICHMENT_DB_COLUMNS,
)


def _json_list_string(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, list):
        cleaned = [str(v).strip() for v in value if str(v).strip()]
        return json.dumps(cleaned) if cleaned else None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if text.startswith("["):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, list):
                    cleaned = [str(v).strip() for v in parsed if str(v).strip()]
                    return json.dumps(cleaned) if cleaned else None
            except json.JSONDecodeError:
                pass
        parts = [t.strip() for t in text.split(",") if t.strip()]
        return json.dumps(parts) if parts else None
    return None


def _text_or_none(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def extract_enrichment_for_db(row: dict[str, Any]) -> dict[str, str | None]:
    """Map a JSONL or DB catalog row to books_ol enrichment column values."""
    has_signal = any(
        row.get(key)
        for key in (
            "enrichment_version",
            "llm_pitch_snippet",
            "search_text_blob",
            "tropes",
            "themes",
            "target_audience",
        )
    )
    if not has_signal:
        return dict.fromkeys(ENRICHMENT_DB_COLUMNS)

    return {
        "target_audience": _text_or_none(row.get("target_audience")),
        "structural_complexity": _text_or_none(row.get("structural_complexity")),
        "content_intensity": _text_or_none(row.get("content_intensity")),
        "pacing": _text_or_none(row.get("pacing")),
        "tropes": _json_list_string(row.get("tropes")),
        "themes": _json_list_string(row.get("themes")),
        "search_text_blob": _text_or_none(row.get("search_text_blob")),
        "llm_pitch_snippet": _text_or_none(row.get("llm_pitch_snippet")),
        "enrichment_version": _text_or_none(row.get("enrichment_version")),
        "enrichment_source": _text_or_none(row.get("enrichment_source")),
        "enrichment_tier": _text_or_none(row.get("enrichment_tier")),
        "work_origin": _text_or_none(row.get("work_origin")),
        "franchise_key": _text_or_none(row.get("franchise_key")),
    }


def parse_json_list_field(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return []
        if text.startswith("["):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, list):
                    return [str(v).strip() for v in parsed if str(v).strip()]
            except json.JSONDecodeError:
                pass
        return [t.strip() for t in text.split(",") if t.strip()]
    return []


def normalize_enrichment_fields(book: dict[str, Any]) -> dict[str, Any]:
    """Parse tropes/themes JSON strings on a books_ol row for application code."""
    out = dict(book)
    out["tropes"] = parse_json_list_field(out.get("tropes"))
    out["themes"] = parse_json_list_field(out.get("themes"))
    return out


def has_enrichment_in_db(book: dict[str, Any]) -> bool:
    return bool(
        (book.get("search_text_blob") or "").strip()
        or parse_json_list_field(book.get("tropes"))
        or (book.get("llm_pitch_snippet") or "").strip()
    )
