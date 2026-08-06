"""M1.9 Slice D — Telegram photo → OCR preview → confirm → Slice C apply.

Kept out of the LangGraph agent so this turn never runs recommend/retrieve.
"""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from app.onboarding import import_confirmation_follow_up
from app.pending_photo_import import (
    clear_pending_photo_import,
    get_pending_photo_import,
    preview_from_pending,
    set_pending_photo_import,
)
from app.photo_import_apply import (
    apply_photo_import_preview,
    photo_ingest_uploads_root,
    sanitize_photo_user_id,
)
from app.photo_import_preview import (
    PhotoImportPreview,
    build_photo_import_preview,
    get_candidate_cleaner,
)
from app.photo_ocr import ocr_image
from app.store import Store
from app.telegram_client import download_telegram_file
from app.telegram_keyboards import inline_button, inline_keyboard

logger = logging.getLogger(__name__)

PHOTO_IMPORT_CALLBACK_PREFIX = "pi:"
PhotoImportAction = Literal["import", "import_all", "skip", "pick"]

_IMAGE_MIME_PREFIXES = ("image/",)
_IMAGE_DOC_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic", ".bmp"}

_IMPORT_TEXT_RE = re.compile(
    r"^(?:import(?:\s+confident)?|yes|yep|yeah|ok|okay|confirm|add(?:\s+them)?)$",
    re.I,
)
_IMPORT_ALL_TEXT_RE = re.compile(
    r"^(?:import\s+all|add\s+all|include\s+review)$",
    re.I,
)
_SKIP_TEXT_RE = re.compile(
    r"^(?:skip|cancel|no|nope|discard|never\s*mind|nvm)$",
    re.I,
)
# "1, 4, 6" / "1-7" / "import 1-7, 10" / "add 2"
_PICK_RE = re.compile(
    r"^(?:(?:import|add|pick|take)\s+)?"
    r"("
    r"\d+(?:\s*[-–—]\s*\d+)?(?:\s*[,;|&]+\s*\d+(?:\s*[-–—]\s*\d+)?|\s+\d+(?:\s*[-–—]\s*\d+)?)*"
    r"|"
    r"\d+"
    r")\s*$",
    re.I,
)

_MAX_PREVIEW_LINES = 40
_RANGE_TOKEN_RE = re.compile(r"^(\d+)\s*[-–—]\s*(\d+)$")


@dataclass
class PhotoImportCommand:
    action: PhotoImportAction
    row_indices: list[int] | None = None  # 0-based into preview.rows


def _preview_row_sort_key(row: Any) -> tuple[int, str]:
    """confident (0) → catalog needs_review (1) → custom (2)."""
    title = (getattr(row, "catalog_title", None) or getattr(row, "ocr_title", None) or "").casefold()
    if not getattr(row, "needs_review", True):
        return (0, title)
    if getattr(row, "catalog_book_id", None) is not None:
        return (1, title)
    return (2, title)


def sort_preview_rows_for_display(rows: list[Any]) -> list[Any]:
    """Stable-ish sort: confident → needs a look → custom (then title)."""
    return sorted(rows or [], key=_preview_row_sort_key)


def photo_import_callback_data(action: PhotoImportAction) -> str:
    return f"{PHOTO_IMPORT_CALLBACK_PREFIX}{action}"


def parse_photo_import_callback(data: str) -> PhotoImportAction | None:
    raw = (data or "").strip()
    if not raw.startswith(PHOTO_IMPORT_CALLBACK_PREFIX):
        return None
    action = raw[len(PHOTO_IMPORT_CALLBACK_PREFIX) :].strip()
    if action in {"import", "import_all", "skip"}:
        return action  # type: ignore[return-value]
    return None


def _expand_pick_token(token: str) -> list[int]:
    """Expand ``3`` or ``1-7`` into 1-based display numbers."""
    t = token.strip()
    if not t:
        return []
    m = _RANGE_TOKEN_RE.match(t)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        if a > b:
            a, b = b, a
        # Cap absurd ranges (typos like 1-9999)
        if b - a > 200:
            return []
        return list(range(a, b + 1))
    if t.isdigit():
        return [int(t)]
    return []


