#!/usr/bin/env python3
"""Slice C smoke: OCR → preview → (optional) confirm → want/read + saved image.

Usage:
  source tomewhisperer/bin/activate

  # Dry-run (no DB write) — shows what would import
  python scripts/smoke_photo_import_apply.py \\
    --image tests/fixtures/photo_ingest/cover_01.jpg \\
    --user-id test:photo_slice_c

  # Persist (requires --confirm)
  python scripts/smoke_photo_import_apply.py \\
    --image tests/fixtures/photo_ingest/cover_01.jpg \\
    --user-id test:photo_slice_c \\
    --target want \\
    --confirm

  # Also import low-confidence / custom rows
  python scripts/smoke_photo_import_apply.py \\
    --image tests/fixtures/photo_ingest/shelf_01.jpg \\
    --user-id test:photo_slice_c \\
    --confirm --include-review

  # M1.91 Phase B — provenance note + structured event metadata
  python scripts/smoke_photo_import_apply.py \\
    --image tests/fixtures/photo_ingest/cover_01.jpg \\
    --user-id test:photo_prov \\
    --confirm --source-label BookTok --reason "saw it on FYP"
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

from app.photo_import_apply import apply_photo_import_preview  # noqa: E402
from app.photo_import_preview import (  # noqa: E402
    build_photo_import_preview,
    get_candidate_cleaner,
)
from app.photo_ocr import ocr_image  # noqa: E402
from app.store import Store  # noqa: E402


async def _amain(args: argparse.Namespace) -> int:
    path = args.image
    if not path.is_file():
        print(f"Image not found: {path}", file=sys.stderr)
        return 2

    store = Store()
    await store.init_schema()
    cleaner = get_candidate_cleaner(args.cleaner)

    print(f"DB={store.db_path}", flush=True)
    print(f"OCR {path.name} …", flush=True)
    ocr = ocr_image(path)
    if ocr.error:
        print(f"OCR ERROR: {ocr.error}", file=sys.stderr)
        return 1

    preview = await build_photo_import_preview(store, ocr, cleaner=cleaner)
    print(
        f"preview rows={len(preview.rows)} cleaner={preview.cleaner_name} "
        f"screenshot_kind={preview.screenshot_kind} match_ms={preview.elapsed_ms}",
        flush=True,
    )
    for i, r in enumerate(preview.rows):
        cat = (
            f" → [{r.match_tier}] {r.catalog_title} | {r.catalog_author}"
            if r.catalog_book_id
            else f" → [{r.match_tier}] (custom)"
        )
        rev = " needs_review" if r.needs_review else ""
        auth = f" — {r.ocr_author}" if r.ocr_author else ""
        print(f"{i:2d}. {r.ocr_title}{auth}{cat}{rev}")

    result = await apply_photo_import_preview(
        store,
        args.user_id,
        preview,
        target=args.target,
        confirm=args.confirm,
        include_needs_review=args.include_review,
        uploads_root=args.uploads_root,
        reason=args.reason,
        source_person=args.source_person,
        source_label=args.source_label,
    )

    print("\n=== APPLY ===", flush=True)
    print(f"confirmed={result.confirmed} target={result.target}")
    if result.error:
        print(f"error={result.error}")
    print(f"selected={result.selected_count} skipped_review={len(result.skipped_review)}")
    if result.skipped_review:
        print(f"  skipped: {result.skipped_review[:12]}")
    print(f"added={result.added}")
    print(f"custom_added={result.custom_added}")
    print(f"already_on_list={result.already_on_list}")
    print(f"already_read={result.already_read}")
    print(f"saved_image_path={result.saved_image_path}")
    print(f"import_batch_id={result.import_batch_id}")
    print(f"photo_event_id={result.photo_event_id}")
    print(f"source_type={result.source_type}")
    print(f"reason_note={result.reason_note}")

    if args.confirm and result.confirmed and not result.error:
        wants = await store.get_want_list(args.user_id)
        reads = await store.get_read_list(args.user_id)
        events = await store.get_reading_events(args.user_id, limit=20)
        photo_events = [e for e in events if e.get("event_type") == "photo_import"]
        title_events = [
            e
            for e in events
            if e.get("event_type") in {"added_to_tbr", "imported"}
        ]
        print("\n=== VERIFY ===", flush=True)
        print(f"want_list_count={len(wants)} read_list_count={len(reads)}")
        print(f"photo_import_events={len(photo_events)}")
        if wants:
            sample = wants[0]
            print(f"sample_want_note={sample.get('want_note')!r}")
        if title_events:
            meta = title_events[0].get("metadata") or {}
            if isinstance(meta, str):
                meta = json.loads(meta)
            print(f"sample_title_event_meta={meta}")
        if result.saved_image_path:
            p = Path(result.saved_image_path)
            print(f"image_exists={p.is_file()} size={p.stat().st_size if p.is_file() else 0}")

    if args.json:
        print(json.dumps({"preview": preview.to_dict(), "apply": result.to_dict()}, indent=2))

    if result.error and result.error != "confirm_required":
        return 1
    if args.confirm and not result.confirmed:
        return 1
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="M1.9 Slice C — photo import apply")
    ap.add_argument("--image", type=Path, required=True, help="Photo / fixture path")
    ap.add_argument(
        "--user-id",
        default="test:photo_slice_c",
        help="User phone / tg id for lists (default test:photo_slice_c)",
    )
    ap.add_argument(
        "--target",
        choices=("want", "read"),
        default="want",
        help="List to write (default want)",
    )
    ap.add_argument(
        "--confirm",
        action="store_true",
        help="Actually write DB + save image (required to persist)",
    )
    ap.add_argument(
        "--include-review",
        action="store_true",
        help="Also import needs_review rows (low / custom)",
    )
    ap.add_argument(
        "--cleaner",
        default=None,
        help="identity | qwen2.5:3b | ollama:MODEL",
    )
    ap.add_argument(
        "--uploads-root",
        type=Path,
        default=None,
        help="Override data/uploads/photo_ingest root",
    )
    ap.add_argument("--reason", default=None, help="M1.91 human reason note")
    ap.add_argument("--source-person", default=None, help="M1.91 recommender (optional)")
    ap.add_argument("--source-label", default=None, help="M1.91 label e.g. BookTok")
    ap.add_argument("--json", action="store_true", help="Dump preview+apply JSON")
    return asyncio.run(_amain(ap.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
