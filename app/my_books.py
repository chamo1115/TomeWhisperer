"""M1.74 Phase 4 — My books chooser → chips + compact title list → open card."""

from __future__ import annotations

from typing import Any, Literal

from app.book_card import book_card_callback_data, ref_from_row
from app.store import Store
from app.telegram_keyboards import inline_button, inline_keyboard

MY_BOOKS_CALLBACK_PREFIX = "mb:"
Section = Literal["want", "read"]
SortMode = Literal["newest", "rec", "search"]

PAGE_SIZE = 12
PENDING_SEARCH_KEY = "pending_my_books_search"
_BUTTON_LABEL_MAX = 56

# --- Tweak chrome vs book-row look here (My books list) -------------------
# Color: "primary" | "success" | "danger" | None
# Many phone Telegram builds still ignore `style` (needs Bot API 9.4 client).
# There is no older Bot API color API — only text/emoji markers work everywhere.
# Chips use ▾ ; Prev/More use « » so chrome roles stay distinct from book titles.
_STYLE_CHROME: str | None = "success"
_CHROME_CHIP_MARKER = "▾ "
_CHROME_NAV_MARKER = "« "
# -------------------------------------------------------------------------

_SECTION_CODE = {"want": "w", "read": "r"}
_SECTION_FROM_CODE = {"w": "want", "r": "read"}
_SORT_CODE = {"newest": "n", "rec": "r", "search": "q"}
_SORT_FROM_CODE = {"n": "newest", "r": "rec", "q": "search"}

_CHOOSER_TEXT = (
    "**My books** — which list?\n\n"
    "Pick **Want (TBR)** or **Already Read**."
)

_SEARCH_PROMPT = (
    "Type a **title** (author optional) to find in this list.\n"
    "Or tap **My books** to start over."
)


def my_books_chooser_message() -> str:
    return _CHOOSER_TEXT


def _chip_label(text: str) -> str:
    return f"{_CHROME_CHIP_MARKER}{text}" if _CHROME_CHIP_MARKER else text


def _nav_prev_label() -> str:
    return "« Prev" if _CHROME_NAV_MARKER else "← Prev"


def _nav_more_label() -> str:
    return "More »" if _CHROME_NAV_MARKER else "More →"


def my_books_chooser_keyboard() -> dict[str, Any]:
    return inline_keyboard(
        [
            [
                inline_button(
                    _chip_label("Want (TBR)"),
                    callback_data=f"{MY_BOOKS_CALLBACK_PREFIX}dest:want",
                    style=_STYLE_CHROME,  # type: ignore[arg-type]
                ),
                inline_button(
                    _chip_label("Already Read"),
                    callback_data=f"{MY_BOOKS_CALLBACK_PREFIX}dest:read",
                    style=_STYLE_CHROME,  # type: ignore[arg-type]
                ),
            ]
        ]
    )


def my_books_search_prompt() -> str:
    return _SEARCH_PROMPT


def parse_my_books_dest_callback(data: str) -> Section | None:
    raw = (data or "").strip()
    prefix = f"{MY_BOOKS_CALLBACK_PREFIX}dest:"
    if not raw.startswith(prefix):
        return None
    section = raw[len(prefix) :]
    if section in {"want", "read"}:
        return section  # type: ignore[return-value]
    return None


def parse_my_books_sort_callback(data: str) -> tuple[Section, SortMode] | None:
    """Parse ``mb:s:w:n`` (section + sort)."""
    raw = (data or "").strip()
    prefix = f"{MY_BOOKS_CALLBACK_PREFIX}s:"
    if not raw.startswith(prefix):
        return None
    parts = raw[len(prefix) :].split(":")
    if len(parts) != 2:
        return None
    sec = _SECTION_FROM_CODE.get(parts[0])
    sort = _SORT_FROM_CODE.get(parts[1])
    if not sec or not sort:
        return None
    return sec, sort  # type: ignore[return-value]


def parse_my_books_page_callback(data: str) -> tuple[Section, SortMode, int] | None:
    """Parse ``mb:p:w:n:1`` (section + sort + page)."""
    raw = (data or "").strip()
    prefix = f"{MY_BOOKS_CALLBACK_PREFIX}p:"
    if not raw.startswith(prefix):
        return None
    parts = raw[len(prefix) :].split(":")
    if len(parts) != 3 or not parts[2].isdigit():
        return None
    sec = _SECTION_FROM_CODE.get(parts[0])
    sort = _SORT_FROM_CODE.get(parts[1])
    if not sec or not sort or sort == "search":
        return None
    return sec, sort, int(parts[2])  # type: ignore[return-value]


def parse_my_books_callback(data: str) -> tuple[Section, int] | None:
    return None


def _section_label(section: Section) -> str:
    return "Want (TBR)" if section == "want" else "Already Read"


def _list_banner_title(section: Section) -> str:
    """Centered banner title for the list message."""
    return "Want (TBR) List" if section == "want" else "Read List"