def parse_photo_import_row_picks(text: str) -> list[int] | None:
    """Parse 1-based display numbers into 0-based row indices.

    Examples: ``1, 4, 6`` · ``1-7`` · ``1-7, 10`` · ``import 1 4`` · ``add 2``
    """
    s = (text or "").strip()
    if (
        not s
        or _IMPORT_TEXT_RE.match(s)
        or _IMPORT_ALL_TEXT_RE.match(s)
        or _SKIP_TEXT_RE.match(s)
    ):
        return None
    m = _PICK_RE.match(s)
    if not m:
        return None
    body = m.group(1)
    # Split on commas / ; / | / & / whitespace, keep range tokens intact
    tokens = re.split(r"[,;|&]+|\s+", body)
    nums: list[int] = []
    for tok in tokens:
        nums.extend(_expand_pick_token(tok))
    if not nums:
        return None
    out: list[int] = []
    seen: set[int] = set()
    for n in nums:
        if n < 1:
            continue
        idx = n - 1
        if idx in seen:
            continue
        seen.add(idx)
        out.append(idx)
    return out or None


def resolve_photo_import_command(text: str) -> PhotoImportCommand | None:
    s = (text or "").strip()
    if not s:
        return None
    if _SKIP_TEXT_RE.match(s):
        return PhotoImportCommand("skip")
    if _IMPORT_ALL_TEXT_RE.match(s):
        return PhotoImportCommand("import_all")
    picks = parse_photo_import_row_picks(s)
    if picks is not None:
        return PhotoImportCommand("pick", row_indices=picks)
    if _IMPORT_TEXT_RE.match(s):
        return PhotoImportCommand("import")
    return None


def looks_like_photo_import_reply(text: str) -> bool:
    return resolve_photo_import_command(text) is not None


def resolve_photo_import_text_action(text: str) -> PhotoImportAction | None:
    """Compat helper — action only (no pick indices). Prefer resolve_photo_import_command."""
    cmd = resolve_photo_import_command(text)
    return cmd.action if cmd else None


def extract_image_file_id(message: dict[str, Any]) -> tuple[str, str] | None:
    """Return (file_id, suggested_ext) for photo or image document, else None."""
    photos = message.get("photo")
    if isinstance(photos, list) and photos:
        best = photos[-1]
        if isinstance(best, dict) and best.get("file_id"):
            return str(best["file_id"]), ".jpg"

    doc = message.get("document")
    if isinstance(doc, dict) and doc.get("file_id"):
        mime = str(doc.get("mime_type") or "").lower()
        name = str(doc.get("file_name") or "")
        suffix = Path(name).suffix.lower()
        if mime.startswith(_IMAGE_MIME_PREFIXES) or suffix in _IMAGE_DOC_SUFFIXES:
            ext = suffix if suffix in _IMAGE_DOC_SUFFIXES else ".jpg"
            return str(doc["file_id"]), ext
    return None


def extract_photo_message(update: dict[str, Any]) -> tuple[int, dict[str, Any]] | None:
    message = update.get("message")
    if not isinstance(message, dict):
        return None
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    if chat_id is None:
        return None
    if extract_image_file_id(message) is None:
        return None
    return int(chat_id), message


def photo_import_inline_keyboard(*, has_review_rows: bool) -> dict[str, Any]:
    row = [
        inline_button("Import", callback_data=photo_import_callback_data("import")),
        inline_button("Skip", callback_data=photo_import_callback_data("skip")),
    ]
    rows = [row]
    if has_review_rows:
        rows.append(
            [
                inline_button(
                    "Import all (incl. unsure)",
                    callback_data=photo_import_callback_data("import_all"),
                )
            ]
        )
    return inline_keyboard(rows)


