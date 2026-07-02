#!/usr/bin/env python3
"""Backfill reading_events from existing read/want list rows (M1.7a Phase 2)."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.reading_events import EVENT_ADDED_TO_TBR, event_type_for_read
from app.store import Store, get_db_path


async def _existing_event_keys(store: Store, phone: str) -> set[str]:
    events = await store.get_reading_events(phone, limit=10_000)
    keys: set[str] = set()
    for row in events:
        if row.get("book_id") is not None:
            keys.add(f"{row['event_type']}:book:{row['book_id']}")
        elif row.get("custom_title"):
            keys.add(f"{row['event_type']}:title:{row['custom_title'].lower()}")
    return keys


async def backfill_user(store: Store, phone: str, *, dry_run: bool) -> tuple[int, int]:
    read_events = 0
    want_events = 0
    seen = await _existing_event_keys(store, phone)

    read_list = await store.get_read_list(phone)
    for row in read_list:
        book_id = row.get("id")
        if book_id is None:
            continue
        rating = row.get("rating")
        event_type = event_type_for_read(source="import", rating=rating)
        key = f"{event_type}:book:{book_id}"
        if key in seen:
            continue
        if not dry_run:
            await store.append_reading_event(
                phone,
                event_type=event_type,
                book_id=int(book_id),
                event_text=row.get("read_note"),
                metadata={"rating": rating} if rating is not None else None,
                created_at=row.get("finished_at") or None,
            )
        seen.add(key)
        read_events += 1

    async with store.connection() as conn:
        cur = await conn.execute(
            """
            SELECT title, author, read_note, rating, finished_at
            FROM read_list_custom
            WHERE user_phone = ?
            """,
            (phone,),
        )
        custom_reads = await cur.fetchall()

    for row in custom_reads:
        title = row["title"]
        rating = row["rating"]
        event_type = event_type_for_read(source="import", rating=rating)
        key = f"{event_type}:title:{title.lower()}"
        if key in seen:
            continue
        if not dry_run:
            await store.append_reading_event(
                phone,
                event_type=event_type,
                custom_title=title,
                custom_author=row["author"],
                event_text=row["read_note"],
                metadata={"rating": rating} if rating is not None else None,
                created_at=row["finished_at"] or None,
            )
        seen.add(key)
        read_events += 1

    want_list = await store.get_want_list(phone)
    for row in want_list:
        book_id = row.get("id")
        if book_id is None:
            continue
        key = f"{EVENT_ADDED_TO_TBR}:book:{book_id}"
        if key in seen:
            continue
        if not dry_run:
            await store.append_reading_event(
                phone,
                event_type=EVENT_ADDED_TO_TBR,
                book_id=int(book_id),
                event_text=row.get("want_note"),
                created_at=row.get("added_at") or None,
            )
        seen.add(key)
        want_events += 1

    async with store.connection() as conn:
        cur = await conn.execute(
            """
            SELECT title, author, want_note, added_at
            FROM want_list_custom
            WHERE user_phone = ?
            """,
            (phone,),
        )
        custom_wants = await cur.fetchall()

    for row in custom_wants:
        title = row["title"]
        key = f"{EVENT_ADDED_TO_TBR}:title:{title.lower()}"
        if key in seen:
            continue
        if not dry_run:
            await store.append_reading_event(
                phone,
                event_type=EVENT_ADDED_TO_TBR,
                custom_title=title,
                custom_author=row["author"],
                event_text=row["want_note"],
                created_at=row["added_at"] or None,
            )
        seen.add(key)
        want_events += 1

    return read_events, want_events


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--phone",
        help="Backfill one user (default: all users with list rows)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report counts without writing events",
    )
    args = parser.parse_args()

    store = Store(get_db_path())
    await store.init_schema()

    phones: list[str]
    if args.phone:
        phones = [args.phone]
    else:
        async with store.connection() as conn:
            cur = await conn.execute(
                """
                SELECT DISTINCT user_phone FROM (
                    SELECT user_phone FROM read_list
                    UNION SELECT user_phone FROM read_list_custom
                    UNION SELECT user_phone FROM want_list
                    UNION SELECT user_phone FROM want_list_custom
                )
                """
            )
            phones = [row["user_phone"] for row in await cur.fetchall()]

    total_read = 0
    total_want = 0
    for phone in phones:
        read_n, want_n = await backfill_user(store, phone, dry_run=args.dry_run)
        total_read += read_n
        total_want += want_n
        if read_n or want_n:
            print(f"{phone}: +{read_n} read events, +{want_n} want events")

    action = "would create" if args.dry_run else "created"
    print(
        f"Done — {action} {total_read} read/backfill events and "
        f"{total_want} want/backfill events across {len(phones)} user(s)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
