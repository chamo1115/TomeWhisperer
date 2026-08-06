#!/usr/bin/env python3
"""
Create whisper deep links (no auto-redeem) for M1.91.E3 / PP18 playtest.

Usage:
  python scripts/create_whisper_deep_links.py \\
    --title "Anathem" \\
    --author "Neal Stephenson"

Prints 3 links from different fake friends for the same book. Open each in
Telegram yourself; first Add to TBR, later ones should show Yes/No perspective.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from app.book_whispers import create_book_whisper
from app.store import Store, get_db_path
from app.whisper_delivery import whisper_deep_link


DEFAULT_FRIENDS = (
    ("tg:playtest-friend-a", "Maya", "The world-building will stick with you for weeks"),
    ("tg:playtest-friend-b", "Jordan", "Start it on a long flight — trust me"),
    ("tg:playtest-friend-c", "Priya", "Reminds me of the books you loved last year"),
)


async def main() -> int:
    parser = argparse.ArgumentParser(description="Create whisper deep links (no redeem)")
    parser.add_argument("--title", required=True, help="Book title (custom if no --book-id)")
    parser.add_argument("--author", default=None)
    parser.add_argument("--book-id", type=int, default=None)
    parser.add_argument(
        "--count",
        type=int,
        default=3,
        help="How many friends/links (max 3 with defaults)",
    )
    args = parser.parse_args()

    store = Store()
    await store.init_schema()
    print(f"DB: {get_db_path()}")
    print(f"Title: {args.title}\n")

    friends = DEFAULT_FRIENDS[: max(1, min(args.count, len(DEFAULT_FRIENDS)))]
    for sender_phone, sender_name, note in friends:
        row = await create_book_whisper(
            store,
            sender_user_id=sender_phone,
            sender_display_name=sender_name,
            sender_note=note,
            source="catalog",
            book_id=args.book_id,
            custom_title=None if args.book_id else args.title.strip(),
            custom_author=args.author,
        )
        token = row["whisper_token"]
        link = whisper_deep_link(token)
        print(f"— {sender_name} ({sender_phone})")
        print(f"  note: {note}")
        print(f"  token: {token}")
        print(f"  link: {link}\n")

    print("Playtest:")
    print("  1) Open first link → Add to TBR")
    print("  2) Open second/third → Yes (perspective) or No (skip)")
    print("  3) Ask: What did Maya recommend? / Why did I save <title>?")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