def format_photo_import_preview_message(preview: PhotoImportPreview) -> str:
    rows = sort_preview_rows_for_display(list(preview.rows or []))
    confident = [r for r in rows if not r.needs_review]
    review = [r for r in rows if r.needs_review and r.catalog_book_id]
    custom = [r for r in rows if r.needs_review and not r.catalog_book_id]
    n, m, k = len(rows), len(confident), len(review) + len(custom)

    lines = [
        f"Found **{n}** book(s) in your photo — "
        f"**{m}** confident, **{len(review)}** need a look, **{len(custom)}** custom.",
        "",
    ]
    if not rows:
        lines.append(
            "I couldn't read any titles clearly. Try a closer shot of the spines "
            "(good light, less tilt), or paste the titles as text."
        )
        return "\n".join(lines)

    def _line(idx: int, r: Any) -> str:
        title = (r.catalog_title or r.ocr_title or "?").strip()
        author = (r.catalog_author or r.ocr_author or "").strip()
        if not r.needs_review:
            flag = " _(confident)_"
        elif r.catalog_book_id:
            flag = " _(needs a look)_"
        else:
            flag = " _(not in catalog — custom)_"
        auth = f" — {author}" if author else ""
        return f"{idx}. *{title}*{auth}{flag}"

    def _tier(r: Any) -> int:
        return _preview_row_sort_key(r)[0]

    # Stable 1-based numbers matching sorted preview.rows (pending must use same order).
    shown = 0
    last_tier: int | None = None
    tier_headers = {
        0: "**Confident**",
        1: "**Needs a look**",
        2: "**Custom / unclear**",
    }
    for i, r in enumerate(rows):
        if shown >= _MAX_PREVIEW_LINES:
            break
        tier = _tier(r)
        if tier != last_tier:
            if shown > 0:
                lines.append("")
            lines.append(tier_headers[tier])
            last_tier = tier
        shown += 1
        lines.append(_line(i + 1, r))
    lines.append("")

    remaining = n - shown
    if remaining > 0:
        lines.append(f"_…and {remaining} more._")
        lines.append("")

    conf_end = len(confident)
    range_hint = f"`1-{conf_end}`" if conf_end >= 2 else "`1, 2`"
    lines.append(
        f"Reply with numbers or a range (e.g. {range_hint} or `1, 4, 6`), or tap "
        "**Import** (confident only) / **Import all** / **Skip**."
    )
    if review or custom:
        lines.append("")
        lines.append(
            "_Tip:_ If a real spine looks wrong or is missing, import what you like "
            "now, then paste the title (e.g. `add Supercommunicators`) or send a "
            "closer photo of that book."
        )
    return "\n".join(lines)


def format_photo_import_apply_reply(result: Any) -> str:
    """Confirm photo import in Reading Memory language (M1.91 Phase B)."""
    if getattr(result, "error", None) and result.error not in {None, "confirm_required"}:
        return (
            "Something went wrong saving those books — please try sending the photo again."
        )
    skipped = list(getattr(result, "skipped_review", None) or [])
    already = list(getattr(result, "already_on_list", None) or [])
    already_read = list(getattr(result, "already_read", None) or [])
    added = list(getattr(result, "added", None) or [])
    custom = list(getattr(result, "custom_added", None) or [])
    target = getattr(result, "target", "want") or "want"
    reason_note = (getattr(result, "reason_note", None) or "").strip() or None
    skipped_titles = already + already_read
    bucket = "want list" if target == "want" else "read list"

    lines: list[str] = []
    if added:
        noun = "book" if len(added) == 1 else "books"
        lines.append(f"Added {len(added)} {noun} to Reading Memory ({bucket}).")
        if custom:
            c_noun = "title" if len(custom) == 1 else "titles"
            sample = ", ".join(custom[:5])
            lines.append(
                f"Saved {len(custom)} custom {c_noun} not in the catalog"
                + (f" ({sample})." if sample else ".")
            )
        if reason_note:
            lines.append(f"Why: {reason_note}")
    elif skipped_titles:
        noun = "title" if len(skipped_titles) == 1 else "titles"
        names = ", ".join(skipped_titles[:8])
        if reason_note:
            # D7-aligned: already-saved photo re-confirm with a reason.
            lines.append(
                f"All selected {noun} were already in Reading Memory"
                + (f" (skipped: {names})." if names else ".")
            )
            lines.append(f"Only saved personal notes — Why: {reason_note}")
        else:
            lines.append(
                f"All selected {noun} were already in Reading Memory"
                + (f" (skipped: {names})." if names else ".")
            )
    else:
        lines.append("No new books were added to Reading Memory.")

    if skipped_titles and added:
        names = ", ".join(skipped_titles[:8])
        lines.append(
            f"Skipped {len(skipped_titles)} already saved"
            + (f" ({names})." if names else ".")
        )

    body = "\n".join(lines)
    show_menu = bool(added) or bool(reason_note)
    follow = f"\n\n{import_confirmation_follow_up()}" if show_menu else ""
    unsure = (
        f"\n\n_(Left {len(skipped)} unsure title(s) out — reply with numbers "
        f"like `1, 4` or tap Import all if you want those too.)_"
        if skipped and added
        else (
            f"\n\n_(Skipped {len(skipped)} unsure title(s).)_"
            if skipped and not added
            else ""
        )
    )
    return body + follow + unsure


