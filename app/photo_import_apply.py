"""M1.9 Slice C — confirm preview → save image + persist want/read lists.

Does not run recommend / retrieve. Telegram confirm UX is Slice D.
"""

from __future__ import annotations

import re
import shutil
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

from app.paste_import import MAX_IMPORT_TITLES
from app.photo_import_preview import PhotoImportPreview, PhotoImportPreviewRow
from app.reading_events import (
    EVENT_PHOTO_IMPORT,
    append_read_event,
    append_want_event,
    build_event_metadata,
)
from app.store import Store

PhotoImportTarget = Literal["want", "read"]

_DEFAULT_UPLOADS = Path(__file__).resolve().parents[1] / "data" / "uploads" / "photo_ingest"
_SAFE_USER_RE = re.compile(r"[^A-Za-z0-9._:@+-]+")


@dataclass
class PhotoImportApplyResult:
    confirmed: bool
    target: PhotoImportTarget
    import_batch_id: str | None = None
    saved_image_path: str | None = None
    added: list[str] = field(default_factory=list)
    custom_added: list[str] = field(default_factory=list)
    already_on_list: list[str] = field(default_factory=list)
    already_read: list[str] = field(default_factory=list)
    skipped_review: list[str] = field(default_factory=list)
    selected_count: int = 0
    photo_event_id: int | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def photo_ingest_uploads_root(root: Path | None = None) -> Path:
    return Path(root) if root is not None else _DEFAULT_UPLOADS


def sanitize_photo_user_id(user_id: str) -> str:
    raw = (user_id or "").strip() or "anonymous"
    cleaned = _SAFE_USER_RE.sub("_", raw)
    cleaned = cleaned.replace("..", "_")
    return cleaned[:120] or "anonymous"


def save_photo_ingest_image(
    source_path: str | Path,
    user_id: str,
    *,
    uploads_root: Path | None = None,
) -> Path:
    """Copy original image under data/uploads/photo_ingest/{user_id}/{uuid}{ext}."""
    src = Path(source_path)
    if not src.is_file():
        raise FileNotFoundError(f"photo not found: {src}")
    dest_dir = photo_ingest_uploads_root(uploads_root) / sanitize_photo_user_id(user_id)
    dest_dir.mkdir(parents=True, exist_ok=True)
    ext = src.suffix.lower() if src.suffix else ".jpg"
    if ext not in {".jpg", ".jpeg", ".png", ".webp", ".heic", ".gif"}:
        ext = ".jpg"
    dest = dest_dir / f"{uuid.uuid4().hex}{ext}"
    shutil.copy2(src, dest)
    return dest


def select_preview_rows_for_import(
    preview: PhotoImportPreview,
    *,
    include_needs_review: bool = False,
    row_indices: list[int] | None = None,
    max_rows: int = MAX_IMPORT_TITLES,
) -> tuple[list[PhotoImportPreviewRow], list[str]]:
    """Pick rows to import. Default: skip needs_review (low / custom).

    Returns (selected_rows, skipped_review_titles).
    """
    rows = list(preview.rows or [])
    skipped: list[str] = []

    if row_indices is not None:
        chosen: list[PhotoImportPreviewRow] = []
        for i in row_indices:
            if 0 <= i < len(rows):
                chosen.append(rows[i])
        return chosen[:max_rows], skipped

    selected: list[PhotoImportPreviewRow] = []
    for row in rows:
        if row.needs_review and not include_needs_review:
            skipped.append(row.catalog_title or row.ocr_title)
            continue
        selected.append(row)
    return selected[:max_rows], skipped


def _display_title(row: PhotoImportPreviewRow) -> str:
    return (row.catalog_title or row.ocr_title or "").strip()


