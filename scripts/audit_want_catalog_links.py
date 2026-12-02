#!/usr/bin/env python3
"""Report want_list rows whose catalog title likely mismatches the user's note intent."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.store import Store


def _evidence_tokens(text: str) -> set[str]:
    import re

    return {
        w.lower()
        for w in re.findall(r"[a-z0-9']+", (text or "").lower())
        if len(w) >= 3
    }


async def audit(phone: str, *, min_note_overlap: int = 0) -> list[dict]:
    store = Store()
    await store.init_schema()
    rows = await store.get_want_list(phone)
    issues: list[dict] = []
    for row in rows:
        bid = row.get("id")
        if bid is None:
            continue
        book = await store.get_book_by_id(int(bid))
        if not book:
            issues.append(
                {
                    "book_id": bid,
                    "want_title": row.get("title"),
                    "catalog_title": None,
                    "reason": "missing catalog row",
                }
            )
            continue
        want_title = (row.get("title") or "").strip()
        catalog_title = (book.get("title") or "").strip()
        note = (row.get("want_note") or "").strip()
        if want_title and catalog_title and want_title.casefold() != catalog_title.casefold():
            issues.append(
                {
                    "book_id": bid,
                    "want_title": want_title,
                    "catalog_title": catalog_title,
                    "reason": "title mismatch on row",
                    "want_note": note[:80] if note else None,
                }
            )
            continue
        if note and catalog_title:
            note_toks = _evidence_tokens(note)
            cat_toks = _evidence_tokens(
                f"{catalog_title} {book.get('author') or ''} {book.get('description') or ''}"
            )
            overlap = len(note_toks & cat_toks)
            if overlap < min_note_overlap and len(note_toks) >= 4:
                author = (book.get("author") or "").split(",")[0]
                if author and author.casefold() not in note.casefold():
                    issues.append(
                        {
                            "book_id": bid,
                            "want_title": want_title or catalog_title,
                            "catalog_title": catalog_title,
                            "reason": "note may describe a different work than catalog id",
                            "want_note": note[:120],
                            "token_overlap": overlap,
                        }
                    )
    return issues


async def repair_lost_symbol_demo(store: Store, phone: str) -> bool:
    """Fix known bad link: want_note mentions Lost Symbol but book_id is Starman Jones."""
    rows = await store.get_want_list(phone)
    for row in rows:
        if row.get("id") != 351:
            continue
        note = (row.get("want_note") or "").lower()
        if "symbol" not in note and "langdon" not in note and "airport" not in note:
            continue
        candidates = await store.search_books_by_title_author("The Lost Symbol", "Dan Brown")
        if not candidates:
            return False
        target_id = int(candidates[0]["id"])
        note = row.get("want_note")
        await store.remove_from_want_list(phone, 351)
        if await store.is_on_want_list(phone, target_id):
            if note:
                await store.set_want_note(phone, target_id, note)
        else:
            await store.add_to_want_list(phone, target_id, want_note=note)
        from app.reader_state import mark_reader_state_stale

        await mark_reader_state_stale(store, phone)
        return True
    return False


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phone", help="user phone key, e.g. tg:5988752925")
    parser.add_argument("--fix-demo", action="store_true", help="repair known Lost Symbol id")
    args = parser.parse_args()
    store = Store()
    await store.init_schema()
    if args.fix_demo:
        fixed = await repair_lost_symbol_demo(store, args.phone)
        print("repaired" if fixed else "no repair applied")
    issues = await audit(args.phone)
    if not issues:
        print("No catalog link issues flagged.")
        return
    for item in issues:
        print(item)


if __name__ == "__main__":
    asyncio.run(main())