async def download_message_image(
    message: dict[str, Any],
    *,
    user_id: str,
    uploads_root: Path | None = None,
) -> Path:
    extracted = extract_image_file_id(message)
    if extracted is None:
        raise ValueError("message has no photo/image document")
    file_id, ext = extracted
    root = (
        photo_ingest_uploads_root(uploads_root)
        / "_inbox"
        / sanitize_photo_user_id(user_id)
    )
    dest = root / f"{uuid.uuid4().hex}{ext}"
    return await download_telegram_file(file_id, dest)


async def build_preview_from_local_image(
    store: Store,
    image_path: Path | str,
) -> PhotoImportPreview:
    ocr = ocr_image(image_path)
    cleaner = get_candidate_cleaner(None)
    return await build_photo_import_preview(store, ocr, cleaner=cleaner)


async def handle_telegram_photo_message(
    store: Store,
    *,
    phone: str,
    chat_id: int,
    message: dict[str, Any],
    send_progress,
    send_preview,
    uploads_root: Path | None = None,
) -> None:
    """Download → OCR → preview → pending + keyboard. No DB list writes."""
    await send_progress("Reading your photo…")
    try:
        local_path = await download_message_image(
            message, user_id=phone, uploads_root=uploads_root
        )
    except Exception:
        logger.exception("photo download failed chat_id=%s", chat_id)
        await send_preview(
            "I couldn't download that photo — try sending it again as a photo "
            "(not a compressed forward if possible).",
            reply_markup=None,
        )
        return

    try:
        preview = await build_preview_from_local_image(store, local_path)
    except Exception:
        logger.exception("photo OCR/preview failed chat_id=%s path=%s", chat_id, local_path)
        await send_preview(
            "I hit a snag reading that photo — please try again in a moment.",
            reply_markup=None,
        )
        return

    if preview.error:
        await send_preview(
            f"I couldn't read that photo ({preview.error}). Try another shot?",
            reply_markup=None,
        )
        return

    preview.image_path = str(local_path)
    # Sort so display numbers match pending rows (confident → review → custom).
    preview.rows = sort_preview_rows_for_display(preview.rows)
    await set_pending_photo_import(store, phone, preview=preview, target="want")

    review_n = sum(1 for r in preview.rows if r.needs_review)
    text = format_photo_import_preview_message(preview)
    markup = (
        photo_import_inline_keyboard(has_review_rows=review_n > 0)
        if preview.rows
        else None
    )
    await send_preview(text, reply_markup=markup)


async def apply_pending_photo_import_action(
    store: Store,
    phone: str,
    action: PhotoImportAction,
    *,
    row_indices: list[int] | None = None,
    uploads_root: Path | None = None,
) -> tuple[str, bool]:
    """Apply or discard pending preview. Returns (reply_text, cleared)."""
    pending = await get_pending_photo_import(store, phone)
    if not pending:
        return (
            "I don't have a photo import waiting — send a shelf or cover photo first.",
            False,
        )

    if action == "skip":
        await clear_pending_photo_import(store, phone)
        return ("Skipped — nothing was added from that photo.", True)

    preview = preview_from_pending(pending)
    if preview is None or not preview.rows:
        await clear_pending_photo_import(store, phone)
        return ("That photo preview expired or was empty — send the photo again.", True)

    target = pending.get("target") if pending.get("target") in {"want", "read"} else "want"

    if action == "pick":
        if not row_indices:
            return (
                "Which numbers should I import? Reply like `1, 4, 6` "
                "(using the numbers in the list above).",
                False,
            )
        valid = [i for i in row_indices if 0 <= i < len(preview.rows)]
        if not valid:
            return (
                f"Those numbers aren't in the list (1–{len(preview.rows)}). "
                "Try again, e.g. `1, 3`.",
                False,
            )
        invalid = [i + 1 for i in row_indices if not (0 <= i < len(preview.rows))]
        result = await apply_photo_import_preview(
            store,
            phone,
            preview,
            target=target,  # type: ignore[arg-type]
            confirm=True,
            row_indices=valid,
            uploads_root=uploads_root,
        )
        await clear_pending_photo_import(store, phone)
        reply = format_photo_import_apply_reply(result)
        if invalid:
            reply += (
                f"\n\n_(Ignored out-of-range numbers: "
                f"{', '.join(map(str, invalid))})_"
            )
        return reply, True

    include_review = action == "import_all"
    result = await apply_photo_import_preview(
        store,
        phone,
        preview,
        target=target,  # type: ignore[arg-type]
        confirm=True,
        include_needs_review=include_review,
        uploads_root=uploads_root,
    )
    await clear_pending_photo_import(store, phone)
    return format_photo_import_apply_reply(result), True
