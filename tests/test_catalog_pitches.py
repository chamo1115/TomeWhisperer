"""Tests for JSONL enrichment pitch lookup."""

import json

from app.catalog_pitches import clear_pitch_cache, enrichment_pitch_for_book


def test_enrichment_pitch_for_book_from_db():
    pitch = enrichment_pitch_for_book(
        {
            "ol_work_key": "/works/OL123W",
            "llm_pitch_snippet": "A gripping survival story on Mars.",
        }
    )
    assert pitch == "A gripping survival story on Mars."


def test_enrichment_pitch_for_book_jsonl_fallback(tmp_path, monkeypatch):
    jsonl = tmp_path / "books.jsonl"
    row = {
        "ol_work_key": "/works/OL123W",
        "llm_pitch_snippet": "A gripping survival story on Mars.",
    }
    jsonl.write_text(json.dumps(row) + "\n", encoding="utf-8")
    clear_pitch_cache()
    monkeypatch.setenv("CATALOG_JSONL_PATH", str(jsonl))
    clear_pitch_cache()

    pitch = enrichment_pitch_for_book({"ol_work_key": "/works/OL123W"})
    assert pitch == "A gripping survival story on Mars."

    clear_pitch_cache()
