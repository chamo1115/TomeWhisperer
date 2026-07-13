#!/usr/bin/env python3
"""
One-off backfill: friend_recommendations + recommended_by_friend events for whispers
redeemed before M1.696 Phase 4.2 shipped.

Usage:
  python scripts/backfill_friend_recs.py --dry-run
  python scripts/backfill_friend_recs.py --apply
  python scripts/backfill_friend_recs.py --apply --recipient tg:8833180717

Default recipient: Simon (tg:8833180717) from Jul 13 playtest.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from app.reading_events import EVENT_RECOMMENDED_BY_FRIEND
from app.store import Store, get_db_path
from app.whisper_delivery import resolve_whisper_title_author
from app.whisper_redeem import record_friend_rec_memory

DEFAULT_RECIPIENT = "tg:8833180717"


def _title_key(whisper: dict[str, Any]) -> str:
    book_id = whisper.get("book_id")
    if book_id is not None:
        return f"book:{int(book_id)}"
    return f"custom:{(whisper.get('custom_title') or '').strip().lower()}"


def _friend_rec_already_recorded(
    whisper: dict[str, Any],
    existing: list[dict[str, Any]],
) -> bool:
    sender = str(whisper.get("sender_user_id") or "").strip()
    key = _title_key(whisper)
    for row in existing:
        if str(row.get("sender_phone") or "").strip() != sender:
            continue
        if row.get("book_id") is not None and key == f"book:{int(row['book_id'])}":
            return True
        row_title = (row.get("custom_title") or "").strip().lower()
        if row_title and key == f"custom:{row_title}":
            return True
    return False


def _friend_event_already_recorded(
    whisper: dict[str, Any],
    events: list[dict[str, Any]],
) -> bool:
    key = _title_key(whisper)
    for ev in events:
        if ev.get("event_type") != EVENT_RECOMMENDED_BY_FRIEND:
            continue
        book_id = ev.get("book_id")
        if book_id is not None and key == f"book:{int(book_id)}":
            return True
        ev_title = (ev.get("custom_title") or "").strip().lower()
        if ev_title and key == f"custom:{ev_title}":
            return True
    return False


async def list_redeemed_whispers(store: Store, recipient: str) -> list[dict[str, Any]]:
    async with store.connection() as conn:
        cur = await conn.execute(
            """
            SELECT *
            FROM book_whispers
            WHERE redeemed_by_user_id = ? AND redeemed_at IS NOT NULL
            ORDER BY redeemed_at ASC
            """,
            (recipient,),
        )
        return [dict(row) for row in await cur.fetchall()]


async def find_whispers_needing_backfill(
    store: Store,
    recipient: str,
) -> list[dict[str, Any]]:
    whispers = await list_redeemed_whispers(store, recipient)
    existing_recs = await store.list_friend_recommendations(recipient)
    events = await store.get_reading_events(recipient, limit=500)
    needs: list[dict[str, Any]] = []
    for whisper in whispers:
        rec_ok = _friend_rec_already_recorded(whisper, existing_recs)
        ev_ok = _friend_event_already_recorded(whisper, events)
        if not rec_ok or not ev_ok:
            item = dict(whisper)
            item["_needs_rec"] = not rec_ok
            item["_needs_event"] = not ev_ok
            needs.append(item)
    return needs


async def backfill_one(
    store: Store,
    whisper: dict[str, Any],
    *,
    recipient: str,
    dry_run: bool,
) -> None:
    title, author = await resolve_whisper_title_author(store, whisper)
    sender_name = str(whisper.get("sender_display_name") or "A friend").strip()
    sender_note = str(whisper.get("sender_note") or "").strip()
    token = whisper.get("whisper_token") or "?"
    flags = []
    if whisper.get("_needs_rec"):
        flags.append("friend_recommendations")
    if whisper.get("_needs_event"):
        flags.append("reading_events")

    print(
        f"  • {title} from {sender_name} "
        f"(token={token}, write: {', '.join(flags) or 'skip'})"
    )
    if dry_run:
        return

    await record_friend_rec_memory(
        store,
        whisper,
        recipient_phone=recipient,
        title=title,
        author=author,
        sender_name=sender_name,
        sender_note=sender_note,
        write_friend_rec=bool(whisper.get("_needs_rec")),
        write_event=bool(whisper.get("_needs_event")),
    )


async def main() -> int:
    parser = argparse.ArgumentParser(description="Backfill friend-rec memory for pre-4.2 redeems")
    parser.add_argument(
        "--recipient",
        default=DEFAULT_RECIPIENT,
        help=f"Redeemer phone/id (default: {DEFAULT_RECIPIENT})",
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--dry-run", action="store_true", help="Print what would be written")
    group.add_argument("--apply", action="store_true", help="Write missing rows")
    args = parser.parse_args()

    store = Store()
    await store.init_schema()
    recipient = args.recipient.strip()
    dry_run = args.dry_run

    print(f"DB: {get_db_path()}")
    print(f"Recipient: {recipient}")
    print(f"Mode: {'dry-run' if dry_run else 'apply'}\n")

    pending = await find_whispers_needing_backfill(store, recipient)
    if not pending:
        print("Nothing to backfill — all redeemed whispers already have friend memory.")
        return 0

    print(f"Found {len(pending)} whisper(s) needing backfill:\n")
    for whisper in pending:
        await backfill_one(store, whisper, recipient=recipient, dry_run=dry_run)

    if dry_run:
        print("\nRe-run with --apply to write rows.")
    else:
        recs = await store.list_friend_recommendations(recipient)
        print(f"\nDone. friend_recommendations for {recipient}: {len(recs)} row(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
