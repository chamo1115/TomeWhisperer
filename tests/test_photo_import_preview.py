"""Slice B — photo import preview (identity cleaner, mocked catalog)."""

from __future__ import annotations

import pytest

from app.photo_import_preview import (
    IdentityCleaner,
    PhotoImportPreview,
    PhotoImportPreviewRow,
    build_photo_import_preview,
    score_preview_against_gold,
)
from app.photo_ocr import OcrResult, OcrTitleCandidate


class _FakeStore:
    def __init__(self, books: list[dict]):
        self.books = books

    async def search_books_by_title_author(self, title, author, limit=12):
        q = (title or "").casefold()
        out = []
        for b in self.books:
            if q and q in (b.get("title") or "").casefold():
                if author:
                    if (author or "").casefold() in (b.get("author") or "").casefold():
                        out.append(b)
                else:
                    out.append(b)
        return out[:limit]


@pytest.mark.asyncio
async def test_preview_matches_catalog_and_marks_custom():
    store = _FakeStore(
        [
            {
                "id": 1,
                "title": "Chip War: The Fight for the World's Most Critical Technology",
                "author": "Chris Miller",
                "avg_rating": 4.5,
            }
        ]
    )
    ocr = OcrResult(
        image_path="x.jpg",
        raw_text="CHIP WAR\nCHRIS MILLER\nUnknown Junk",
        candidates=[
            OcrTitleCandidate(title="Chip War", author="Chris Miller", confidence=0.9),
            OcrTitleCandidate(title="Unknown Junk Fragment", author=None, confidence=0.45),
        ],
    )
    preview = await build_photo_import_preview(store, ocr, cleaner=IdentityCleaner())
    assert preview.cleaner_name == "identity"
    assert len(preview.rows) == 2
    chip = next(r for r in preview.rows if "chip" in r.ocr_title.casefold())
    assert chip.catalog_book_id == 1
    assert chip.match_tier in {"high", "low"}
    junk = next(r for r in preview.rows if "junk" in r.ocr_title.casefold())
    assert junk.catalog_book_id is None
    assert junk.match_tier == "custom"
    assert junk.needs_review is True


@pytest.mark.asyncio
async def test_identity_cleaner_is_noop():
    from app.photo_import_preview import IdentityCleaner
    from app.photo_ocr import OcrTitleCandidate

    cands = [OcrTitleCandidate(title="Chip War", author="Chris Miller", confidence=0.9)]
    out = await IdentityCleaner().clean(cands, raw_text="CHIP WAR")
    assert len(out) == 1
    assert out[0].title == "Chip War"


def test_get_candidate_cleaner_factory():
    from app.photo_import_preview import (
        IdentityCleaner,
        OllamaCandidateCleaner,
        get_candidate_cleaner,
    )

    assert isinstance(get_candidate_cleaner("identity"), IdentityCleaner)
    c = get_candidate_cleaner("qwen2.5:3b")
    assert isinstance(c, OllamaCandidateCleaner)
    assert c.model == "qwen2.5:3b"


def test_score_preview_catalog_hit_recall():
    preview = PhotoImportPreview(
        image_path="shelf.jpg",
        cleaner_name="identity",
        rows=[
            PhotoImportPreviewRow(
                ocr_title="Chip War",
                ocr_author="Chris Miller",
                ocr_confidence=0.9,
                match_tier="high",
                needs_review=False,
                catalog_book_id=1,
                catalog_title="Chip War: The Fight for the World's Most Critical Technology",
                catalog_author="Chris Miller",
                match_score=90.0,
            ),
            PhotoImportPreviewRow(
                ocr_title="Garbage",
                ocr_author=None,
                ocr_confidence=0.4,
                match_tier="custom",
                needs_review=True,
            ),
        ],
    )
    gold = [
        {"title": "Chip War", "author": "Chris Miller"},
        {"title": "Atomic Habits", "author": "James Clear"},
    ]
    score = score_preview_against_gold(preview, gold)
    assert score["catalog_hit_recall"] == 0.5
    assert score["missed_gold"] == ["Atomic Habits"]
    assert score["matched_gold"] == ["Chip War"]


