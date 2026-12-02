"""Telegram book detail card renderer (M1.74 / M1.74.9).

Card job: identity + catalog teaser (genres/blurb) + actions.
Full meaning-recovery lives behind **Memory** (M1.73b + receipts), not on the caption.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal, Sequence

from app.covers import resolve_cover_url
from app.telegram_format import escape_html
from app.telegram_keyboards import inline_button, inline_keyboard

BookListStatus = Literal["want", "read", "reading", "unknown"]
BookCardAction = Literal[
    "open",
    "why",
    "find",
    "more",
    "back",
    "notes",
    "who",
    "discuss",
    "whisper",
    "like",
    "status",
    "stW",  # change status → Want (TBR)
    "stR",  # change status → Finished / read
    "stS",  # change status → Started reading
    "stD",  # change status → DNF
    "stP",  # change status → back to TBR (clear in-progress)
    "remove",
    "rmok",  # confirm remove
    "rmno",  # cancel remove
]

CALLBACK_PREFIX = "bc:"
# Telegram callback_data hard limit is 64 bytes.
_MAX_CALLBACK_BYTES = 64
_SHORT_WHY_MAX = 180
_CAPTION_MAX = 1024

_RECOMMENDED_BY_RE = re.compile(
    r"^Recommended by\s+([^—\n]+?)(?:\s*[—\-–]\s*|\s*$)",
    re.I,
)
_VIA_RE = re.compile(r"\bvia\s+([A-Za-z0-9][\w\s.&'-]{0,40})", re.I)


@dataclass(frozen=True)
class BookCardRef:
    """Stable handle for callbacks. Catalog ids preferred; custom titles hashed."""

    kind: Literal["id", "custom"]
    book_id: int | None = None
    custom_key: str | None = None  # short token, not full title

    def encode(self) -> str:
        if self.kind == "id" and self.book_id is not None:
            return f"i{int(self.book_id)}"
        key = (self.custom_key or "").strip()
        if not key:
            raise ValueError("custom BookCardRef requires custom_key")
        return f"c{key}"

    @classmethod
    def decode(cls, raw: str) -> BookCardRef | None:
        token = (raw or "").strip()
        if not token:
            return None
        if token.startswith("i") and token[1:].isdigit():
            return cls(kind="id", book_id=int(token[1:]))
        if token.startswith("c") and len(token) > 1:
            return cls(kind="custom", custom_key=token[1:])
        return None


@dataclass(frozen=True)
class BookCard:
    title: str
    author: str | None
    status: BookListStatus
    status_label: str | None
    short_why: str
    cover_url: str | None
    caption_html: str
    caption_plain: str
    reply_markup: dict[str, Any]
    ref: BookCardRef
    has_cover: bool


def book_card_callback_data(action: BookCardAction, ref: BookCardRef) -> str:
    data = f"{CALLBACK_PREFIX}{action}:{ref.encode()}"
    if len(data.encode("utf-8")) > _MAX_CALLBACK_BYTES:
        raise ValueError(f"callback_data too long ({len(data)}): {data!r}")
    return data


def parse_book_card_callback(data: str) -> tuple[BookCardAction, BookCardRef] | None:
    raw = (data or "").strip()
    if not raw.startswith(CALLBACK_PREFIX):
        return None
    body = raw[len(CALLBACK_PREFIX) :]
    if ":" not in body:
        return None
    action_s, ref_s = body.split(":", 1)
    actions: set[str] = {
        "open",
        "why",
        "find",
        "more",
        "back",
        "notes",
        "who",
        "discuss",
        "whisper",
        "like",
        "status",
        "stW",
        "stR",
        "stS",
        "stD",
        "stP",
        "remove",
        "rmok",
        "rmno",
    }
    if action_s not in actions:
        return None
    ref = BookCardRef.decode(ref_s)
    if ref is None:
        return None
    return action_s, ref  # type: ignore[return-value]


def infer_list_status(row: dict[str, Any] | None) -> BookListStatus:
    if not row:
        return "unknown"
    if row.get("list_status") in {"want", "read", "reading"}:
        return row["list_status"]  # type: ignore[return-value]
    # Read rows usually carry finished_at / read_note without want_note key.
    if row.get("finished_at") is not None or (
        "read_note" in row and "want_note" not in row and "added_at" not in row
    ):
        return "read"
    if row.get("added_at") is not None or "want_note" in row:
        return "want"
    return "unknown"


def status_label_for(status: BookListStatus) -> str | None:
    if status == "want":
        return "Want to read"
    if status == "reading":
        return "Currently reading"
    if status == "read":
        return "Finished"
    return None


def custom_card_key(title: str, author: str | None = None) -> str:
    """Short stable token for custom-list books (callback budget)."""
    import hashlib

    blob = f"{(title or '').strip().casefold()}|{(author or '').strip().casefold()}"
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()[:10]


def ref_from_row(row: dict[str, Any]) -> BookCardRef:
    book_id = row.get("id")
    if book_id is not None:
        try:
            return BookCardRef(kind="id", book_id=int(book_id))
        except (TypeError, ValueError):
            pass
    return BookCardRef(
        kind="custom",
        custom_key=custom_card_key(str(row.get("title") or ""), row.get("author")),
    )


def _collapse_ws(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def _truncate_short_why(text: str, *, max_len: int = _SHORT_WHY_MAX) -> str:
    text = _collapse_ws(text)
    if len(text) <= max_len:
        return text
    cut = text[: max_len - 1]
    # Prefer word boundary.
    sp = cut.rfind(" ")
    if sp >= max_len // 2:
        cut = cut[:sp]
    return cut.rstrip(".,;: ") + "…"


def _strip_recommended_by_prefix(note: str) -> tuple[str | None, str]:
    """Return (person, remainder) when note starts with Recommended by …"""
    note = (note or "").strip()
    m = _RECOMMENDED_BY_RE.match(note)
    if not m:
        return None, note
    person = m.group(1).strip().rstrip(",")
    rest = note[m.end() :].strip()
    rest = re.sub(r"^via\s+[^—\n]+?\s*[—\-–]\s*", "", rest, flags=re.I).strip()
    return person or None, rest


def _friend_names(friends: Sequence[dict[str, Any]] | None) -> list[str]:
    names: list[str] = []
    seen: set[str] = set()
    for f in friends or []:
        name = (f.get("sender_name") or f.get("source_person") or "").strip()
        if not name:
            continue
        key = name.casefold()
        if key in seen:
            continue
        seen.add(key)
        names.append(name)
    return names


def _join_names(names: list[str]) -> str:
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return f"{', '.join(names[:-1])}, and {names[-1]}"


def _source_label_from_note(note: str) -> str | None:
    m = _VIA_RE.search(note or "")
    if not m:
        return None
    return m.group(1).strip()


def _genre_teaser(row: dict[str, Any]) -> str | None:
    """First few genre/subject tags for the card teaser (catalog only).

    Filters OL metadata junk (``=2020-10-18``, ``New York Times reviewed``, …)
    so the teaser stays genre-like; otherwise callers fall through to blurb.
    """
    from app.subject_clean import genre_teaser_tags

    raw = row.get("genres") or row.get("subjects") or ""
    parts = genre_teaser_tags(raw, max_tags=3)
    if not parts:
        return None
    return " · ".join(parts)


def _blurb_teaser(row: dict[str, Any]) -> str | None:
    """One-line catalog description / pitch — not personal memory."""
    for key in ("llm_pitch_snippet", "description"):
        raw = (row.get(key) or "").strip()
        if raw and not _is_useless_catalog_blurb(raw, row):
            return _truncate_short_why(raw, max_len=_SHORT_WHY_MAX)
    return None


_AUTHOR_NOVEL_RE = re.compile(
    r"^(?P<author>.+?)\s+novels?\s*[.!]?\s*$",
    re.I,
)


def _is_useless_catalog_blurb(text: str, row: dict[str, Any] | None = None) -> bool:
    """True for placeholder blurbs like ``John Grisham novel.`` that waste caption space."""
    cleaned = _collapse_ws(text or "")
    if len(cleaned) < 24:
        return True
    m = _AUTHOR_NOVEL_RE.match(cleaned)
    if not m:
        return False
    author = (row or {}).get("author") or ""
    primary = str(author).split(",")[0].strip()
    blurb_author = m.group("author").strip()
    if not primary:
        return True
    return blurb_author.casefold() in primary.casefold() or primary.casefold() in blurb_author.casefold()


def build_short_why(
    row: dict[str, Any] | None,
    *,
    friends: Sequence[dict[str, Any]] | None = None,
    status: BookListStatus | None = None,
) -> str:
    """1–2 line catalog teaser (genres → blurb). Memory lives behind Memory button.

    ``friends`` kept for call-site compatibility; not used for the V1 teaser.
    """
    del friends  # unused — Memory owns friend/why copy
    row = row or {}
    st = status or infer_list_status(row)
    genres = _genre_teaser(row)
    if genres:
        return genres
    blurb = _blurb_teaser(row)
    if blurb:
        return blurb
    # Status-only fallback — no fake memory, no "tap Memory" nags.
    if st == "want":
        return "On your want list"
    if st == "read":
        return "Finished"
    return ""


def format_card_caption(
    *,
    title: str,
    author: str | None,
    status_label: str | None,
    short_why: str,
    html: bool = True,
    has_cover: bool = True,
) -> str:
    title = (title or "Untitled").strip() or "Untitled"
    author = (author or "").strip() or None
    short_why = _collapse_ws(short_why)
    if author:
        cover_placeholder = f"{title} by {author} — cover image"
    else:
        cover_placeholder = f"{title} — cover image"
    if html:
        lines = [f"<b>{escape_html(title)}</b>"]
        if author:
            lines.append(f"by {escape_html(author)}")
        if status_label:
            lines.append(f"Status: {escape_html(status_label)}")
        if not has_cover:
            lines.append("")
            lines.append(f"<i>[{escape_html(cover_placeholder)}]</i>")
        if short_why:
            lines.append("")
            lines.append(escape_html(short_why))
        text = "\n".join(lines)
    else:
        lines = [title]
        if author:
            lines.append(f"by {author}")
        if status_label:
            lines.append(f"Status: {status_label}")
        if not has_cover:
            lines.append("")
            lines.append(f"[{cover_placeholder}]")
        if short_why:
            lines.append("")
            lines.append(short_why)
        text = "\n".join(lines)
    if len(text) > _CAPTION_MAX:
        text = text[: _CAPTION_MAX - 1].rstrip() + "…"
    return text


def book_card_actions_keyboard(
    ref: BookCardRef,
    *,
    status: BookListStatus = "unknown",
) -> dict[str, Any]:
    """M1.74.9 primary row: Memory · Will I like / What I thought · Find · More."""
    like_label = "What I thought" if status == "read" else "Will I like this?"
    return inline_keyboard(
        [
            [
                inline_button(
                    "Memory",
                    callback_data=book_card_callback_data("why", ref),
                ),
                inline_button(
                    like_label,
                    callback_data=book_card_callback_data("like", ref),
                ),
            ],
            [
                inline_button(
                    "Find",
                    callback_data=book_card_callback_data("find", ref),
                ),
                inline_button(
                    "More",
                    callback_data=book_card_callback_data("more", ref),
                ),
            ],
        ]
    )


def open_card_offer_keyboard(ref: BookCardRef) -> dict[str, Any]:
    """Inline CTA after a single-book add/import (M1.74.2)."""
    return inline_keyboard(
        [
            [
                inline_button(
                    "Open card",
                    callback_data=book_card_callback_data("open", ref),
                )
            ]
        ]
    )


def book_card_more_keyboard(
    ref: BookCardRef,
    *,
    status: BookListStatus = "unknown",
) -> dict[str, Any]:
    """Expanded More menu (M1.74.9 — Who/Notes/like hidden; Memory owns those jobs)."""
    del status  # reserved for future Currently reading chips
    rows: list[list[dict[str, Any]]] = [
        [
            inline_button(
                "Discuss",
                callback_data=book_card_callback_data("discuss", ref),
            ),
            inline_button(
                "Whisper",
                callback_data=book_card_callback_data("whisper", ref),
            ),
        ],
        [
            inline_button(
                "Change status",
                callback_data=book_card_callback_data("status", ref),
            ),
            inline_button(
                "Remove",
                callback_data=book_card_callback_data("remove", ref),
            ),
        ],
        [
            inline_button(
                "« Back",
                callback_data=book_card_callback_data("back", ref),
            )
        ],
    ]
    return inline_keyboard(rows)


def book_card_status_keyboard(
    ref: BookCardRef,
    *,
    status: BookListStatus,
) -> dict[str, Any]:
    """Status chooser under More → Change status."""
    rows: list[list[dict[str, Any]]] = []
    if status == "reading":
        rows.append(
            [
                inline_button(
                    "Mark as Finished",
                    callback_data=book_card_callback_data("stR", ref),
                )
            ]
        )
        rows.append(
            [
                inline_button(
                    "Did not finish (DNF)",
                    callback_data=book_card_callback_data("stD", ref),
                )
            ]
        )
        rows.append(
            [
                inline_button(
                    "Back to TBR only",
                    callback_data=book_card_callback_data("stP", ref),
                )
            ]
        )
    elif status == "want":
        rows.append(
            [
                inline_button(
                    "Started reading",
                    callback_data=book_card_callback_data("stS", ref),
                )
            ]
        )
        rows.append(
            [
                inline_button(
                    "Mark as Finished",
                    callback_data=book_card_callback_data("stR", ref),
                )
            ]
        )
    elif status == "read":
        rows.append(
            [
                inline_button(
                    "Put on Want (TBR)",
                    callback_data=book_card_callback_data("stW", ref),
                )
            ]
        )
    rows.append(
        [
            inline_button(
                "« Back",
                callback_data=book_card_callback_data("more", ref),
            )
        ]
    )
    return inline_keyboard(rows)


def book_card_remove_confirm_keyboard(ref: BookCardRef) -> dict[str, Any]:
    return inline_keyboard(
        [
            [
                inline_button(
                    "Yes, remove",
                    callback_data=book_card_callback_data("rmok", ref),
                ),
                inline_button(
                    "Cancel",
                    callback_data=book_card_callback_data("rmno", ref),
                ),
            ]
        ]
    )


def build_book_card(
    row: dict[str, Any],
    *,
    friends: Sequence[dict[str, Any]] | None = None,
    status: BookListStatus | None = None,
    cover_url: str | None = None,
    derive_cover: bool = True,
) -> BookCard:
    """Pure renderer: caption + keyboard + cover URL (no network, no send).

    ``derive_cover=False`` uses only an explicit ``cover_url`` (or a stored
    ``cover_url`` on the row) — never invents an unverified ISBN cover that can
    render as a blank Telegram photo.
    """
    title = str(row.get("title") or "Untitled").strip() or "Untitled"
    author = (row.get("author") or "").strip() or None
    st = status or infer_list_status(row)
    label = status_label_for(st)
    short = build_short_why(row, friends=friends, status=st)
    ref = ref_from_row(row)
    explicit = (cover_url if cover_url is not None else "").strip()
    stored = (row.get("cover_url") or "").strip()
    if explicit.startswith("http://") or explicit.startswith("https://"):
        cover = explicit
    elif stored.startswith("http://") or stored.startswith("https://"):
        cover = stored
    elif derive_cover:
        cover = resolve_cover_url(row)
    else:
        cover = None
    has_cover = bool(cover)
    caption_html = format_card_caption(
        title=title,
        author=author,
        status_label=label,
        short_why=short,
        html=True,
        has_cover=has_cover,
    )
    caption_plain = format_card_caption(
        title=title,
        author=author,
        status_label=label,
        short_why=short,
        html=False,
        has_cover=has_cover,
    )
    return BookCard(
        title=title,
        author=author,
        status=st,
        status_label=label,
        short_why=short,
        cover_url=cover,
        caption_html=caption_html,
        caption_plain=caption_plain,
        reply_markup=book_card_actions_keyboard(ref, status=st),
        ref=ref,
        has_cover=has_cover,
    )


async def send_book_card(
    chat_id: int | str,
    card: BookCard,
    *,
    send_photo_fn: Any | None = None,
    send_message_fn: Any | None = None,
) -> dict[str, Any]:
    """Send photo+caption when cover URL exists; else plain text card.

    Reattach of the jobs keyboard must not trigger the text fallback — otherwise
    Telegram can show both a cover card and a duplicate text card.
    """
    from app.moment_nav import reattach_jobs_keyboard
    from app.telegram_client import send_message, send_photo

    send_p = send_photo_fn or send_photo
    send_m = send_message_fn or send_message
    sent: dict[str, Any] | None = None
    if card.cover_url:
        try:
            sent = await send_p(
                chat_id,
                card.cover_url,
                caption=card.caption_html,
                parse_mode="HTML",
                reply_markup=card.reply_markup,
            )
        except Exception:
            sent = None
    if sent is None:
        # Photo missing/failed — always show the no-cover placeholder line.
        text = card.caption_html
        if card.has_cover:
            text = format_card_caption(
                title=card.title,
                author=card.author,
                status_label=card.status_label,
                short_why=card.short_why,
                html=True,
                has_cover=False,
            )
        sent = await send_m(
            chat_id,
            text,
            parse_mode="HTML",
            reply_markup=card.reply_markup,
        )
    try:
        await reattach_jobs_keyboard(chat_id, send_message_fn=send_m)
    except Exception:
        pass
    return sent
