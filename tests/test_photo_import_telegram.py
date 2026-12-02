"""M1.9 Slice D — Telegram photo import (preview + confirm, no live Telegram)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.pending_photo_import import (
    clear_pending_photo_import,
    get_pending_photo_import,
    set_pending_photo_import,
)
from app.photo_import_preview import PhotoImportPreview, PhotoImportPreviewRow
from app.photo_import_apply import PhotoImportApplyResult
from app.photo_import_telegram import (
    apply_pending_photo_import_action,
    extract_image_file_id,
    extract_photo_message,
    format_photo_import_apply_reply,
    format_photo_import_preview_message,
    format_why_save_prompt,
    handle_pending_photo_reason_reply,
    looks_like_photo_import_reply,
    looks_like_photo_reason_skip,
    looks_like_use_photo_caption,
    parse_photo_import_callback,
    photo_import_callback_data,
    photo_import_inline_keyboard,
    resolve_photo_import_text_action,
)
from app.reading_events import EVENT_PHOTO_IMPORT
from app.telegram_handlers import process_telegram_update

pytestmark = pytest.mark.usefixtures("bind_stores")


def _row(
    title: str,
    *,
    book_id: int | None = None,
    needs_review: bool = False,
    author: str | None = None,
) -> PhotoImportPreviewRow:
    return PhotoImportPreviewRow(
        ocr_title=title,
        ocr_author=author,
        ocr_confidence=0.9,
        match_tier="high" if book_id and not needs_review else ("low" if book_id else "custom"),
        needs_review=needs_review if book_id else True,
        catalog_book_id=book_id,
        catalog_title=title if book_id else None,
        catalog_author=author if book_id else None,
        match_score=0.9 if book_id else None,
    )


def test_extract_photo_and_document():
    photo_update = {
        "message": {
            "chat": {"id": 99},
            "photo": [
                {"file_id": "small", "width": 90},
                {"file_id": "large", "width": 1280},
            ],
        }
    }
    assert extract_photo_message(photo_update)[0] == 99
    assert extract_image_file_id(photo_update["message"]) == ("large", ".jpg")

    doc_update = {
        "message": {
            "chat": {"id": 7},
            "document": {
                "file_id": "doc1",
                "mime_type": "image/png",
                "file_name": "shelf.png",
            },
        }
    }
    assert extract_image_file_id(doc_update["message"]) == ("doc1", ".png")

    text_only = {"message": {"chat": {"id": 1}, "text": "hi"}}
    assert extract_photo_message(text_only) is None


def test_callback_and_text_actions():
    assert parse_photo_import_callback(photo_import_callback_data("import")) == "import"
    assert parse_photo_import_callback(photo_import_callback_data("import_all")) == "import_all"
    assert parse_photo_import_callback(photo_import_callback_data("skip")) == "skip"
    assert parse_photo_import_callback("whisper_tbr:x") is None

    assert looks_like_photo_import_reply("Import")
    assert looks_like_photo_import_reply("import all")
    assert looks_like_photo_import_reply("skip")
    assert looks_like_photo_import_reply("1, 4, 6")
    assert looks_like_photo_import_reply("1-7")
    assert looks_like_photo_import_reply("import 1-7, 10")
    assert looks_like_photo_import_reply("import 1 4")
    assert not looks_like_photo_import_reply("what should I read")
    assert resolve_photo_import_text_action("Import all") == "import_all"
    assert resolve_photo_import_text_action("cancel") == "skip"
    assert resolve_photo_import_text_action("1, 4") == "pick"
    assert resolve_photo_import_text_action("1-3") == "pick"

    from app.photo_import_telegram import (
        parse_photo_import_row_picks,
        resolve_photo_import_command,
        sort_preview_rows_for_display,
    )

    assert parse_photo_import_row_picks("1, 4, 6") == [0, 3, 5]
    assert parse_photo_import_row_picks("1-3") == [0, 1, 2]
    assert parse_photo_import_row_picks("1-3, 5") == [0, 1, 2, 4]
    assert parse_photo_import_row_picks("add 2") == [1]
    assert parse_photo_import_row_picks("import") is None
    cmd = resolve_photo_import_command("1, 3")
    assert cmd is not None and cmd.action == "pick" and cmd.row_indices == [0, 2]

    sorted_rows = sort_preview_rows_for_display(
        [
            _row("Custom Junk", needs_review=True),
            _row("Needs Look", book_id=2, needs_review=True),
            _row("Confident", book_id=1),
        ]
    )
    assert [r.ocr_title for r in sorted_rows] == ["Confident", "Needs Look", "Custom Junk"]


def test_preview_copy_and_keyboard():
    preview = PhotoImportPreview(
        image_path="x.jpg",
        rows=[
            _row("Mystery Fragment", needs_review=True),
            _row("The Martian", book_id=1, author="Andy Weir"),
            _row("Low Match", book_id=3, needs_review=True, author="Frank Herbert"),
        ],
    )
    text = format_photo_import_preview_message(preview)
    assert "Found **3**" in text
    assert "**Confident**" in text
    assert "**Needs a look**" in text
    assert "**Custom / unclear**" in text
    # Sorted: confident first
    martian_pos = text.index("The Martian")
    low_pos = text.index("Low Match")
    junk_pos = text.index("Mystery Fragment")
    assert martian_pos < low_pos < junk_pos
    assert "_(confident)_" in text
    assert "1-" in text or "range" in text.lower()
    assert "Tip:" in text or "paste the title" in text.lower()
    kb = photo_import_inline_keyboard(has_review_rows=True)
    flat = [b["callback_data"] for row in kb["inline_keyboard"] for b in row]
    assert photo_import_callback_data("import") in flat
    assert photo_import_callback_data("import_all") in flat
    assert photo_import_callback_data("skip") in flat


def test_apply_reply_uses_reading_memory_language():
    result = PhotoImportApplyResult(
        confirmed=True,
        target="want",
        added=["The Martian"],
        selected_count=1,
        reason_note="via BookTok — loved the vibe",
        source_type="screenshot",
        notes_saved=1,
    )
    text = format_photo_import_apply_reply(result)
    assert "Added 1 book to Reading Memory" in text
    assert "Why: via BookTok" in text


def test_apply_reply_already_read_keeps_note_honest():
    result = PhotoImportApplyResult(
        confirmed=True,
        target="want",
        already_read=["Anna Karenina"],
        already_read_notes_kept=["Anna Karenina"],
        notes_saved=1,
        selected_count=1,
        reason_note="top Russian novels — try Tolstoy after Dostoevsky",
        source_type="photo",
    )
    text = format_photo_import_apply_reply(result)
    assert "already read" in text.casefold()
    assert "kept your note" in text.casefold()
    assert "Why: top Russian novels" in text
    assert "Only saved personal notes" not in text


@pytest.mark.asyncio
async def test_pick_specific_row_indices(test_store, tmp_path: Path):
    phone = "tg:pick1"
    img = tmp_path / "shelf.jpg"
    img.write_bytes(b"pick")
    preview = PhotoImportPreview(
        image_path=str(img),
        rows=[
            _row("Junk A", needs_review=True),
            _row("The Martian", book_id=1, author="Andy Weir"),
            _row("Junk B", needs_review=True),
            _row("Dune", book_id=3, author="Frank Herbert"),
        ],
    )
    await set_pending_photo_import(test_store, phone, preview=preview)
    # Pick display numbers 2 and 4 → indices 1 and 3
    reply, cleared = await apply_pending_photo_import_action(
        test_store,
        phone,
        "pick",
        row_indices=[1, 3],
        uploads_root=tmp_path / "uploads",
        ask_reason=False,
    )
    assert cleared is True
    wants = await test_store.get_want_list(phone)
    titles = {w["title"] for w in wants}
    assert "The Martian" in titles
    assert "Dune" in titles
    assert not any("Junk" in t for t in titles)
    assert "Reading Memory" in reply


@pytest.mark.asyncio
async def test_pending_roundtrip_and_skip(test_store, tmp_path: Path):
    phone = "tg:4242"
    img = tmp_path / "cover.jpg"
    img.write_bytes(b"bytes")
    preview = PhotoImportPreview(
        image_path=str(img),
        rows=[_row("The Martian", book_id=1)],
    )
    await set_pending_photo_import(test_store, phone, preview=preview)
    pending = await get_pending_photo_import(test_store, phone)
    assert pending is not None
    assert pending["preview"]["rows"][0]["ocr_title"] == "The Martian"

    reply, cleared = await apply_pending_photo_import_action(
        test_store, phone, "skip", uploads_root=tmp_path / "uploads"
    )
    assert cleared is True
    assert "Skipped" in reply
    assert await get_pending_photo_import(test_store, phone) is None


@pytest.mark.asyncio
async def test_confirm_import_writes_want(test_store, tmp_path: Path):
    phone = "tg:5555"
    img = tmp_path / "cover.jpg"
    img.write_bytes(b"jpeg")
    preview = PhotoImportPreview(
        image_path=str(img),
        rows=[
            _row("The Martian", book_id=1, author="Andy Weir"),
            _row("Junk", needs_review=True),
        ],
    )
    await set_pending_photo_import(test_store, phone, preview=preview)
    reply, cleared = await apply_pending_photo_import_action(
        test_store,
        phone,
        "import",
        uploads_root=tmp_path / "uploads",
        ask_reason=False,
    )
    assert cleared is True
    assert "Reading Memory" in reply
    wants = await test_store.get_want_list(phone)
    assert any(w["title"] == "The Martian" for w in wants)
    events = await test_store.get_reading_events(phone)
    assert any(e["event_type"] == EVENT_PHOTO_IMPORT for e in events)
    # Junk skipped by default
    assert not any("Junk" in (w.get("title") or "") for w in wants)


@pytest.mark.asyncio
async def test_import_all_includes_custom(test_store, tmp_path: Path):
    phone = "tg:6666"
    img = tmp_path / "shelf.jpg"
    img.write_bytes(b"y")
    preview = PhotoImportPreview(
        image_path=str(img),
        rows=[
            _row("Dune", book_id=3, author="Frank Herbert"),
            _row("Local Zine", author="Anon", needs_review=True),
        ],
    )
    await set_pending_photo_import(test_store, phone, preview=preview)
    await apply_pending_photo_import_action(
        test_store,
        phone,
        "import_all",
        uploads_root=tmp_path / "uploads",
        ask_reason=False,
    )
    reads_or_wants = await test_store.get_want_list(phone)
    titles = {w["title"] for w in reads_or_wants}
    assert "Dune" in titles
    assert "Local Zine" in titles


@pytest.mark.asyncio
async def test_process_update_photo_path(test_store, tmp_path: Path):
    img = tmp_path / "in.jpg"
    img.write_bytes(b"img")

    preview = PhotoImportPreview(
        image_path=str(img),
        rows=[_row("Project Hail Mary", book_id=2)],
    )

    async def fake_download(file_id, dest_path):
        Path(dest_path).parent.mkdir(parents=True, exist_ok=True)
        Path(dest_path).write_bytes(b"dl")
        return Path(dest_path)

    sent: list[tuple] = []

    async def capture_send(chat_id, text, **kwargs):
        sent.append((chat_id, text, kwargs.get("reply_markup")))
        return {"message_id": 1}

    with (
        patch(
            "app.photo_import_telegram.download_telegram_file",
            new=AsyncMock(side_effect=fake_download),
        ),
        patch(
            "app.photo_import_telegram.build_preview_from_local_image",
            new=AsyncMock(return_value=preview),
        ),
        patch("app.telegram_handlers.send_message", new=AsyncMock(side_effect=capture_send)),
        patch("app.telegram_handlers.send_chat_action", new=AsyncMock()),
        patch("app.telegram_handlers.sync_telegram_user_profile", new=AsyncMock()),
    ):
        await process_telegram_update(
            {
                "update_id": 1,
                "message": {
                    "chat": {"id": 777},
                    "from": {"id": 777, "first_name": "Test"},
                    "photo": [{"file_id": "f1", "width": 800}],
                },
            }
        )

    assert any("Reading your photo" in (t or "") for _, t, _ in sent)
    assert any("Found" in (t or "") and "Project Hail Mary" in (t or "") for _, t, _ in sent)
    pending = await get_pending_photo_import(test_store, "tg:777")
    assert pending is not None
    await clear_pending_photo_import(test_store, "tg:777")


@pytest.mark.asyncio
async def test_process_update_callback_import(test_store, tmp_path: Path):
    phone = "tg:888"
    img = tmp_path / "c.jpg"
    img.write_bytes(b"z")
    preview = PhotoImportPreview(
        image_path=str(img),
        rows=[_row("The Martian", book_id=1)],
    )
    await set_pending_photo_import(test_store, phone, preview=preview)

    sent: list[str] = []

    async def capture_send(chat_id, text, **kwargs):
        sent.append(text or "")
        return {}

    with (
        patch("app.telegram_handlers.answer_callback_query", new=AsyncMock()),
        patch("app.telegram_handlers.edit_message_reply_markup", new=AsyncMock()),
        patch("app.telegram_handlers.send_message", new=AsyncMock(side_effect=capture_send)),
        patch(
            "app.photo_import_apply.photo_ingest_uploads_root",
            return_value=tmp_path / "uploads",
        ),
    ):
        await process_telegram_update(
            {
                "update_id": 2,
                "callback_query": {
                    "id": "cb1",
                    "data": photo_import_callback_data("import"),
                    "message": {
                        "message_id": 10,
                        "chat": {"id": 888},
                        "text": "preview",
                    },
                },
            }
        )

    # M1.91b — Import stashes selection and asks Why-save (does not apply yet)
    assert any("Why save these" in t for t in sent)
    pending = await get_pending_photo_import(test_store, phone)
    assert pending is not None
    assert pending.get("awaiting_reason") is True
    assert await test_store.get_want_list(phone) == []


@pytest.mark.asyncio
async def test_why_save_prompt_and_helpers():
    assert "Why save these" in format_why_save_prompt()
    with_cap = format_why_save_prompt(caption="BookTok haul")
    assert "BookTok haul" in with_cap
    assert "use caption" in with_cap.casefold()
    assert looks_like_photo_reason_skip("skip")
    assert looks_like_photo_reason_skip("no reason")
    assert looks_like_use_photo_caption("use caption")
    assert looks_like_use_photo_caption("caption")


@pytest.mark.asyncio
async def test_import_then_reason_persists_want_note(test_store, tmp_path: Path):
    phone = "tg:why91b"
    img = tmp_path / "cover.jpg"
    img.write_bytes(b"jpeg")
    preview = PhotoImportPreview(
        image_path=str(img),
        rows=[_row("The Martian", book_id=1, author="Andy Weir")],
    )
    await set_pending_photo_import(
        test_store, phone, preview=preview, caption="saw on BookTok"
    )
    prompt, cleared = await apply_pending_photo_import_action(
        test_store, phone, "import", uploads_root=tmp_path / "uploads"
    )
    assert cleared is False
    assert "Why save these" in prompt
    assert "saw on BookTok" in prompt
    pending = await get_pending_photo_import(test_store, phone)
    assert pending and pending.get("awaiting_reason") is True

    reply, cleared = await handle_pending_photo_reason_reply(
        test_store,
        phone,
        "for a denseness weekend",
        uploads_root=tmp_path / "uploads",
    )
    assert reply is not None
    assert cleared is True
    assert "Why: for a denseness weekend" in reply
    wants = await test_store.get_want_list(phone)
    martian = next(w for w in wants if w["title"] == "The Martian")
    assert "for a denseness weekend" in (martian.get("want_note") or "")
    assert await get_pending_photo_import(test_store, phone) is None


@pytest.mark.asyncio
async def test_use_caption_as_reason(test_store, tmp_path: Path):
    phone = "tg:why91bcap"
    img = tmp_path / "cover.jpg"
    img.write_bytes(b"jpeg")
    preview = PhotoImportPreview(
        image_path=str(img),
        rows=[_row("Dune", book_id=3, author="Frank Herbert")],
    )
    await set_pending_photo_import(
        test_store, phone, preview=preview, caption="airport bookstore haul"
    )
    await apply_pending_photo_import_action(
        test_store, phone, "import", uploads_root=tmp_path / "uploads"
    )
    reply, cleared = await handle_pending_photo_reason_reply(
        test_store, phone, "use caption", uploads_root=tmp_path / "uploads"
    )
    assert cleared is True
    assert "airport bookstore haul" in (reply or "")
    wants = await test_store.get_want_list(phone)
    dune = next(w for w in wants if w["title"] == "Dune")
    assert "airport bookstore haul" in (dune.get("want_note") or "")


@pytest.mark.asyncio
async def test_skip_reason_imports_without_note(test_store, tmp_path: Path):
    phone = "tg:why91bskip"
    img = tmp_path / "cover.jpg"
    img.write_bytes(b"jpeg")
    preview = PhotoImportPreview(
        image_path=str(img),
        rows=[_row("The Martian", book_id=1)],
    )
    await set_pending_photo_import(test_store, phone, preview=preview)
    await apply_pending_photo_import_action(
        test_store, phone, "import", uploads_root=tmp_path / "uploads"
    )
    reply, cleared = await handle_pending_photo_reason_reply(
        test_store, phone, "skip", uploads_root=tmp_path / "uploads"
    )
    assert cleared is True
    assert "Reading Memory" in (reply or "")
    wants = await test_store.get_want_list(phone)
    martian = next(w for w in wants if w["title"] == "The Martian")
    assert not (martian.get("want_note") or "").strip()


@pytest.mark.asyncio
async def test_process_update_reason_text_before_agent(test_store, tmp_path: Path):
    phone = "tg:9100"
    img = tmp_path / "c.jpg"
    img.write_bytes(b"z")
    preview = PhotoImportPreview(
        image_path=str(img),
        rows=[_row("The Martian", book_id=1)],
    )
    await set_pending_photo_import(test_store, phone, preview=preview)
    await apply_pending_photo_import_action(
        test_store, phone, "import", uploads_root=tmp_path / "uploads"
    )

    sent: list[str] = []

    async def capture_send(chat_id, text, **kwargs):
        sent.append(text or "")
        return {}

    with (
        patch("app.telegram_handlers.send_message", new=AsyncMock(side_effect=capture_send)),
        patch("app.telegram_handlers.send_chat_action", new=AsyncMock()),
        patch("app.telegram_handlers.sync_telegram_user_profile", new=AsyncMock()),
        patch("app.telegram_handlers._deliver_agent_reply", new=AsyncMock()) as agent,
        patch(
            "app.photo_import_apply.photo_ingest_uploads_root",
            return_value=tmp_path / "uploads",
        ),
    ):
        await process_telegram_update(
            {
                "update_id": 91,
                "message": {
                    "chat": {"id": 9100},
                    "from": {"id": 9100, "first_name": "T"},
                    "text": "vacation stack from the airport",
                },
            }
        )

    agent.assert_not_called()
    assert any("vacation stack" in t for t in sent)
    wants = await test_store.get_want_list(phone)
    assert "vacation stack from the airport" in (wants[0].get("want_note") or "")


@pytest.mark.asyncio
async def test_skip_leaves_lists_unchanged(test_store, tmp_path: Path):
    phone = "tg:999"
    img = tmp_path / "c.jpg"
    img.write_bytes(b"z")
    await set_pending_photo_import(
        test_store,
        phone,
        preview=PhotoImportPreview(
            image_path=str(img),
            rows=[_row("Dune", book_id=3)],
        ),
    )
    with (
        patch("app.telegram_handlers.answer_callback_query", new=AsyncMock()),
        patch("app.telegram_handlers.edit_message_reply_markup", new=AsyncMock()),
        patch("app.telegram_handlers.send_message", new=AsyncMock(return_value={})),
    ):
        await process_telegram_update(
            {
                "update_id": 3,
                "callback_query": {
                    "id": "cb2",
                    "data": photo_import_callback_data("skip"),
                    "message": {"message_id": 11, "chat": {"id": 999}},
                },
            }
        )
    assert await test_store.get_want_list(phone) == []
