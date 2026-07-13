#!/usr/bin/env python3
"""
Seed 3–7 catalog whispers from two friends onto Aurelio's account for Phase 4.2 CLI playtest.

Picks are aligned with tg:5988752925 read/want taste (Dan Brown, literary fiction,
Latin American, Ishiguro/Hesse, sci-fi survival) and are NOT already on your lists.

Usage:
  python scripts/seed_aurelio_friend_whispers.py --dry-run
  python scripts/seed_aurelio_friend_whispers.py --apply

Then:
  python scripts/chat_cli.py tg:5988752925
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from app.book_whispers import create_book_whisper
from app.store import Store, get_db_path
from app.whisper_redeem import WhisperRedeemStatus, redeem_whisper

DEFAULT_RECIPIENT = "tg:5988752925"


@dataclass(frozen=True)
class FriendWhisperSeed:
    sender_phone: str
    sender_name: str
    book_id: int
    note: str


# Curated from books_ol — verified not on Aurelio read/want lists (2026-07-13).
SEEDS: tuple[FriendWhisperSeed, ...] = (
    # Simon — brother; thriller + sci-fi picks
    FriendWhisperSeed(
        sender_phone="tg:8833180717",
        sender_name="Simon",
        book_id=41,
        note="You'll love the problem-solving vibe — very Martian energy but weirder and funnier.",
    ),
    FriendWhisperSeed(
        sender_phone="tg:8833180717",
        sender_name="Simon",
        book_id=717,
        note="Since you tore through Inferno and Origin, start the Langdon series with this one.",
    ),
    FriendWhisperSeed(
        sender_phone="tg:8833180717",
        sender_name="Simon",
        book_id=117,
        note="Heavy but beautiful — reminded me why you liked Demon Copperhead's perspective.",
    ),
    FriendWhisperSeed(
        sender_phone="tg:8833180717",
        sender_name="Simon",
        book_id=1582,
        note="Epic but intimate fantasy — give it fifty pages before you judge the pacing.",
    ),
    # Elena — literary / Latin American / philosophical
    FriendWhisperSeed(
        sender_phone="tg:playtest-elena",
        sender_name="Elena",
        book_id=126,
        note="Quiet and devastating — pairs perfectly with the Ishiguro already on your want list.",
    ),
    FriendWhisperSeed(
        sender_phone="tg:playtest-elena",
        sender_name="Elena",
        book_id=11973,
        note="You saved Demian — this one goes deeper into Hesse's split-self themes.",
    ),
    FriendWhisperSeed(
        sender_phone="tg:playtest-elena",
        sender_name="Elena",
        book_id=13085,
        note="Short García Márquez gems — perfect warm-up before the big novel on your shelf.",
    ),
)


def _already_seeded(
    existing: list[dict[str, Any]],
    seed: FriendWhisperSeed,
) -> bool:
    for row in existing:
        if str(row.get("sender_phone") or "").strip() != seed.sender_phone:
            continue
        if row.get("book_id") == seed.book_id:
            return True
    return False


async def _describe_seed(store: Store, seed: FriendWhisperSeed) -> str:
    book = await store.get_book_by_id(seed.book_id)
    title = (book or {}).get("title") or f"book_id={seed.book_id}"
    author = (book or {}).get("author") or "Unknown"
    return f"{seed.sender_name} → *{title}* by {author}"


async def main() -> int:
    parser = argparse.ArgumentParser(
        description="Seed friend whispers onto Aurelio's account for Phase 4.2 playtest"
    )
    parser.add_argument(
        "--recipient",
        default=DEFAULT_RECIPIENT,
        help=f"Recipient phone/id (default: {DEFAULT_RECIPIENT})",
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--dry-run", action="store_true", help="Preview picks only")
    group.add_argument("--apply", action="store_true", help="Create whispers + redeem + memory")
    args = parser.parse_args()

    store = Store()
    await store.init_schema()
    recipient = args.recipient.strip()
    dry_run = args.dry_run

    print(f"DB: {get_db_path()}")
    print(f"Recipient: {recipient}")
    print(f"Mode: {'dry-run' if dry_run else 'apply'}\n")

    existing = await store.list_friend_recommendations(recipient)
    pending = [s for s in SEEDS if not _already_seeded(existing, s)]
    skipped = len(SEEDS) - len(pending)

    if skipped:
        print(f"Skipping {skipped} already-seeded book(s).\n")

    if not pending:
        print("Nothing new to seed — friend memory already populated for all picks.")
        _print_test_cases()
        return 0

    print(f"Will seed {len(pending)} whisper(s):\n")
    for seed in pending:
        print(f"  • {await _describe_seed(store, seed)}")
        print(f"    Note: {seed.note}\n")

    if dry_run:
        print("Re-run with --apply to write whispers and friend memory.")
        _print_test_cases()
        return 0

    created = 0
    for seed in pending:
        row = await create_book_whisper(
            store,
            sender_user_id=seed.sender_phone,
            sender_display_name=seed.sender_name,
            sender_note=seed.note,
            source="catalog",
            book_id=seed.book_id,
        )
        result = await redeem_whisper(
            store,
            row["whisper_token"],
            recipient_phone=recipient,
        )
        if result.status in (
            WhisperRedeemStatus.ADDED,
            WhisperRedeemStatus.ALREADY_WANT,
            WhisperRedeemStatus.ON_READ_LIST,
        ):
            created += 1
            print(f"  ✓ {await _describe_seed(store, seed)} [{result.status.value}]")
        else:
            print(f"  ✗ {await _describe_seed(store, seed)} [{result.status.value}]")

    recs = await store.list_friend_recommendations(recipient)
    print(f"\nDone. {created} whisper(s) redeemed. friend_recommendations: {len(recs)} total.")
    _print_test_cases()
    return 0


def _print_test_cases() -> None:
    print(
        """
--- CLI test cases (same DB as Telegram — results should match) ---

Start CLI:
  python scripts/chat_cli.py tg:5988752925

Friend memory (Phase 4.2 core):
  What did Simon recommend?
  What did Elena recommend?
  What books has Simon recommended?

Expected: Simon → Project Hail Mary, Angels & Demons, The Kite Runner, The Name of the Wind
          Elena → Klara and the Sun, Steppenwolf, Doce cuentos peregrinos
          (Notes paraphrased in reply; titles must appear.)

Partial name:
  What did Sim recommend?

Unknown friend:
  What did Marco recommend?
  Expected: honest "nothing on file" message.

List footer (first view only):
  list want books
  Expected: "Try next" footer with friend-rec hint.

Want-list memory (books now on TBR with friend notes):
  Why did I save Project Hail Mary?

Negative — should NOT invent catalog recs:
  recommend something new
  Expected: normal rec flow, not friend-memory discuss.
"""
    )


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
