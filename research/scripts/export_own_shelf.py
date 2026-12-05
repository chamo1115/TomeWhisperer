#!/usr/bin/env python3
"""Export the thesis author's own shelf into data/private/ (gitignored). Never commit."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phone", required=True, help="Local account phone; hashed in output")
    parser.add_argument("--db", type=Path, default=ROOT / "data" / "tomewhisperer.db")
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "private" / "own_shelf.json")
    args = parser.parse_args()
    if not args.db.exists():
        print(f"Missing {args.db}", file=sys.stderr)
        return 2
    salt = os.getenv("RESEARCH_ID_SALT", "tomewhisperer-local")
    hashed = hashlib.sha256(f"{salt}:{args.phone}".encode()).hexdigest()[:16]

    import asyncio

    from app.store import Store

    async def _run() -> dict:
        store = Store(args.db)
        await store.init_schema()
        want = await store.get_want_list(args.phone)
        reads = await store.get_read_list(args.phone)
        return {
            "schema": "backlog_benchmark_v1_compat",
            "user_id_hash": hashed,
            "want_list": [
                {
                    "title": r.get("title"),
                    "author": r.get("author"),
                    "want_note": r.get("want_note"),
                }
                for r in want
            ],
            "read_list": [
                {
                    "title": r.get("title"),
                    "author": r.get("author"),
                    "rating": r.get("rating"),
                    "read_note": r.get("read_note"),
                    "finished_at": r.get("finished_at"),
                    "date_source": "own_shelf",
                }
                for r in reads
            ],
        }

    payload = asyncio.run(_run())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2) + "\n")
    print(f"Wrote {args.out} (hashed id {hashed}); do not commit")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
