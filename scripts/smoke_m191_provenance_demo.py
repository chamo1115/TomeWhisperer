#!/usr/bin/env python3
"""M1.91 Phase D — seed paste + whisper (+ optional photo) and inspect provenance.

Usage:
  source tomewhisperer/bin/activate

  # Against your local DB (creates demo:* phone rows — safe to delete later)
  python scripts/smoke_m191_provenance_demo.py

  python scripts/smoke_m191_provenance_demo.py --phone demo:m191_phase_d --with-photo
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")


def _meta(event: dict) -> dict:
    meta = event.get("metadata") or event.get("metadata_json") or {}
    if isinstance(meta, str):
        try:
            meta = json.loads(meta)
        except json.JSONDecodeError:
            meta = {}
    return meta if isinstance(meta, dict) else {}


async def _seed_paste(store, phone: str) -> None:
    from app.want_list_log import BatchWantEntry, batch_add_wants

    result = await batch_add_wants(
        store,
        phone,
        entries=[
            BatchWantEntry(
                fragment="Project Hail Mary",
                want_note="Recommended by Ryan — Ryan recommended it",
                recommender="Ryan",
            ),
            BatchWantEntry(
                fragment="Hyperion Phase D Demo",
                want_note="Recommended by Anna",
                recommender="Anna",
            ),
        ],
        source="import",
    )
    print(
        f"[paste] added={result.added} already={result.already_on_list} "
        f"notes={result.notes_saved}"
    )


async def _seed_whisper(store, phone: str) -> None:
    from app.book_whispers import create_book_whisper
    from app.whisper_redeem import redeem_whisper

    row = await create_book_whisper(
        store,
        sender_user_id="demo:sender_m191",
        sender_display_name="Simon",
        sender_note="Martian-energy problem solving",
        source="want_list",
        custom_title="Whisper Memory Demo Book",
        custom_author="Demo Author",
    )
    redeemed = await redeem_whisper(
        store, row["whisper_token"], recipient_phone=phone
    )
    print(
        f"[whisper] status={redeemed.status.value} "
        f"has_menu={'What would you like to do next?' in (redeemed.confirmation or '')}"
    )


async def _seed_photo(store, phone: str) -> None:
    from app.photo_import_apply import apply_photo_import_preview
    from app.photo_import_preview import build_photo_import_preview, get_candidate_cleaner
    from app.photo_ocr import ocr_image

    image = ROOT / "tests/fixtures/photo_ingest/cover_01.jpg"
    if not image.is_file():
        print(f"[photo] skip — missing {image}")
        return
    ocr = ocr_image(image)
    if ocr.error:
        print(f"[photo] OCR error: {ocr.error}")
        return
    preview = await build_photo_import_preview(
        store, ocr, cleaner=get_candidate_cleaner(None)
    )
    result = await apply_photo_import_preview(
        store,
        phone,
        preview,
        target="want",
        confirm=True,
        reason="saw it on the shelf",
        source_label="bookstore",
    )
    print(
        f"[photo] added={result.added} already={result.already_on_list} "
        f"note={result.reason_note!r} source_type={result.source_type}"
    )


async def _inspect(store, phone: str) -> None:
    wants = await store.get_want_list(phone)
    print("\n=== WANT LIST ===")
    for w in wants[:20]:
        print(f"- {w.get('title')} | note={w.get('want_note')!r}")

    events = await store.get_reading_events(phone)
    print("\n=== EVENTS (look for source_type / source_person / source_label) ===")
    for e in events[-30:]:
        meta = _meta(e)
        title = e.get("custom_title") or e.get("book_id")
        print(
            f"- {e.get('event_type')} title={title} "
            f"text={e.get('event_text')!r} meta={meta}"
        )

    conn = await store.connect()
    try:
        cur = await conn.execute(
            """
            SELECT sender_phone, receiver_phone, book_id, custom_title,
                   custom_author, message, created_at
            FROM friend_recommendations
            WHERE receiver_phone = ? OR sender_phone = ?
            ORDER BY id DESC LIMIT 10
            """,
            (phone, phone),
        )
        friends = [dict(r) for r in await cur.fetchall()]
    finally:
        await conn.close()
    print("\n=== FRIEND RECS ===")
    for f in friends:
        print(f"- {f}")


async def _amain(args: argparse.Namespace) -> int:
    from app.store import Store

    phone = args.phone
    store = Store()
    await store.init_schema()
    print(f"DB={store.db_path} phone={phone}")
    await store.get_or_create_user(phone)
    await _seed_paste(store, phone)
    await _seed_whisper(store, phone)
    if args.with_photo:
        await _seed_photo(store, phone)
    await _inspect(store, phone)
    print(
        "\nD2: On Telegram (or CLI) as this phone, ask "
        "'why did I save Whisper Memory Demo Book?' — expect Simon/note "
        "(full multi-source WHY stays M1.73)."
    )
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phone", default="demo:m191_phase_d")
    parser.add_argument("--with-photo", action="store_true")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(_amain(args)))


if __name__ == "__main__":
    main()
