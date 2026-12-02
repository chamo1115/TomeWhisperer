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
    is_awaiting_photo_reason,
    preview_from_pending,
    set_pending_photo_import,
    update_pending_photo_import,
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
_USE_CAPTION_RE = re.compile(
    r"^(?:use\s+caption|caption|yes\s+caption|use\s+it)$",
    re.I,
)
_REASON_SKIP_RE = re.compile(
    r"^(?:skip|no\s+reason|none|n\/a|na|just\s+import|import(?:\s+anyway)?|"
    r"no\s+thanks|without\s+(?:a\s+)?(?:note|reason)|-)$",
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


def looks_like_photo_reason_skip(text: str) -> bool:
    return bool(_REASON_SKIP_RE.match((text or "").strip()))


def looks_like_use_photo_caption(text: str) -> bool:
    return bool(_USE_CAPTION_RE.match((text or "").strip()))


def format_why_save_prompt(*, caption: str | None = None) -> str:
    """M1.91b — optional shared reason before apply."""
    lines = [
        "**Why save these?** (optional)",
        "Reply with a short reason that applies to all of them — "
        "or *skip* to import without a note.",
    ]
    cap = (caption or "").strip()
    if cap:
        lines.append(f'\nYour photo caption: "{cap}"')
        lines.append("Reply *use caption* to save that as the reason.")
    return "\n".join(lines)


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
    """Confirm photo import in Reading Memory language (M1.91 Phase B / M1.91b.5)."""
    if getattr(result, "error", None) and result.error not in {None, "confirm_required"}:
        return (
            "Something went wrong saving those books — please try sending the photo again."
        )
    skipped = list(getattr(result, "skipped_review", None) or [])
    already = list(getattr(result, "already_on_list", None) or [])
    already_read = list(getattr(result, "already_read", None) or [])
    notes_kept = list(getattr(result, "already_read_notes_kept", None) or [])
    notes_saved = int(getattr(result, "notes_saved", 0) or 0)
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
        lines.append(
            f"All selected {noun} were already in Reading Memory"
            + (f" ({names})." if names else ".")
        )
        if notes_saved > 0 and reason_note:
            if notes_kept and not already:
                # Want-target import that only hit already-read titles.
                from app.want_list_log import format_already_read_on_want_lines

                lines.extend(
                    format_already_read_on_want_lines(
                        already_read, notes_kept=notes_kept
                    )
                )
            elif notes_kept and already:
                lines.append(
                    "Can't move already-read titles onto your want list, "
                    "but I kept your note on the read list where needed."
                )
            else:
                lines.append("Saved your personal note on the existing title(s).")
            lines.append(f"Why: {reason_note}")
        elif reason_note and notes_saved == 0:
            # Honest: user typed a Why but nothing was persisted.
            lines.append(
                "I couldn't save that Why on those titles — "
                "try again, or paste the note for a specific book."
            )
    else:
        lines.append("No new books were added to Reading Memory.")

    if skipped_titles and added:
        names = ", ".join(skipped_titles[:8])
        lines.append(
            f"Already saved ({len(skipped_titles)}): "
            + (names if names else "see above")
            + "."
        )
        if notes_kept:
            from app.want_list_log import format_already_read_on_want_lines

            lines.extend(
                format_already_read_on_want_lines(already_read, notes_kept=notes_kept)
            )
        if reason_note and notes_saved > 0 and not any(
            ln.startswith("Why:") for ln in lines
        ):
            lines.append(f"Why: {reason_note}")

    body = "\n".join(lines)
    show_menu = bool(added) or notes_saved > 0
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
    caption = (message.get("caption") or "").strip() or None
    # M1.74 Add books hub may pin Want vs Already read before the photo arrives.
    target = "want"
    try:
        from app.moment_nav import clear_pending_capture, get_pending_capture

        pending_capture = await get_pending_capture(store, phone)
        if pending_capture and pending_capture.get("destination") in {"want", "read"}:
            target = str(pending_capture["destination"])
            await clear_pending_capture(store, phone)
    except Exception:
        logger.debug("photo capture destination lookup failed", exc_info=True)
    await set_pending_photo_import(
        store, phone, preview=preview, target=target, caption=caption
    )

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
    ask_reason: bool = True,
) -> tuple[str, bool]:
    """Start or discard pending preview.

    For import / import_all / pick: by default stash the selection and ask
    **Why save these?** (M1.91b) instead of applying immediately.
    Returns (reply_text, cleared).
    """
    pending = await get_pending_photo_import(store, phone)
    if not pending:
        return (
            "I don't have a photo import waiting — send a shelf or cover photo first.",
            False,
        )

    if action == "skip":
        # During Why-save step, "skip" means import with no reason (handled elsewhere).
        # During preview, skip discards the batch.
        if is_awaiting_photo_reason(pending):
            return await complete_pending_photo_import_with_reason(
                store, phone, reason=None, uploads_root=uploads_root
            )
        await clear_pending_photo_import(store, phone)
        return ("Skipped — nothing was added from that photo.", True)

    preview = preview_from_pending(pending)
    if preview is None or not preview.rows:
        await clear_pending_photo_import(store, phone)
        return ("That photo preview expired or was empty — send the photo again.", True)

    target = pending.get("target") if pending.get("target") in {"want", "read"} else "want"
    include_review = action == "import_all"
    indices: list[int] | None = None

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
        invalid_display = [i + 1 for i in row_indices if not (0 <= i < len(preview.rows))]
        indices = valid
    elif action == "import":
        indices = None
        include_review = False
        invalid_display = []
    elif action == "import_all":
        indices = None
        include_review = True
        invalid_display = []
    else:
        return ("I didn't understand that photo action — try Import or Skip.", False)

    if ask_reason:
        await update_pending_photo_import(
            store,
            phone,
            awaiting_reason=True,
            pending_action=action,
            row_indices=indices,
            include_needs_review=include_review,
            target=target,
            invalid_display=invalid_display,
        )
        caption = str(pending.get("caption") or "").strip() or None
        prompt = format_why_save_prompt(caption=caption)
        if invalid_display:
            prompt += (
                f"\n\n_(Ignored out-of-range numbers: "
                f"{', '.join(map(str, invalid_display))})_"
            )
        return prompt, False

    # Direct apply (tests / scripts).
    return await _apply_pending_selection(
        store,
        phone,
        pending=pending,
        preview=preview,
        target=target,  # type: ignore[arg-type]
        include_needs_review=include_review,
        row_indices=indices,
        reason=None,
        uploads_root=uploads_root,
        invalid_display=invalid_display,
    )


