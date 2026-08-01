"""Post-playtest photo gold pack — unit guards + MANIFEST sanity.

Full OCR+catalog gate: ``python scripts/verify_photo_ingest_gold.py --locked``
(macOS Vision + tomewhisperer.db).
"""

from __future__ import annotations

import json
from pathlib import Path

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "photo_ingest"
MANIFEST = FIXTURE_DIR / "MANIFEST.json"


def test_manifest_locked_images_and_gold_exist():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    locked = data["locked"]
    assert locked, "locked pack must not be empty"
    for case in locked:
        img = FIXTURE_DIR / case["image"]
        assert img.exists(), f"missing locked image {case['id']}: {img}"
        gold = FIXTURE_DIR / f"{img.stem}.gold.json"
        assert gold.exists(), f"missing gold for {case['id']}: {gold}"
        books = json.loads(gold.read_text(encoding="utf-8"))
        assert isinstance(books, list) and books, f"empty gold {gold}"


def test_telegram_variants_share_gold_titles_with_hires():
    """Telegram-compressed twins must track the same human-visible books."""
    for stem in ("screenshot_06", "screenshot_11"):
        hi = json.loads((FIXTURE_DIR / f"{stem}.gold.json").read_text())
        tg = json.loads((FIXTURE_DIR / f"{stem}_telegram.gold.json").read_text())
        hi_titles = {b["title"].casefold() for b in hi}
        tg_titles = {b["title"].casefold() for b in tg}
        assert hi_titles == tg_titles


def test_manifest_documents_telegram_failure_modes():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    by_id = {c["id"]: c for c in data["locked"]}
    assert "PP-PHOTO-021" in by_id
    assert by_id["PP-PHOTO-021"].get("forbidden_candidates")
    assert "PP-PHOTO-031" in by_id
    assert by_id["PP-PHOTO-031"].get("required_author_substr") == "burke"
