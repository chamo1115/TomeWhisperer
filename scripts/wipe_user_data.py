#!/usr/bin/env python3
"""Delete all list/interaction data for one or more user keys (phone or tg:chat_id)."""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "tomewhisperer.db"

USER_TABLES = (
    "read_list",
    "want_list",
    "read_list_custom",
    "want_list_custom",
    "interactions",
    "missing_books",
)


def wipe_user(conn: sqlite3.Connection, phone: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for table in USER_TABLES:
        cur = conn.execute(
            f"DELETE FROM {table} WHERE user_phone = ?",
            (phone,),
        )
        counts[table] = cur.rowcount
    cur = conn.execute("DELETE FROM users WHERE phone = ?", (phone,))
    counts["users"] = cur.rowcount
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Wipe TomeWhisperer data for test user(s)")
    parser.add_argument(
        "phones",
        nargs="+",
        help="User key(s): E.164 phone (+1555…) or Telegram tg:<chat_id>",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
        help=f"SQLite path (default: {DEFAULT_DB})",
    )
    args = parser.parse_args()

    if not args.db.is_file():
        print(f"Database not found: {args.db}", file=sys.stderr)
        sys.exit(1)

    conn = sqlite3.connect(args.db)
    try:
        for phone in args.phones:
            counts = wipe_user(conn, phone)
            conn.commit()
            print(f"Wiped {phone}:")
            for table, n in counts.items():
                if n:
                    print(f"  {table}: {n} row(s)")
            if not any(counts.values()):
                print("  (no rows found — already clean or unknown user)")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
