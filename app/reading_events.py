"""Append-only reading memory events (M1.7a Phase 2)."""

from __future__ import annotations

from typing import Any, Literal

from app.store import Store

ReadSource = Literal["import", "chat"]

EVENT_IMPORTED = "imported"
EVENT_ADDED_TO_TBR = "added_to_tbr"
EVENT_FINISHED = "finished"
EVENT_ABANDONED = "abandoned"
EVENT_NOTE = "note"
EVENT_RECOMMENDED_BY_FRIEND = "recommended_by_friend"
EVENT_DISCUSSION = "discussion"
EVENT_PHOTO_IMPORT = "photo_import"


def event_type_for_read(*, source: ReadSource, rating: int | None) -> str:
    if rating == 2:
        return EVENT_ABANDONED
    if source == "import":
        return EVENT_IMPORTED
    return EVENT_FINISHED


def build_event_metadata(
    *,
    rating: int | None = None,
    import_batch_id: str | None = None,
    **extra: Any,
) -> dict[str, Any] | None:
    meta: dict[str, Any] = {}
    if rating is not None:
        meta["rating"] = rating
    if import_batch_id:
        meta["import_batch_id"] = import_batch_id
    meta.update(extra)
    return meta or None


async def _labels_for_event(
    store: Store,
    *,
    book_id: int | None,
    custom_title: str | None,
    custom_author: str | None,
) -> tuple[str | None, str | None]:
    """Denormalize catalog title/author onto events for readable queries."""
    title = (custom_title or "").strip() or None
    author = (custom_author or "").strip() or None
    if book_id is not None and not title:
        book = await store.get_book_by_id(book_id)
        if book:
            title = book.get("title") or title
            author = author or book.get("author")
    return title, author


async def append_read_event(
    store: Store,
    phone: str,
    *,
    source: ReadSource,
    book_id: int | None = None,
    custom_title: str | None = None,
    custom_author: str | None = None,
    read_note: str | None = None,
    rating: int | None = None,
    import_batch_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    created_at: str | None = None,
) -> int:
    event_type = event_type_for_read(source=source, rating=rating)
    title, author = await _labels_for_event(
        store,
        book_id=book_id,
        custom_title=custom_title,
        custom_author=custom_author,
    )
    extra = dict(metadata or {})
    batch = import_batch_id or extra.pop("import_batch_id", None)
    extra.pop("import_batch_id", None)
    return await store.append_reading_event(
        phone,
        event_type=event_type,
        book_id=book_id,
        custom_title=title,
        custom_author=author,
        event_text=read_note,
        metadata=build_event_metadata(
            rating=rating,
            import_batch_id=batch,
            **extra,
        ),
        created_at=(created_at or "").strip() or None,
    )


async def append_want_event(
    store: Store,
    phone: str,
    *,
    source: ReadSource,
    book_id: int | None = None,
    custom_title: str | None = None,
    custom_author: str | None = None,
    want_note: str | None = None,
    import_batch_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> int:
    title, author = await _labels_for_event(
        store,
        book_id=book_id,
        custom_title=custom_title,
        custom_author=custom_author,
    )
    extra = dict(metadata or {})
    batch = import_batch_id or extra.pop("import_batch_id", None)
    extra.pop("import_batch_id", None)
    return await store.append_reading_event(
        phone,
        event_type=EVENT_ADDED_TO_TBR,
        book_id=book_id,
        custom_title=title,
        custom_author=author,
        event_text=want_note,
        metadata=build_event_metadata(
            import_batch_id=batch,
            **extra,
        ),
    )


async def append_friend_rec_event(
    store: Store,
    phone: str,
    *,
    sender_phone: str,
    sender_name: str,
    book_id: int | None = None,
    custom_title: str | None = None,
    custom_author: str | None = None,
    message: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> int:
    title, author = await _labels_for_event(
        store,
        book_id=book_id,
        custom_title=custom_title,
        custom_author=custom_author,
    )
    extra = dict(metadata or {})
    return await store.append_reading_event(
        phone,
        event_type=EVENT_RECOMMENDED_BY_FRIEND,
        book_id=book_id,
        custom_title=title,
        custom_author=author,
        event_text=message,
        metadata=build_event_metadata(
            sender_phone=sender_phone,
            sender_name=sender_name.strip() or None,
            **extra,
        ),
    )