async def complete_pending_photo_import_with_reason(
    store: Store,
    phone: str,
    *,
    reason: str | None,
    uploads_root: Path | None = None,
) -> tuple[str, bool]:
    """Finish Why-save step: apply pending selection with optional shared reason."""
    pending = await get_pending_photo_import(store, phone)
    if not pending or not is_awaiting_photo_reason(pending):
        return (
            "I don't have a photo import waiting for a reason — "
            "send a photo and tap Import first.",
            False,
        )

    preview = preview_from_pending(pending)
    if preview is None or not preview.rows:
        await clear_pending_photo_import(store, phone)
        return ("That photo preview expired or was empty — send the photo again.", True)

    action = pending.get("pending_action") or "import"
    target = pending.get("target") if pending.get("target") in {"want", "read"} else "want"
    include_review = bool(pending.get("include_needs_review")) or action == "import_all"
    indices = pending.get("row_indices")
    if isinstance(indices, list):
        indices = [int(i) for i in indices]
    else:
        indices = None

    note = (reason or "").strip() or None
    invalid_display = pending.get("invalid_display") or []
    if not isinstance(invalid_display, list):
        invalid_display = []
    return await _apply_pending_selection(
        store,
        phone,
        pending=pending,
        preview=preview,
        target=target,  # type: ignore[arg-type]
        include_needs_review=include_review,
        row_indices=indices,
        reason=note,
        uploads_root=uploads_root,
        invalid_display=[
            int(x)
            for x in invalid_display
            if isinstance(x, int) or (isinstance(x, str) and x.isdigit())
        ],
    )


async def handle_pending_photo_reason_reply(
    store: Store,
    phone: str,
    text: str,
    *,
    uploads_root: Path | None = None,
) -> tuple[str, bool] | None:
    """
    If awaiting Why-save, consume the reply and apply.
    Returns None when not awaiting a reason.
    """
    pending = await get_pending_photo_import(store, phone)
    if not is_awaiting_photo_reason(pending):
        return None

    raw = (text or "").strip()
    if not raw or looks_like_photo_reason_skip(raw):
        return await complete_pending_photo_import_with_reason(
            store, phone, reason=None, uploads_root=uploads_root
        )
    if looks_like_use_photo_caption(raw):
        caption = str((pending or {}).get("caption") or "").strip() or None
        return await complete_pending_photo_import_with_reason(
            store, phone, reason=caption, uploads_root=uploads_root
        )
    # Don't treat Import / picks as a reason while awaiting Why-save.
    if resolve_photo_import_command(raw) is not None:
        return (
            "Almost there — reply with a short *why*, *use caption*, or *skip* "
            "to finish importing.",
            False,
        )
    return await complete_pending_photo_import_with_reason(
        store, phone, reason=raw, uploads_root=uploads_root
    )


async def _apply_pending_selection(
    store: Store,
    phone: str,
    *,
    pending: dict[str, Any],
    preview: PhotoImportPreview,
    target: str,
    include_needs_review: bool,
    row_indices: list[int] | None,
    reason: str | None,
    uploads_root: Path | None,
    invalid_display: list[int] | None = None,
) -> tuple[str, bool]:
    result = await apply_photo_import_preview(
        store,
        phone,
        preview,
        target=target,  # type: ignore[arg-type]
        confirm=True,
        include_needs_review=include_needs_review,
        row_indices=row_indices,
        uploads_root=uploads_root,
        reason=reason,
    )
    await clear_pending_photo_import(store, phone)
    reply = format_photo_import_apply_reply(result)
    ignored = invalid_display or []
    if ignored:
        reply += (
            f"\n\n_(Ignored out-of-range numbers: "
            f"{', '.join(map(str, ignored))})_"
        )
    return reply, True
