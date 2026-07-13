#!/usr/bin/env python3
"""
CLI helper: redeem a whisper token without Telegram (playtest / video).

Usage:
  python scripts/redeem_whisper_cli.py --token WHISPER_TOKEN --recipient tg:5988752925
  python scripts/redeem_whisper_cli.py --list-redeemed --recipient tg:8833180717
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

from app.store import Store, get_db_path
from app.whisper_redeem import WhisperRedeemStatus, redeem_whisper


async def _list_redeemed(store: Store, recipient: str) -> None:
    async with store.connection() as conn:
        cur = await conn.execute(
            """
            SELECT whisper_token, sender_display_name, custom_title, book_id, redeemed_at
            FROM book_whispers
            WHERE redeemed_by_user_id = ? AND redeemed_at IS NOT NULL
            ORDER BY redeemed_at DESC
            """,
            (recipient,),
        )
        rows = await cur.fetchall()
    if not rows:
        print(f"No redeemed whispers for {recipient}.")
        return
    print(f"Redeemed whispers for {recipient}:\n")
    for row in rows:
        title = row["custom_title"] or f"book_id={row['book_id']}"
        print(
            f"  token={row['whisper_token']}  "
            f"from={row['sender_display_name']}  "
            f"title={title}  "
            f"at={row['redeemed_at']}"
        )


async def main() -> int:
    parser = argparse.ArgumentParser(description="Redeem a whisper from the CLI")
    parser.add_argument("--recipient", help="Recipient phone/id (e.g. tg:5988752925)")
    parser.add_argument("--token", help="Whisper token to redeem")
    parser.add_argument(
        "--list-redeemed",
        action="store_true",
        help="List already-redeemed whispers for --recipient",
    )
    args = parser.parse_args()

    store = Store()
    await store.init_schema()
    print(f"DB: {get_db_path()}\n")

    if args.list_redeemed:
        if not args.recipient:
            parser.error("--list-redeemed requires --recipient")
        await _list_redeemed(store, args.recipient.strip())
        return 0

    if not args.token or not args.recipient:
        parser.error("--token and --recipient are required (or use --list-redeemed)")

    result = await redeem_whisper(
        store,
        args.token.strip(),
        recipient_phone=args.recipient.strip(),
    )
    print(f"Status: {result.status.value}")
    if result.confirmation:
        print(result.confirmation)
    elif result.status == WhisperRedeemStatus.ALREADY_REDEEMED:
        print("Already redeemed — friend memory was written on first redeem (or backfill).")
    return 0 if result.status != WhisperRedeemStatus.INVALID else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
