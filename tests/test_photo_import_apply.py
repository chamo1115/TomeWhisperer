"""M1.9 Slice C — confirm preview → want/read + saved image.

M1.91 Phase B — provenance notes + source_type on title events.
"""

from __future__ import annotations

import json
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


def _meta(event: dict) -> dict:
    meta = event.get("metadata") or {}
    if isinstance(meta, str):
        meta = json.loads(meta)
    return meta


def _preview(
    *rows: PhotoImportPreviewRow,
    image_path: str = "cover.jpg",
    screenshot_kind: str = "none",
) -> PhotoImportPreview:
    return PhotoImportPreview(
        image_path=image_path,
        rows=list(rows),
        cleaner_name="identity",
        screenshot_kind=screenshot_kind,
    )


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
    meta = _meta(photo)
    assert meta.get("target") == "want"
    assert meta.get("import_batch_id") == result.import_batch_id
    assert meta.get("source_type") == "photo"
    tbr = next(e for e in events if e["event_type"] == EVENT_ADDED_TO_TBR)
    assert _meta(tbr).get("source_type") == "photo"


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


@pytest.mark.asyncio
async def test_provenance_note_and_screenshot_metadata(test_store, tmp_path: Path):
    img = tmp_path / "booktok.jpg"
    img.write_bytes(b"shot")
    phone = "test:photo_prov"
    preview = _preview(
        _row("The Martian", book_id=1, author="Andy Weir", catalog_title="The Martian"),
        image_path=str(img),
        screenshot_kind="tiktok",
    )
    result = await apply_photo_import_preview(
        test_store,
        phone,
        preview,
        confirm=True,
        uploads_root=tmp_path / "uploads",
        source_label="BookTok",
        reason="Said it changed how she thinks about startups",
    )
    assert result.source_type == "screenshot"
    assert result.reason_note
    assert "BookTok" in result.reason_note
    assert "startups" in result.reason_note

    wants = await test_store.get_want_list(phone)
    martian = next(w for w in wants if w["title"] == "The Martian")
    assert martian.get("want_note")
    assert "via BookTok" in martian["want_note"]
    assert "myself" not in (martian["want_note"] or "").casefold()

    events = await test_store.get_reading_events(phone)
    tbr = next(e for e in events if e["event_type"] == EVENT_ADDED_TO_TBR)
    meta = _meta(tbr)
    assert meta.get("source_type") == "screenshot"
    assert meta.get("source_label") == "BookTok"
    assert "source_person" not in meta
    assert meta.get("import_batch_id") == result.import_batch_id
    assert meta.get("saved_image_path")
    assert meta.get("screenshot_kind") == "tiktok"
    assert tbr.get("event_text") == result.reason_note

    photo = next(e for e in events if e["event_type"] == EVENT_PHOTO_IMPORT)
    assert _meta(photo).get("source_type") == "screenshot"


@pytest.mark.asyncio
async def test_provenance_person_on_shelf_photo(test_store, tmp_path: Path):
    img = tmp_path / "shelf.jpg"
    img.write_bytes(b"s")
    phone = "test:photo_person"
    preview = _preview(
        _row("Dune", book_id=3, author="Frank Herbert", catalog_title="Dune"),
        image_path=str(img),
    )
    result = await apply_photo_import_preview(
        test_store,
        phone,
        preview,
        target="read",
        confirm=True,
        uploads_root=tmp_path / "uploads",
        source_person="Ryan",
        reason="Bookstore find",
    )
    assert result.source_type == "photo"
    reads = await test_store.get_read_list(phone)
    dune = next(r for r in reads if r["title"] == "Dune")
    assert "Recommended by Ryan" in (dune.get("read_note") or "")
    events = await test_store.get_reading_events(phone)
    imported = next(e for e in events if e["event_type"] == EVENT_IMPORTED)
    assert _meta(imported).get("source_person") == "Ryan"
    assert _meta(imported).get("source_type") == "photo"


@pytest.mark.asyncio
async def test_want_photo_appends_note_when_already_read(test_store, tmp_path: Path):
    """M1.91b.5 — photo Why still grows memory on already-read titles."""
    img = tmp_path / "cover.jpg"
    img.write_bytes(b"anna")
    phone = "test:photo_already_read"
    await test_store.add_to_read_list(
        phone, 1, read_note="also incredible"
    )
    preview = _preview(
        _row("The Martian", book_id=1, author="Andy Weir", catalog_title="The Martian"),
        image_path=str(img),
    )
    result = await apply_photo_import_preview(
        test_store,
        phone,
        preview,
        target="want",
        confirm=True,
        uploads_root=tmp_path / "uploads",
        reason="airport bookstore haul — denseness weekend",
    )
    assert result.added == []
    assert result.already_read == ["The Martian"]
    assert result.already_read_notes_kept == ["The Martian"]
    assert result.notes_saved == 1

    reads = await test_store.get_read_list(phone)
    row = next(r for r in reads if "Martian" in (r.get("title") or ""))
    note = row.get("read_note") or ""
    assert "also incredible" in note
    assert "airport bookstore haul" in note

    wants = await test_store.get_want_list(phone)
    assert not any("Martian" in (w.get("title") or "") for w in wants)

    from app.photo_import_telegram import format_photo_import_apply_reply

    reply = format_photo_import_apply_reply(result)
    assert "kept your note" in reply.casefold()
    assert "airport bookstore haul" in reply
    assert "couldn't save that why" not in reply.casefold()


@pytest.mark.asyncio
async def test_read_target_appends_note_when_already_on_read(test_store, tmp_path: Path):
    img = tmp_path / "cover.jpg"
    img.write_bytes(b"r")
    phone = "test:photo_reread_note"
    await test_store.add_to_read_list(phone, 3, read_note="first pass")
    preview = _preview(
        _row("Dune", book_id=3, author="Frank Herbert", catalog_title="Dune"),
        image_path=str(img),
    )
    result = await apply_photo_import_preview(
        test_store,
        phone,
        preview,
        target="read",
        confirm=True,
        uploads_root=tmp_path / "uploads",
        reason="re-read for nostalgia",
    )
    assert result.already_on_list == ["Dune"]
    assert result.notes_saved == 1
    reads = await test_store.get_read_list(phone)
    dune = next(r for r in reads if r["title"] == "Dune")
    assert "first pass" in (dune.get("read_note") or "")
    assert "nostalgia" in (dune.get("read_note") or "")