def test_tier_demotes_short_title_without_author():
    from app.photo_import_preview import _tier_for_match

    book = {"id": 9, "title": "Hooked", "author": "Emily McIntire", "avg_rating": 4.0}
    tier, needs, _ = _tier_for_match(
        book=book,
        query_title="Hooked",
        query_author=None,
        ocr_confidence=0.95,
    )
    assert tier == "low"
    assert needs is True

    tier2, needs2, _ = _tier_for_match(
        book={
            "id": 1,
            "title": "Chip War: The Fight for the World's Most Critical Technology",
            "author": "Chris Miller",
            "avg_rating": 4.5,
        },
        query_title="Chip War",
        query_author="Chris Miller",
        ocr_confidence=0.95,
    )
    assert tier2 == "high"
    assert needs2 is False


def test_tier_demotes_short_the_x_exact_false_lock():
    """'The Immortal' alone must not Import-confident match a short unrelated catalog title."""
    from app.photo_import_preview import _tier_for_match

    tier, needs, _ = _tier_for_match(
        book={"id": 1906, "title": "The immortal", "author": "Christopher Pike"},
        query_title="The Immortal",
        query_author=None,
        ocr_confidence=0.95,
    )
    assert tier == "low"
    assert needs is True


@pytest.mark.asyncio
async def test_michael_fragment_not_confident_catalog_hit():
    """OCR crumb 'Michael' must not Import-confident match Tony Bradman's Michael."""
    store = _FakeStore(
        [
            {
                "id": 99,
                "title": "Michael",
                "author": "Tony Bradman",
                "avg_rating": 3.5,
            }
        ]
    )
    ocr = OcrResult(
        image_path="x.jpg",
        raw_text="MICHAEL\nOTHER BOOK",
        candidates=[
            OcrTitleCandidate(title="Michael", author=None, confidence=0.9),
            OcrTitleCandidate(title="Chip War", author="Chris Miller", confidence=0.9),
        ],
    )
    # Chip War not in fake store → custom; Michael should not be high confident
    preview = await build_photo_import_preview(store, ocr, cleaner=IdentityCleaner())
    michael = next(r for r in preview.rows if r.ocr_title.casefold() == "michael")
    assert michael.match_tier != "high"
    assert michael.needs_review is True


def test_pair_orphan_author_candidates_attaches_camus():
    from app.photo_import_preview import pair_orphan_author_candidates

    paired = pair_orphan_author_candidates(
        [
            OcrTitleCandidate(title="The Stranger", author=None, confidence=0.92),
            OcrTitleCandidate(title="Albert Camus", author=None, confidence=0.88),
            OcrTitleCandidate(title="Educated", author="Tara Westover", confidence=0.95),
        ]
    )
    stranger = next(c for c in paired if c.title == "The Stranger")
    assert stranger.author == "Albert Camus"
    assert not any(c.title == "Albert Camus" for c in paired)


def test_reclassify_splits_glued_person_name_author():
    from app.photo_import_preview import reclassify_misplaced_author_candidates

    out = reclassify_misplaced_author_candidates(
        [
            OcrTitleCandidate(title="The Stranger", author=None, confidence=0.9),
            OcrTitleCandidate(
                title="Albert Camus", author="Tara Westover", confidence=0.9
            ),
        ]
    )
    assert any(c.title == "Albert Camus" and not c.author for c in out)
    assert any(c.title == "Tara Westover" and not c.author for c in out)
    assert any(c.title == "The Stranger" for c in out)


def test_tier_demotes_ambiguous_multi_author_title():
    from app.photo_import_preview import _tier_for_match

    book = {"id": 1, "title": "The Stranger", "author": "Harlan Coben", "avg_rating": 4.0}
    tier, needs, _ = _tier_for_match(
        book=book,
        query_title="The Stranger",
        query_author=None,
        ocr_confidence=0.95,
        title_author_ambiguous=True,
    )
    assert tier != "high"
    assert needs is True


