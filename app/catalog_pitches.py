"""Load M1.75c llm_pitch_snippet from DB or JSONL by ol_work_key."""

from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_JSONL = ROOT / "data" / "books_catalog_ol.jsonl"

# Open Library sometimes ships FR/ES blurbs under language_code=eng.
# Keep markers specific to catalog copy language — do NOT match Spanish/French
# words that appear inside book titles quoted in English pitches.
_NON_ENGLISH_CATALOG_RE = re.compile(
    r"(?i)\bAnalyse\s*:|\bContes\b|l['']image|ces\s+vagabonds|d['']étranges|"
    r"consid[eè]re|projet[eé]s|o[uù]\s+la\s+magie|cet\s+ouvrage|"
    r"\bhistoire[s]?\b.*\bqui\s+les\b|"
    r"\bchapitre\b|\bouvrage\b|"
    r"\b(todos|latino-americanos|projetados)\b",
)
_ACCENTED_LATIN_RE = re.compile(r"[àâäéèêëïîôùûüçñÀÂÄÉÈÊËÏÎÔÙÛÜÇÑ]")


def looks_non_english_catalog_text(text: str) -> bool:
    """Heuristic for mis-tagged non-English catalog/pitch copy."""
    s = (text or "").strip()
    if not s:
        return False
    if _NON_ENGLISH_CATALOG_RE.search(s):
        return True
    if len(s) >= 40:
        accented = len(_ACCENTED_LATIN_RE.findall(s))
        if accented / len(s) >= 0.025:
            return True
    return False


def prefer_english_catalog_text(book: dict[str, Any]) -> str:
    """Best English substance for prompts/blurbs: pitch first, then English description."""
    pitch = enrichment_pitch_for_book(book)
    if pitch and not looks_non_english_catalog_text(pitch):
        return pitch.strip()
    desc = (book.get("description") or "").strip()
    if len(desc) >= 40 and not looks_non_english_catalog_text(desc):
        return desc
    return ""


@lru_cache(maxsize=1)
def _pitches_by_work_key() -> dict[str, str]:
    path = Path(os.getenv("CATALOG_JSONL_PATH", str(DEFAULT_JSONL)))
    if not path.is_file():
        return {}
    out: dict[str, str] = {}
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            key = row.get("ol_work_key")
            pitch = (row.get("llm_pitch_snippet") or "").strip()
            if key and pitch:
                out[str(key)] = pitch
    return out


def enrichment_pitch_for_book(book: dict[str, Any]) -> str | None:
    """Return offline enrichment pitch from books_ol or catalog JSONL."""
    pitch = (book.get("llm_pitch_snippet") or "").strip()
    if pitch:
        return pitch
    key = book.get("ol_work_key")
    if not key:
        return None
    sidecar = _pitches_by_work_key().get(str(key))
    return sidecar if sidecar else None


def clear_pitch_cache() -> None:
    _pitches_by_work_key.cache_clear()