def _sort_label(sort: SortMode) -> str:
    if sort == "rec":
        return "Most Recs"
    if sort == "search":
        return "Search"
    return "Newest"


def active_sort_from_list_message_text(text: str) -> SortMode | None:
    """Infer the active sort from a My books list header (HTML or plain)."""
    if not text:
        return None
    for line in str(text).splitlines():
        if "Sorted:" not in line:
            continue
        low = line.casefold()
        if "most rec" in low:
            return "rec"
        if "newest" in low:
            return "newest"
        if "search" in low:
            return "search"
    return None


def _button_label(title: str, author: str | None = None) -> str:
    t = (title or "Untitled").strip() or "Untitled"
    a = (author or "").strip()
    if a and a.lower() != "unknown":
        label = f"{t} — {a}"
    else:
        label = t
    if len(label) <= _BUTTON_LABEL_MAX:
        return label
    return label[: _BUTTON_LABEL_MAX - 1].rstrip() + "…"


def _clamp_page(page: int, total: int) -> int:
    if total <= 0:
        return 0
    max_page = max(0, (total - 1) // PAGE_SIZE)
    return max(0, min(page, max_page))


def page_slice(rows: list[dict[str, Any]], page: int) -> list[dict[str, Any]]:
    page = _clamp_page(page, len(rows))
    start = page * PAGE_SIZE
    return rows[start : start + PAGE_SIZE]


def build_list_message(
    section: Section,
    *,
    total: int,
    page: int,
    sort: SortMode,
) -> str:
    """Normal Telegram HTML header (not a <pre> code box)."""
    return build_list_message_html(section, total=total, page=page, sort=sort)


def build_list_message_html(
    section: Section,
    *,
    total: int,
    page: int,
    sort: SortMode,
) -> str:
    """Compact list header — short lines only (no pad/rule width hacks).

    Telegram sizes the text bubble independently of the inline keyboard and
    wraps long padded rows into garbage on mobile. Keep this scannable and
    short; true full-width L/R layout needs the Mini App.
    """
    from app.telegram_format import escape_html

    title = escape_html(_list_banner_title(section))
    if total == 0:
        empty = (
            "Empty — tap <b>Add books</b> to grow your TBR."
            if section == "want"
            else "Empty — log finishes via <b>Add books</b> → Already Read."
        )
        return (
            f"<b>{title}</b>\n"
            f"Total: <b>0</b>\n\n"
            f"{empty}"
        )

    page = _clamp_page(page, total)
    start = page * PAGE_SIZE + 1
    end = min(total, (page + 1) * PAGE_SIZE)
    sort_name = escape_html(_sort_label(sort))
    return (
        f"<b>{title}</b>\n"
        f"Total: <b>{total}</b> · Tap a title to open\n"
        f"Showing <b>{start}–{end}</b> · Sorted: <b>{sort_name}</b>"
    )


def build_my_books_list_keyboard(
    section: Section,
    rows: list[dict[str, Any]],
    *,
    sort: SortMode,
    page: int = 0,
) -> dict[str, Any]:
    """One keyboard: chips (1 row) → titles → Prev/More."""
    sc = _SECTION_CODE[section]
    total = len(rows)
    page = _clamp_page(page, total)
    keyboard_rows: list[list[dict[str, Any]]] = [
        [
            inline_button(
                _chip_label("Newest"),
                callback_data=f"{MY_BOOKS_CALLBACK_PREFIX}s:{sc}:n",
                style=_STYLE_CHROME,  # type: ignore[arg-type]
            ),
            inline_button(
                _chip_label("Most Recs"),
                callback_data=f"{MY_BOOKS_CALLBACK_PREFIX}s:{sc}:r",
                style=_STYLE_CHROME,  # type: ignore[arg-type]
            ),
            inline_button(
                _chip_label("Search"),
                callback_data=f"{MY_BOOKS_CALLBACK_PREFIX}s:{sc}:q",
                style=_STYLE_CHROME,  # type: ignore[arg-type]
            ),
        ]
    ]
    for row in page_slice(rows, page):
        ref = ref_from_row(row)
        keyboard_rows.append(
            [
                inline_button(
                    _button_label(str(row.get("title") or ""), row.get("author")),
                    callback_data=book_card_callback_data("open", ref),
                    # no style → default/neutral book rows
                )
            ]
        )
    if total > PAGE_SIZE and sort != "search":
        max_page = max(0, (total - 1) // PAGE_SIZE)
        zc = _SORT_CODE[sort]
        nav: list[dict[str, Any]] = []
        if page > 0:
            nav.append(
                inline_button(
                    _nav_prev_label(),
                    callback_data=f"{MY_BOOKS_CALLBACK_PREFIX}p:{sc}:{zc}:{page - 1}",
                    style=_STYLE_CHROME,  # type: ignore[arg-type]
                )
            )
        if page < max_page:
            nav.append(
                inline_button(
                    _nav_more_label(),
                    callback_data=f"{MY_BOOKS_CALLBACK_PREFIX}p:{sc}:{zc}:{page + 1}",
                    style=_STYLE_CHROME,  # type: ignore[arg-type]
                )
            )
        if nav:
            keyboard_rows.append(nav)
    return inline_keyboard(keyboard_rows)


# Compat aliases used by older tests / call sites
def build_chips_keyboard(section: Section, active: SortMode) -> dict[str, Any]:
    return build_my_books_list_keyboard(section, [], sort=active, page=0)


def build_pager_header(
    section: Section,
    *,
    total: int,
    page: int,
    sort: SortMode,
) -> str:
    return build_list_message(section, total=total, page=page, sort=sort)


def build_pager_nav_keyboard(
    section: Section,
    sort: SortMode,
    *,
    page: int,
    total: int,
) -> dict[str, Any] | None:
    if total <= PAGE_SIZE or sort == "search":
        return None
    fake_rows = [{"id": i, "title": f"t{i}", "author": "A"} for i in range(total)]
    kb = build_my_books_list_keyboard(section, fake_rows, sort=sort, page=page)
    # Last row is nav when present
    last = kb["inline_keyboard"][-1] if kb["inline_keyboard"] else []
    if last and any(
        (b.get("callback_data") or "").startswith(f"{MY_BOOKS_CALLBACK_PREFIX}p:")
        for b in last
    ):
        return inline_keyboard([last])
    return None


def _row_rec_key(row: dict[str, Any]) -> tuple[str, Any]:
    book_id = row.get("id")
    if book_id is not None:
        return ("id", int(book_id))
    return ("t", (row.get("title") or "").strip().casefold())


async def _friend_rec_counts(store: Store, phone: str) -> dict[tuple[str, Any], int]:
    recs = await store.list_friend_recommendations(phone, limit=500)
    counts: dict[tuple[str, Any], int] = {}
    for rec in recs:
        book_id = rec.get("book_id")
        if book_id is not None:
            key: tuple[str, Any] = ("id", int(book_id))
        else:
            title = (rec.get("custom_title") or rec.get("title") or "").strip()
            if not title:
                continue
            key = ("t", title.casefold())
        counts[key] = counts.get(key, 0) + 1
    return counts


def _date_key(row: dict[str, Any], section: Section) -> str:
    if section == "read":
        return str(row.get("finished_at") or "")
    return str(row.get("added_at") or "")


async def load_sorted_rows(
    store: Store,
    phone: str,
    section: Section,
    sort: SortMode,
) -> list[dict[str, Any]]:
    rows = (
        await store.get_want_list(phone)
        if section == "want"
        else await store.get_read_list(phone)
    )
    if sort == "rec":
        counts = await _friend_rec_counts(store, phone)
        rows = sorted(
            rows,
            key=lambda r: (
                counts.get(_row_rec_key(r), 0),
                _date_key(r, section),
            ),
            reverse=True,
        )
    else:
        rows = sorted(rows, key=lambda r: _date_key(r, section), reverse=True)
    return rows


def filter_rows_by_query(rows: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
    from app.list_match_utils import normalize_title_key, title_matches_query

    q = (query or "").strip()
    if not q:
        return []
    q_key = normalize_title_key(q)
    out: list[dict[str, Any]] = []
    for row in rows:
        title = str(row.get("title") or "")
        author = str(row.get("author") or "")
        t_key = normalize_title_key(title)
        if (
            title_matches_query(q, title)
            or (q_key and q_key in t_key)
            or (author and q.casefold() in author.casefold())
        ):
            out.append(row)
    return out


async def set_pending_my_books_search(
    store: Store, phone: str, section: Section
) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    profile[PENDING_SEARCH_KEY] = {"section": section}
    await store.update_profile(phone, profile)


async def get_pending_my_books_search(
    store: Store, phone: str
) -> Section | None:
    user = await store.get_or_create_user(phone)
    raw = (user.get("profile_json") or {}).get(PENDING_SEARCH_KEY)
    if not isinstance(raw, dict):
        return None
    section = raw.get("section")
    if section in {"want", "read"}:
        return section  # type: ignore[return-value]
    return None


async def clear_pending_my_books_search(store: Store, phone: str) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    if PENDING_SEARCH_KEY not in profile:
        return
    profile.pop(PENDING_SEARCH_KEY, None)
    await store.update_profile(phone, profile)


async def load_my_books_list_view(
    store: Store,
    phone: str,
    section: Section,
    *,
    sort: SortMode = "newest",
    page: int = 0,
    rows: list[dict[str, Any]] | None = None,
) -> tuple[str, dict[str, Any]]:
    from app.shelf_display import enrich_shelf_row_authors_for_page

    if rows is None:
        rows = await load_sorted_rows(store, phone, section, sort)
    rows = await enrich_shelf_row_authors_for_page(
        store,
        phone,
        rows,
        section=section,
        page=page,
        page_size=PAGE_SIZE,
    )
    text = build_list_message_html(
        section, total=len(rows), page=page, sort=sort
    )
    kb = build_my_books_list_keyboard(section, rows, sort=sort, page=page)
    return text, kb
