"""Load M1.75c llm_pitch_snippet from DB or JSONL by ol_work_key."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_JSONL = ROOT / "data" / "books_catalog_ol.jsonl"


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