@pytest.mark.asyncio
async def test_ambiguous_title_never_confident_without_author():
    """Same title, multiple catalog authors, no OCR author → needs a look."""
    store = _FakeStore(
        [
            {"id": 1, "title": "The Stranger", "author": "Harlan Coben", "avg_rating": 4.1},
            {"id": 2, "title": "The Stranger", "author": "Albert Camus", "avg_rating": 4.0},
        ]
    )
    ocr = OcrResult(
        image_path="x.jpg",
        raw_text="THE STRANGER",
        candidates=[OcrTitleCandidate(title="The Stranger", author=None, confidence=0.95)],
    )
    preview = await build_photo_import_preview(store, ocr, cleaner=IdentityCleaner())
    row = preview.rows[0]
    assert row.match_tier != "high"
    assert row.needs_review is True


@pytest.mark.asyncio
async def test_orphan_author_pairing_resolves_camus_not_coben():
    store = _FakeStore(
        [
            {"id": 1, "title": "The Stranger", "author": "Harlan Coben", "avg_rating": 4.1},
            {"id": 2, "title": "The Stranger", "author": "Albert Camus", "avg_rating": 4.0},
        ]
    )
    ocr = OcrResult(
        image_path="x.jpg",
        raw_text="THE STRANGER\nALBERT CAMUS",
        candidates=[
            OcrTitleCandidate(title="The Stranger", author=None, confidence=0.92),
            OcrTitleCandidate(title="Albert Camus", author=None, confidence=0.88),
        ],
    )
    preview = await build_photo_import_preview(store, ocr, cleaner=IdentityCleaner())
    # Orphan author should be consumed; one row with Camus
    stranger_rows = [r for r in preview.rows if r.ocr_title == "The Stranger"]
    assert len(stranger_rows) == 1
    assert stranger_rows[0].ocr_author == "Albert Camus"
    assert stranger_rows[0].catalog_book_id == 2
    assert stranger_rows[0].match_tier == "high"


@pytest.mark.asyncio
async def test_camus_glued_to_westover_still_pairs_stranger():
    """Shelf OCR: Albert Camus title + Tara Westover glued author, far from Stranger."""
    store = _FakeStore(
        [
            {"id": 1, "title": "The Stranger", "author": "Harlan Coben", "avg_rating": 4.1},
            {"id": 2, "title": "The Stranger", "author": "Albert Camus", "avg_rating": 4.0},
            {"id": 3, "title": "Educated", "author": "Tara Westover", "avg_rating": 4.5},
            {"id": 4, "title": "Civilization", "author": "Someone Else", "avg_rating": 3.0},
        ]
    )
    ocr = OcrResult(
        image_path="x.jpg",
        raw_text="...",
        candidates=[
            OcrTitleCandidate(title="The Stranger", author=None, confidence=0.9),
            OcrTitleCandidate(title="Pad filler A", author=None, confidence=0.5),
            OcrTitleCandidate(title="Pad filler B", author=None, confidence=0.5),
            OcrTitleCandidate(title="Pad filler C", author=None, confidence=0.5),
            OcrTitleCandidate(title="Pad filler D", author=None, confidence=0.5),
            OcrTitleCandidate(title="Pad filler E", author=None, confidence=0.5),
            OcrTitleCandidate(title="Civilization", author=None, confidence=0.8),
            OcrTitleCandidate(title="Educated", author=None, confidence=0.9),
            OcrTitleCandidate(
                title="Albert Camus", author="Tara Westover", confidence=0.9
            ),
            OcrTitleCandidate(title="Barbara Kingsolver", author=None, confidence=0.7),
        ],
    )
    preview = await build_photo_import_preview(store, ocr, cleaner=IdentityCleaner())
    stranger = next(r for r in preview.rows if r.ocr_title == "The Stranger")
    assert stranger.ocr_author == "Albert Camus"
    assert stranger.catalog_book_id == 2
    assert stranger.match_tier == "high"
    # Camus must not remain as its own custom title row
    assert not any(r.ocr_title == "Albert Camus" for r in preview.rows)
    # Kingsolver must not glue onto Civilization via blind proximity
    civ = next((r for r in preview.rows if r.ocr_title == "Civilization"), None)
    if civ is not None:
        assert (civ.ocr_author or "").casefold() != "barbara kingsolver"