async def apply_photo_import_preview(
    store: Store,
    user_id: str,
    preview: PhotoImportPreview,
    *,
    target: PhotoImportTarget = "want",
    confirm: bool = False,
    include_needs_review: bool = False,
    row_indices: list[int] | None = None,
    uploads_root: Path | None = None,
    save_image: bool = True,
) -> PhotoImportApplyResult:
    """Persist an approved photo-import preview.

    Requires ``confirm=True``. Does not call recommend/retrieve.
    """
    if preview.error:
        return PhotoImportApplyResult(
            confirmed=False,
            target=target,
            error=preview.error,
        )
    if not confirm:
        selected, skipped = select_preview_rows_for_import(
            preview,
            include_needs_review=include_needs_review,
            row_indices=row_indices,
        )
        return PhotoImportApplyResult(
            confirmed=False,
            target=target,
            selected_count=len(selected),
            skipped_review=skipped,
            error="confirm_required",
            added=[_display_title(r) for r in selected],
        )

    selected, skipped = select_preview_rows_for_import(
        preview,
        include_needs_review=include_needs_review,
        row_indices=row_indices,
    )
    batch_id = str(uuid.uuid4())
    result = PhotoImportApplyResult(
        confirmed=True,
        target=target,
        import_batch_id=batch_id,
        selected_count=len(selected),
        skipped_review=skipped,
    )

    saved_path: Path | None = None
    if save_image and preview.image_path:
        try:
            saved_path = save_photo_ingest_image(
                preview.image_path,
                user_id,
                uploads_root=uploads_root,
            )
            result.saved_image_path = str(saved_path)
        except OSError as exc:
            result.error = f"image_save_failed:{exc}"
            return result

    if target == "want":
        await _apply_want_rows(store, user_id, selected, batch_id, result)
    else:
        await _apply_read_rows(store, user_id, selected, batch_id, result)

    result.photo_event_id = await store.append_reading_event(
        user_id,
        event_type=EVENT_PHOTO_IMPORT,
        event_text=(
            f"Photo import ({target}): {len(result.added)} added, "
            f"{len(result.skipped_review)} skipped review"
        ),
        metadata=build_event_metadata(
            import_batch_id=batch_id,
            source_image=preview.image_path,
            saved_image_path=result.saved_image_path,
            target=target,
            added_count=len(result.added),
            custom_count=len(result.custom_added),
            skipped_review_count=len(result.skipped_review),
            already_on_list_count=len(result.already_on_list),
            cleaner_name=preview.cleaner_name,
        ),
    )
    return result


async def _apply_want_rows(
    store: Store,
    phone: str,
    rows: list[PhotoImportPreviewRow],
    batch_id: str,
    result: PhotoImportApplyResult,
) -> None:
    for row in rows:
        title = _display_title(row)
        author = (row.catalog_author or row.ocr_author or None)
        if row.catalog_book_id is not None:
            status = await store.add_to_want_list(phone, int(row.catalog_book_id))
            if status == "on_read_list":
                result.already_read.append(title)
                continue
            if status == "already_want":
                result.already_on_list.append(title)
                continue
            result.added.append(title)
            await append_want_event(
                store,
                phone,
                source="import",
                book_id=int(row.catalog_book_id),
                import_batch_id=batch_id,
            )
            continue

        # Custom / unmatched OCR title
        search_title = (row.ocr_title or title).strip()
        if await store.has_want_title(phone, search_title, author):
            result.already_on_list.append(search_title)
            continue
        await store.add_custom_want(phone, search_title, author)
        result.custom_added.append(search_title)
        result.added.append(search_title)
        await append_want_event(
            store,
            phone,
            source="import",
            custom_title=search_title,
            custom_author=author,
            import_batch_id=batch_id,
        )


async def _apply_read_rows(
    store: Store,
    phone: str,
    rows: list[PhotoImportPreviewRow],
    batch_id: str,
    result: PhotoImportApplyResult,
) -> None:
    for row in rows:
        title = _display_title(row)
        author = (row.catalog_author or row.ocr_author or None)
        if row.catalog_book_id is not None:
            book_id = int(row.catalog_book_id)
            if await store.is_on_read_list(phone, book_id):
                result.already_on_list.append(title)
                continue
            newly, _ = await store.add_to_read_list(phone, book_id)
            if not newly:
                result.already_on_list.append(title)
                continue
            result.added.append(title)
            await append_read_event(
                store,
                phone,
                source="import",
                book_id=book_id,
                import_batch_id=batch_id,
            )
            continue

        search_title = (row.ocr_title or title).strip()
        if await store.has_read_title(phone, search_title, author):
            result.already_on_list.append(search_title)
            continue
        added_new = await store.add_custom_read(phone, search_title, author)
        if not added_new:
            result.already_on_list.append(search_title)
            continue
        result.custom_added.append(search_title)
        result.added.append(search_title)
        await append_read_event(
            store,
            phone,
            source="import",
            custom_title=search_title,
            custom_author=author,
            import_batch_id=batch_id,
        )
