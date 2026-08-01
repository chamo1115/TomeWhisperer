"""M1.9 Slice C — confirm preview → want/read + saved image."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.photo_import_apply import (
    apply_photo_import_preview,
    save_photo_ingest_image,
    sanitize_photo_user_id,
    select_preview_rows_for_import,
)
from app.photo_import_preview import PhotoImportPreview, PhotoImportPreviewRow
from app.reading_events import EVENT_ADDED_TO_TBR, EVENT_IMPORTED, EVENT_PHOTO_IMPORT


def _preview(*rows: PhotoImportPreviewRow, image_path: str = "cover.jpg") -> PhotoImportPreview:
    return PhotoImportPreview(image_path=image_path, rows=list(rows), cleaner_name="identity")


def _row(
    title: str,
    *,
    author: str | None = None,
    book_id: int | None = None,
    catalog_title: str | None = None,
    needs_review: bool = False,
    tier: str = "high",
) -> PhotoImportPreviewRow:
    return PhotoImportPreviewRow(
        ocr_title=title,
        ocr_author=author,
        ocr_confidence=0.9,
        match_tier=tier if book_id else "custom",
        needs_review=needs_review if book_id else True,
        catalog_book_id=book_id,
        catalog_title=catalog_title or (title if book_id else None),
        catalog_author=author if book_id else None,
        match_score=0.95 if book_id else None,
    )


def test_sanitize_and_save_image(tmp_path: Path):
    src = tmp_path / "shot.jpg"
    src.write_bytes(b"fake-image-bytes")
    user = "tg:123/../evil"
    assert ".." not in sanitize_photo_user_id(user)
    dest = save_photo_ingest_image(src, user, uploads_root=tmp_path / "uploads")
    assert dest.is_file()
    assert dest.read_bytes() == b"fake-image-bytes"
    assert dest.parent.name.startswith("tg:123")


def test_select_skips_needs_review_by_default():
    preview = _preview(
        _row("Chip War", book_id=1, author="Chris Miller"),
        _row("Junk", needs_review=True, tier="custom"),
    )
    selected, skipped = select_preview_rows_for_import(preview)
    assert [r.ocr_title for r in selected] == ["Chip War"]
    assert skipped == ["Junk"]

    selected_all, skipped_all = select_preview_rows_for_import(
        preview, include_needs_review=True
    )
    assert len(selected_all) == 2
    assert skipped_all == []


@pytest.mark.asyncio
async def test_apply_requires_confirm(test_store, tmp_path: Path):
    img = tmp_path / "cover.jpg"
    img.write_bytes(b"x")
    preview = _preview(
        _row("The Martian", book_id=1, author="Andy Weir"),
        image_path=str(img),
    )
    dry = await apply_photo_import_preview(
        test_store,
        "test:photo_slice_c",
        preview,
        confirm=False,
        uploads_root=tmp_path / "uploads",
    )
    assert dry.confirmed is False
    assert dry.error == "confirm_required"
    assert dry.added == ["The Martian"]
    wants = await test_store.get_want_list("test:photo_slice_c")
    assert wants == []


@pytest.mark.asyncio
async def test_confirm_want_writes_list_events_and_image(test_store, tmp_path: Path):
    img = tmp_path / "cover.jpg"
    img.write_bytes(b"jpeg-bytes")
    phone = "test:photo_slice_c"
    preview = _preview(
        _row("The Martian", book_id=1, author="Andy Weir", catalog_title="The Martian"),
        _row("Mystery Fragment", needs_review=True),
        image_path=str(img),
    )
    result = await apply_photo_import_preview(
        test_store,
        phone,
        preview,
        target="want",
        confirm=True,
        uploads_root=tmp_path / "uploads",
    )
    assert result.confirmed is True
    assert result.error is None
    assert "The Martian" in result.added
    assert "Mystery Fragment" in result.skipped_review
    assert result.saved_image_path
    assert Path(result.saved_image_path).is_file()

    wants = await test_store.get_want_list(phone)
    titles = {w["title"] for w in wants}
    assert "The Martian" in titles

    events = await test_store.get_reading_events(phone)
    types = [e["event_type"] for e in events]
    assert EVENT_PHOTO_IMPORT in types
    assert EVENT_ADDED_TO_TBR in types
    photo = next(e for e in events if e["event_type"] == EVENT_PHOTO_IMPORT)
    meta = photo.get("metadata") or {}
    if isinstance(meta, str):
        import json

        meta = json.loads(meta)
    assert meta.get("target") == "want"
    assert meta.get("import_batch_id") == result.import_batch_id


@pytest.mark.asyncio
async def test_confirm_read_and_custom(test_store, tmp_path: Path):
    img = tmp_path / "shelf.jpg"
    img.write_bytes(b"y")
    phone = "test:photo_read"
    preview = _preview(
        _row("Dune", book_id=3, author="Frank Herbert", catalog_title="Dune"),
        _row("Local Zine", author="Anon", needs_review=True),
        image_path=str(img),
    )
    result = await apply_photo_import_preview(
        test_store,
        phone,
        preview,
        target="read",
        confirm=True,
        include_needs_review=True,
        uploads_root=tmp_path / "uploads",
    )
    assert "Dune" in result.added
    assert "Local Zine" in result.custom_added

    reads = await test_store.get_read_list(phone)
    titles = {r["title"] for r in reads}
    assert "Dune" in titles
    assert "Local Zine" in titles

    events = await test_store.get_reading_events(phone)
    assert any(e["event_type"] == EVENT_IMPORTED for e in events)
    assert any(e["event_type"] == EVENT_PHOTO_IMPORT for e in events)


@pytest.mark.asyncio
async def test_idempotent_second_confirm(test_store, tmp_path: Path):
    img = tmp_path / "cover.jpg"
    img.write_bytes(b"z")
    phone = "test:photo_idem"
    preview = _preview(
        _row("Project Hail Mary", book_id=2, catalog_title="Project Hail Mary"),
        image_path=str(img),
    )
    first = await apply_photo_import_preview(
        test_store, phone, preview, confirm=True, uploads_root=tmp_path / "u1"
    )
    second = await apply_photo_import_preview(
        test_store, phone, preview, confirm=True, uploads_root=tmp_path / "u2"
    )
    assert first.added == ["Project Hail Mary"]
    assert second.already_on_list == ["Project Hail Mary"]
    assert second.added == []
