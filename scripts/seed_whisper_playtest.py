#!/usr/bin/env python3
"""
Seed a whisper from a fake friend and redeem it on your account — pure CLI playtest.

Use when you want full Phase 4.2 control for a demo video without juggling Telegram accounts.

Usage:
  python scripts/seed_whisper_playtest.py \\
    --recipient tg:5988752925 \\
    --sender-name Aurelio \\
    --title "Project Hail Mary" \\
    --note "Perfect commute listen — trust me on this one"

Then in chat_cli as recipient:
  What did Aurelio recommend?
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
from app.whisper_redeem import WhisperRedeemStatus, redeem_whisper


async def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create + redeem a whisper for CLI Phase 4.2 playtest"
    )
    parser.add_argument(
        "--recipient",
        required=True,
        help="Your account phone/id (e.g. tg:5988752925)",
    )
    parser.add_argument(
        "--sender-phone",
        default="tg:playtest-friend",
        help="Synthetic sender id stored in friend_recommendations (default: tg:playtest-friend)",
    )
    parser.add_argument("--sender-name", default="Aurelio", help="Friend display name")
    parser.add_argument("--title", required=True, help="Book title")
    parser.add_argument("--author", default=None, help="Optional author")
    parser.add_argument("--note", required=True, help="Whisper note (min a few words)")
    parser.add_argument(
        "--book-id",
        type=int,
        default=None,
        help="Catalog book id instead of custom title",
    )
    args = parser.parse_args()

    store = Store()
    await store.init_schema()
    recipient = args.recipient.strip()

    print(f"DB: {get_db_path()}")
    print(f"Recipient: {recipient}")
    print(f"Friend: {args.sender_name} ({args.sender_phone})\n")

    row = await create_book_whisper(
        store,
        sender_user_id=args.sender_phone.strip(),
        sender_display_name=args.sender_name.strip(),
        sender_note=args.note.strip(),
        source="catalog",
        book_id=args.book_id,
        custom_title=None if args.book_id else args.title.strip(),
        custom_author=args.author,
    )
    token = row["whisper_token"]
    print(f"Created whisper token: {token}")

    result = await redeem_whisper(store, token, recipient_phone=recipient)
    print(f"Redeem status: {result.status.value}")
    if result.status == WhisperRedeemStatus.INVALID:
        return 1

    print("\nTest in chat_cli:")
    print(f"  python scripts/chat_cli.py {recipient}")
    print(f'  What did {args.sender_name} recommend?')
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
