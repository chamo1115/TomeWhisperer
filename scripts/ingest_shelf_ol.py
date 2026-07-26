#!/usr/bin/env python3
"""
Ingest + enrich Open Library metadata for books on a user's read/want lists.

One-shot playtest prep: fetch missing titles from OL, enrich via local Ollama,
upsert into books_ol (--append), and link custom list rows to catalog ids.

Usage:
  python scripts/ingest_shelf_ol.py --all
  python scripts/ingest_shelf_ol.py --dry-run
  python scripts/ingest_shelf_ol.py --phone tg:5988752925 --all
  python scripts/ingest_shelf_ol.py --phone tg:5988752925 --link \\
      --titles "Crime and Punishment,Brothers Karamazov,Frankenstein"
  # Offline (no OL): audit + link what is already in books_ol
  python scripts/ingest_shelf_ol.py --phone tg:5988752925 --link
  # Offline seed from local Goodreads books table → enrich → load → link
  python scripts/ingest_shelf_ol.py --phone tg:5988752925 --from-goodreads --all
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

from app.shelf_ingest import (
    ShelfEntry,
    catalog_is_enriched,
    collect_shelf_entries,
    filter_shelf_entries_by_titles,
    find_goodreads_match,
    find_local_catalog_match,
    goodreads_row_to_ol_seed,
    search_title_author_for_entry,
)

DEFAULT_JSONL = ROOT / "data" / "shelf_catalog_ol.jsonl"
DEFAULT_PHONE = os.getenv("SHELF_INGEST_PHONE", "tg:5988752925").strip()
MAX_CONSECUTIVE_OL_NETWORK_ERRORS = 3


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows: list[dict] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    tmp.replace(path)


def merge_jsonl_rows(existing: list[dict], new_rows: list[dict]) -> list[dict]:
    by_key: dict[str, dict] = {}
    for row in existing:
        key = str(row.get("ol_work_key") or "").strip()
        if key:
            by_key[key] = row
    for row in new_rows:
        key = str(row.get("ol_work_key") or "").strip()
        if key:
            by_key[key] = row
    return list(by_key.values())


async def audit_shelf(store, phone: str) -> tuple[list[ShelfEntry], dict[str, list]]:
    read_rows = await store.get_read_list(phone)
    want_rows = await store.get_want_list(phone)
    entries = collect_shelf_entries(read_rows, want_rows)

    report: dict[str, list] = {
        "ready": [],
        "needs_ingest": [],
        "needs_link": [],
        "ol_miss": [],
    }

    for entry in entries:
        label = f"{entry.title}" + (f" — {entry.author}" if entry.author else "")
        search_title, search_author = search_title_author_for_entry(entry)

        if entry.book_id is not None:
            book = await store.get_book_by_id(entry.book_id)
            if book and catalog_is_enriched(book):
                report["ready"].append(label)
                if any("custom" in s for s in entry.sources):
                    report["needs_link"].append(label)
                continue
            if book and book.get("ol_work_key"):
                report["needs_ingest"].append(
                    f"{label} (re-enrich catalog id={entry.book_id})"
                )
                continue
            # catalog id but sparse row — fall through to title search / OL fetch

        best = await find_local_catalog_match(store, search_title, search_author)
        if best and catalog_is_enriched(best):
            report["ready"].append(f"{label} → match id={best['id']}")
            if entry.book_id is None or entry.book_id != best["id"]:
                report["needs_link"].append(f"{label} → id={best['id']}")
            continue

        report["needs_ingest"].append(label)

    return entries, report


async def fetch_missing_ol_rows(
    entries: list[ShelfEntry],
    store,
    *,
    jsonl_path: Path,
    dry_run: bool,
) -> list[dict]:
    from app.book_match import pick_best_match
    from app.openlibrary_client import search_works_by_title_author

    existing = load_jsonl(jsonl_path)
    existing_keys = {str(r.get("ol_work_key") or "").strip() for r in existing}
    new_rows: list[dict] = []
    now = datetime.now(timezone.utc).isoformat()
    consecutive_net_errors = 0

    for entry in entries:
        search_title, search_author = search_title_author_for_entry(entry)

        if entry.book_id is not None:
            book = await store.get_book_by_id(entry.book_id)
            if book and catalog_is_enriched(book):
                continue
            if book and book.get("ol_work_key"):
                wk = str(book["ol_work_key"]).strip()
                if wk and wk not in existing_keys:
                    if dry_run:
                        print(f"  [fetch] re-enrich existing OL key {wk} ({entry.title})")
                        continue
                    # Re-fetch full work from OL by key
                    from app.openlibrary_client import enrich_work, ol_http_client, resolve_work_key

                    try:
                        with ol_http_client() as client:
                            resolved = resolve_work_key(client, wk) or wk
                            seed = {
                                "ol_work_key": resolved,
                                "title": book.get("title") or entry.title,
                                "author": book.get("author") or entry.author or "Unknown",
                                "source": "openlibrary",
                                "source_id": resolved,
                            }
                            row = enrich_work(client, seed, 0.2)
                            row["ingested_at"] = now
                            row["updated_at"] = now
                            new_rows.append(row)
                            existing_keys.add(resolved)
                        consecutive_net_errors = 0
                    except (httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout) as exc:
                        consecutive_net_errors += 1
                        print(
                            f"  ✗ network error re-enrich {entry.title}: "
                            f"{exc.__class__.__name__}"
                        )
                        if consecutive_net_errors >= MAX_CONSECUTIVE_OL_NETWORK_ERRORS:
                            print(
                                "\nAborting OL fetch — openlibrary.org unreachable "
                                f"({consecutive_net_errors} consecutive timeouts).\n"
                                "  • ZionLadder may be up while OL is still blocked on that exit.\n"
                                "  • Switch VPN node / enable openlibrary.org in the proxy rules.\n"
                                "  • Meanwhile: run --link (local catalog only) for titles already in books_ol.\n"
                            )
                            break
                continue

        best = await find_local_catalog_match(store, search_title, search_author)
        if best and catalog_is_enriched(best):
            continue

        if dry_run:
            print(
                f"  [fetch] OL search: {search_title}"
                + (f" / {search_author}" if search_author else "")
                + (f"  (shelf: {entry.title})" if search_title != entry.title else "")
            )
            continue

        print(
            f"  OL search: {search_title}"
            + (f" — {search_author}" if search_author else "")
            + "…",
            flush=True,
        )
        try:
            ol_hits = search_works_by_title_author(search_title, search_author, limit=10)
            consecutive_net_errors = 0
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout) as exc:
            consecutive_net_errors += 1
            print(
                f"  ✗ network error for {entry.title}: {exc.__class__.__name__}\n"
                "    → SOCKS proxy alone is not enough if this exit cannot reach "
                "openlibrary.org. Try another VPN node, or run --link offline."
            )
            if consecutive_net_errors >= MAX_CONSECUTIVE_OL_NETWORK_ERRORS:
                print(
                    "\nAborting OL fetch — openlibrary.org unreachable "
                    f"({consecutive_net_errors} consecutive timeouts).\n"
                    "  Skip --fetch/--all until OL works; use:\n"
                    "    python scripts/ingest_shelf_ol.py --phone … --link\n"
                    "    python scripts/ingest_shelf_ol.py --phone … --link "
                    '--titles "Crime and Punishment,Frankenstein"\n'
                )
                break
            continue
        ol_best = pick_best_match(search_title, ol_hits, search_author)
        if ol_best is None:
            print(
                f"  ⚠ OL miss: {search_title}"
                + (f" — {search_author}" if search_author else "")
            )
            continue

        wk = str(ol_best.get("ol_work_key") or "").strip()
        if not wk or wk in existing_keys:
            continue

        row = dict(ol_best)
        row["ingested_at"] = now
        row["updated_at"] = now
        if isinstance(row.get("raw_source_json"), dict):
            row["raw_source_json"] = json.dumps(row["raw_source_json"], ensure_ascii=False)
        new_rows.append(row)
        existing_keys.add(wk)
        print(f"  ✓ fetched: {entry.title} → {wk}")

    if dry_run:
        return new_rows

    merged = merge_jsonl_rows(existing, new_rows)
    write_jsonl(jsonl_path, merged)
    print(f"Wrote {len(new_rows)} new rows → {jsonl_path} ({len(merged)} total)")
    return new_rows


async def seed_from_goodreads(
    entries: list[ShelfEntry],
    store,
    *,
    jsonl_path: Path,
    dry_run: bool,
) -> list[dict]:
    """Copy missing shelf titles from local Goodreads `books` into shelf JSONL."""
    existing = load_jsonl(jsonl_path)
    existing_keys = {str(r.get("ol_work_key") or "").strip() for r in existing}
    new_rows: list[dict] = []
    misses: list[str] = []

    for entry in entries:
        search_title, search_author = search_title_author_for_entry(entry)

        if entry.book_id is not None:
            book = await store.get_book_by_id(entry.book_id)
            if book and catalog_is_enriched(book):
                continue

        best_ol = await find_local_catalog_match(store, search_title, search_author)
        if best_ol and catalog_is_enriched(best_ol):
            continue

        gr = await find_goodreads_match(store, search_title, search_author)
        if not gr:
            misses.append(
                f"{entry.title}" + (f" — {entry.author}" if entry.author else "")
            )
            if dry_run:
                print(f"  [gr-miss] {entry.title}")
            else:
                print(f"  ⚠ Goodreads miss: {entry.title}")
            continue

        row = goodreads_row_to_ol_seed(gr)
        wk = row["ol_work_key"]
        if wk in existing_keys:
            if dry_run:
                print(f"  [gr-skip] already in JSONL: {entry.title} → {wk}")
            continue

        if dry_run:
            print(
                f"  [gr] {entry.title} → GR {row['goodreads_id']} "
                f"{row['title']!r} desc={bool(str(row.get('description') or '').strip())}"
            )
            new_rows.append(row)
            continue

        new_rows.append(row)
        existing_keys.add(wk)
        print(
            f"  ✓ seeded from Goodreads: {entry.title} → {wk} "
            f"({row['title']})"
        )

    if dry_run:
        print(
            f"  [gr] would seed {len(new_rows)} row(s); "
            f"{len(misses)} still missing from local Goodreads"
        )
        return new_rows

    merged = merge_jsonl_rows(existing, new_rows)
    write_jsonl(jsonl_path, merged)
    print(
        f"Wrote {len(new_rows)} Goodreads-seeded rows → {jsonl_path} "
        f"({len(merged)} total); still missing {len(misses)}"
    )
    if misses:
        print("Still needing OL or manual seed:")
        for item in misses[:25]:
            print(f"  • {item}")
        if len(misses) > 25:
            print(f"  … and {len(misses) - 25} more")
    return new_rows


async def enrich_shelf_jsonl(
    jsonl_path: Path,
    *,
    concurrency: int,
    model: str | None,
    dry_run: bool,
) -> None:
    from app.catalog_enrichment import ENRICHMENT_VERSION, skip_enrichment_row

    sys.path.insert(0, str(ROOT / "scripts"))
    from enrich_catalog_ol import enrich_one  # noqa: E402

    rows = load_jsonl(jsonl_path)
    if not rows:
        print("No shelf JSONL rows to enrich.")
        return

    pending = [i for i, row in enumerate(rows) if not skip_enrichment_row(row)]
    if dry_run:
        print(f"  [enrich] would enrich {len(pending)} / {len(rows)} rows")
        return

    if not pending:
        print(f"All {len(rows)} shelf rows already at {ENRICHMENT_VERSION}")
        return

    print(f"Enriching {len(pending)} shelf rows via Ollama (concurrency={concurrency})…")
    semaphore = asyncio.Semaphore(max(1, concurrency))
    batch_size = max(1, concurrency * 2)
    done = 0

    for batch_start in range(0, len(pending), batch_size):
        batch_idx = pending[batch_start : batch_start + batch_size]
        results = await asyncio.gather(
            *[enrich_one(rows[i], model=model, semaphore=semaphore) for i in batch_idx]
        )
        for i, enriched in zip(batch_idx, results):
            rows[i] = enriched
        done += len(batch_idx)
        write_jsonl(jsonl_path, rows)
        print(f"  enriched {done}/{len(pending)}")

    ok = sum(1 for r in rows if r.get("enrichment_version") == ENRICHMENT_VERSION)
    print(f"Enrichment done — ok={ok} total={len(rows)}")


async def load_shelf_into_db(jsonl_path: Path, db_path: Path | None, *, dry_run: bool) -> None:
    if dry_run:
        rows = load_jsonl(jsonl_path)
        print(f"  [load-db] would upsert {len(rows)} rows into books_ol")
        return
    from scripts.init_db_ol import init_books_ol

    await init_books_ol(jsonl_path, db_path, replace=False)


async def link_shelf_rows(store, phone: str, entries: list[ShelfEntry], *, dry_run: bool) -> None:
    from app.list_match_utils import title_matches_query

    linked = 0
    for entry in entries:
        search_title, search_author = search_title_author_for_entry(entry)
        book_id = entry.book_id
        if book_id is None:
            best = await find_local_catalog_match(store, search_title, search_author)
            if not best:
                continue
            book_id = int(best["id"])

        book = await store.get_book_by_id(book_id)
        if not book:
            continue

        catalog_title = book.get("title") or entry.title

        custom_want = await store.find_matching_custom_want(phone, entry.title)
        if custom_want is None and not title_matches_query(entry.title, catalog_title):
            custom_want = await store.find_matching_custom_want(phone, catalog_title)

        custom_read = await store.find_matching_custom_read(phone, entry.title)
        if custom_read is None and not title_matches_query(entry.title, catalog_title):
            custom_read = await store.find_matching_custom_read(phone, catalog_title)

        if not custom_want and not custom_read:
            continue

        if dry_run:
            print(f"  [link] {entry.title} → book_id={book_id}")
            linked += 1
            continue

        if custom_want:
            status = await store.add_to_want_list(
                phone,
                book_id,
                want_note=custom_want.get("want_note"),
            )
            if status in ("added", "already_want"):
                linked += 1
                print(f"  ✓ linked want: {entry.title} → id={book_id} ({status})")

        if custom_read:
            rating = custom_read.get("rating")
            note = custom_read.get("read_note")
            added, _ = await store.add_to_read_list(
                phone,
                book_id,
                rating=int(rating) if rating is not None else None,
                read_note=str(note).strip() if note else None,
            )
            if added:
                linked += 1
                print(f"  ✓ linked read: {entry.title} → id={book_id}")
            elif await store.is_on_read_list(phone, book_id):
                await store.remove_custom_reads_matching_title(phone, entry.title)
                linked += 1
                print(f"  ✓ upgraded read: {entry.title} → id={book_id}")

    print(f"Link pass complete — {linked} row(s) touched")


def print_report(report: dict[str, list], entries: list[ShelfEntry]) -> None:
    print(f"\nShelf audit — {len(entries)} unique title(s)\n")
    for section, title in [
        ("✅ Ready (enriched in catalog)", "ready"),
        ("🔗 Needs link (custom → catalog)", "needs_link"),
        ("📥 Needs OL ingest / re-enrich", "needs_ingest"),
        ("⚠ OL miss (manual review)", "ol_miss"),
    ]:
        items = report.get(title) or []
        print(f"{section}: {len(items)}")
        for item in items[:20]:
            print(f"  • {item}")
        if len(items) > 20:
            print(f"  … and {len(items) - 20} more")
        print()


async def run(args: argparse.Namespace) -> None:
    from app.store import Store, get_db_path

    if os.getenv("CATALOG_SOURCE", "goodreads").strip().lower() != "openlibrary":
        print(
            "Warning: CATALOG_SOURCE is not 'openlibrary'. "
            "Set it in .env before restarting the bot.\n"
        )

    store = Store(args.db or get_db_path())
    await store.init_schema()
    phone = args.phone.strip()
    jsonl_path = args.jsonl

    entries, report = await audit_shelf(store, phone)
    if args.titles:
        before = len(entries)
        want = filter_shelf_entries_by_titles(entries, args.titles)
        print(
            f"Filtered to {len(want)} / {before} shelf title(s) matching "
            f"--titles {args.titles!r}\n"
        )
        entries = want
        report = {
            "ready": [],
            "needs_ingest": [],
            "needs_link": [],
            "ol_miss": [],
        }
        for entry in entries:
            label = f"{entry.title}" + (f" — {entry.author}" if entry.author else "")
            search_title, search_author = search_title_author_for_entry(entry)
            if entry.book_id is not None:
                book = await store.get_book_by_id(entry.book_id)
                if book and catalog_is_enriched(book):
                    report["ready"].append(label)
                    if any("custom" in s for s in entry.sources):
                        report["needs_link"].append(label)
                    continue
                if book and book.get("ol_work_key"):
                    report["needs_ingest"].append(
                        f"{label} (re-enrich catalog id={entry.book_id})"
                    )
                    continue
            best = await find_local_catalog_match(store, search_title, search_author)
            if best and catalog_is_enriched(best):
                report["ready"].append(f"{label} → match id={best['id']}")
                if entry.book_id is None or entry.book_id != best["id"]:
                    report["needs_link"].append(f"{label} → id={best['id']}")
                continue
            report["needs_ingest"].append(label)

    print_report(report, entries)

    if args.dry_run and not any(
        [
            args.fetch,
            args.from_goodreads,
            args.enrich,
            args.load_db,
            args.link,
            args.all,
        ]
    ):
        return

    dry = args.dry_run

    if args.from_goodreads:
        print("=== Seed from local Goodreads (books table) ===")
        await seed_from_goodreads(entries, store, jsonl_path=jsonl_path, dry_run=dry)
    elif args.fetch or args.all:
        print("=== Fetch from Open Library ===")
        from app.openlibrary_client import ol_http_proxy

        proxy = ol_http_proxy()
        if proxy:
            print(f"Using HTTP proxy for Open Library: {proxy}")
        else:
            print(
                "No OL_HTTP_PROXY / TELEGRAM_HTTP_PROXY set — direct connection to openlibrary.org.\n"
                "If fetch times out, add TELEGRAM_HTTP_PROXY=socks5://127.0.0.1:1097 to .env "
                "(same VPN as Telegram), or use --from-goodreads instead.\n"
            )
        await fetch_missing_ol_rows(entries, store, jsonl_path=jsonl_path, dry_run=dry)

    if args.enrich or args.all:
        print("\n=== Enrich shelf JSONL (Ollama) ===")
        await enrich_shelf_jsonl(
            jsonl_path,
            concurrency=args.concurrency,
            model=args.model,
            dry_run=dry,
        )

    if args.load_db or args.all:
        print("\n=== Load into books_ol (--append) ===")
        await load_shelf_into_db(jsonl_path, args.db, dry_run=dry)

    if args.link or args.all:
        print("\n=== Link custom list rows ===")
        await link_shelf_rows(store, phone, entries, dry_run=dry)

    if args.all and not dry:
        entries, report = await audit_shelf(store, phone)
        print("\n=== Final audit ===")
        print_report(report, entries)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ingest + enrich read/want shelf titles into books_ol (playtest prep)"
    )
    parser.add_argument("--phone", default=DEFAULT_PHONE, help="User phone (default: SHELF_INGEST_PHONE or tg:5988752925)")
    parser.add_argument("--jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--db", type=Path, default=None)
    parser.add_argument("--dry-run", action="store_true", help="Audit only; print planned actions")
    parser.add_argument("--fetch", action="store_true", help="OL fetch missing titles → shelf JSONL")
    parser.add_argument(
        "--from-goodreads",
        action="store_true",
        help="Seed missing titles from local Goodreads books table (no Open Library)",
    )
    parser.add_argument("--enrich", action="store_true", help="Ollama enrich shelf JSONL")
    parser.add_argument("--load-db", action="store_true", help="Upsert shelf JSONL into books_ol")
    parser.add_argument("--link", action="store_true", help="Upgrade custom read/want rows to catalog ids")
    parser.add_argument(
        "--all",
        action="store_true",
        help="seed/fetch → enrich → load-db → link (use --from-goodreads to skip OL)",
    )
    parser.add_argument(
        "--titles",
        type=str,
        default=None,
        help="Comma-separated title substrings to process (e.g. \"Crime and Punishment,Animal Farm\")",
    )
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument(
        "--model",
        type=str,
        default=os.getenv("ENRICH_OLLAMA_MODEL", "").strip() or None,
    )
    args = parser.parse_args()

    if not any(
        [
            args.fetch,
            args.from_goodreads,
            args.enrich,
            args.load_db,
            args.link,
            args.all,
        ]
    ):
        args.dry_run = True

    asyncio.run(run(args))


if __name__ == "__main__":
    main()
