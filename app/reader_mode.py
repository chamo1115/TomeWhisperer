"""M1.6f: reader mode inference and retrieve affinity (D19)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal

from app.audience_filter import (
    AUDIENCE_RANK,
    _ADULT_READ_TITLE_SIGNALS,
    filter_by_reader_audience,
    is_juvenile_catalog_row,
)
from app.books_ol_enrichment import parse_json_list_field
from app.catalog_ip_tags import infer_franchise_key
from app.catalog_text_hygiene import (
    is_airport_thriller_row,
    is_anthology_row,
    is_mass_market_romance_row,
    is_xianxia_web_novel_row,
)

ReaderMode = Literal[
    "adult_literary",
    "adult_genre",
    "franchise_entry",
    "mg_reader",
    "parent_shopping",
    "neutral",
]

_COMPLEXITY_RANK = {"Light": 0, "Moderate": 1, "Dense": 2}
_INTENSITY_RANK = {"Clean": 0, "Moderate": 1, "Gritty": 2}

_LITERARY_TROPES = frozenset(
    {
        "literary-fiction",
        "dystopian",
        "political-intrigue",
        "morally-grey-protagonist",
        "unreliable-narrator",
        "multiple-pov",
        "war-story",
        "family-saga",
    }
)
_GENRE_CLUSTER_TROPES = frozenset(
    {
        "hard-sci-fi",
        "soft-sci-fi",
        "space-opera",
        "high-fantasy",
        "urban-fantasy",
        "murder-mystery",
        "psychological-thriller",
    }
)
_COZY_OR_FORMULA_TROPES = frozenset(
    {
        "cozy-mystery",
        "slow-burn-romance",
        "friends-to-lovers",
        "enemies-to-lovers",
    }
)

_PARENT_SHOPPING_RE = re.compile(
    r"\b("
    r"for my (?:kid|child|son|daughter|children)|"
    r"books? for (?:a |my )?(?:kid|child|children)|"
    r"my (?:kid|child|son|daughter) (?:would|might|will)|"
    r"parent|bedtime story"
    r")\b",
    re.I,
)
_MG_READER_RE = re.compile(
    r"\b("
    r"middle\s+grade|middle-grade|\bmg\b|"
    r"young\s+reader|chapter\s+book|ages?\s+[89]|ages?\s+1[01]"
    r")\b",
    re.I,
)
_FRANCHISE_ENTRY_RE = re.compile(
    r"\b("
    r"where (?:do i |should i )?start|"
    r"how (?:do i |should i )?start|"
    r"begin with|beginning with|"
    r"first book in|reading order|"
    r"entry point|start (?:the |this )?series|"
    r"start with|intro to|introduction to"
    r")\b",
    re.I,
)
_SERIES_ENTRY_TITLE_RE = re.compile(
    r"\b("
    r"book\s+1|#\s*1\b|volume\s+1|vol\.\s*1|"
    r"fellowship of the ring|sorcerer'?s stone|"
    r"philosopher'?s stone|lightning thief|"
    r"first novel|#1\b"
    r")\b",
    re.I,
)
_INSPIRATIONAL_RE = re.compile(
    r"\b(christian fiction|inspirational|wholesome|faith[- ]based|pioneer)\b",
    re.I,
)
_GOTHIC_VAMPIRE_RE = re.compile(
    r"\b(vampire|vampires|vampiric|gothic horror|undead|dracula|nosferatu)\b",
    re.I,
)
_WOMENS_COMMERCIAL_RE = re.compile(
    r"\b(women'?s fiction|chick lit|beach read|seaside|single mother|resort town)\b",
    re.I,
)
_ALLEGORICAL_READ_TITLES = (
    "animal farm",
    "fahrenheit",
    "1984",
    "ishmael",
    "inferno",
    "brave new world",
    "handmaid",
    "catch-22",
    "crime and punishment",
    "demon copperhead",
)


@dataclass(frozen=True)
class ReaderModeContext:
    mode: ReaderMode
    franchise_key: str | None = None
    complexity_floor: str | None = None
    intensity_floor: str | None = None
    allegorical_profile: bool = False


def _book_tropes(book: dict[str, Any]) -> list[str]:
    return parse_json_list_field(book.get("tropes"))


def _titles_blob(books: list[dict[str, Any]]) -> str:
    return " ".join((b.get("title") or "").lower() for b in books)


def infer_enrichment_floors(books: list[dict[str, Any]]) -> tuple[str | None, str | None]:
    """Complexity/intensity floor from read-list enrichment."""
    comp_rank = -1
    int_rank = -1
    comp_floor: str | None = None
    int_floor: str | None = None
    for book in books:
        c = book.get("structural_complexity")
        if c in _COMPLEXITY_RANK and _COMPLEXITY_RANK[c] > comp_rank:
            comp_rank = _COMPLEXITY_RANK[c]
            comp_floor = c
        i = book.get("content_intensity")
        if i in _INTENSITY_RANK and _INTENSITY_RANK[i] > int_rank:
            int_rank = _INTENSITY_RANK[i]
            int_floor = i
    return comp_floor, int_floor


def _allegorical_read_signals(books: list[dict[str, Any]]) -> bool:
    titles = _titles_blob(books)
    return any(sig in titles for sig in _ALLEGORICAL_READ_TITLES)


def _literary_read_signals(books: list[dict[str, Any]]) -> bool:
    if not books:
        return False
    if _allegorical_read_signals(books):
        return True
    titles = _titles_blob(books)
    if any(sig in titles for sig in _ADULT_READ_TITLE_SIGNALS):
        return True
    tropes: list[str] = []
    for book in books:
        tropes.extend(_book_tropes(book))
    literary_hits = sum(1 for t in tropes if t in _LITERARY_TROPES)
    if literary_hits >= 2:
        return True
    comp_floor, int_floor = infer_enrichment_floors(books)
    if comp_floor == "Dense" or int_floor == "Gritty":
        return True
    dense_count = sum(1 for b in books if b.get("structural_complexity") == "Dense")
    gritty_count = sum(1 for b in books if b.get("content_intensity") == "Gritty")
    return dense_count + gritty_count >= 2


def _genre_cluster_signals(books: list[dict[str, Any]]) -> bool:
    tropes: list[str] = []
    for book in books:
        tropes.extend(_book_tropes(book))
    return sum(1 for t in tropes if t in _GENRE_CLUSTER_TROPES) >= 2


def infer_franchise_target(
    user_msg: str,
    read_list: list[dict[str, Any]],
    *,
    catalog_read_books: list[dict[str, Any]] | None = None,
) -> str | None:
    blob = user_msg
    for book in catalog_read_books or read_list:
        blob += f" {book.get('title') or ''} {book.get('franchise_key') or ''}"
    return infer_franchise_key(blob, "")


def infer_reader_mode(
    read_list: list[dict[str, Any]],
    user_msg: str,
    *,
    entities: dict[str, Any] | None = None,
    catalog_read_books: list[dict[str, Any]] | None = None,
) -> ReaderModeContext:
    """Infer reader mode and enrichment floors for retrieve affinity."""
    entities = entities or {}
    msg = user_msg.strip()
    books = catalog_read_books or read_list
    franchise_key = infer_franchise_target(msg, read_list, catalog_read_books=catalog_read_books)
    if entities.get("franchise_key"):
        franchise_key = str(entities["franchise_key"])
    comp_floor, int_floor = infer_enrichment_floors(books)
    allegorical = _allegorical_read_signals(books)

    def _ctx(mode: ReaderMode) -> ReaderModeContext:
        return ReaderModeContext(
            mode,
            franchise_key=franchise_key,
            complexity_floor=comp_floor,
            intensity_floor=int_floor,
            allegorical_profile=allegorical,
        )

    if _PARENT_SHOPPING_RE.search(msg):
        return _ctx("parent_shopping")
    if _MG_READER_RE.search(msg) or entities.get("target_audience") == "Middle Grade":
        return _ctx("mg_reader")

    if _FRANCHISE_ENTRY_RE.search(msg) or (franchise_key and _franchise_named_in_message(msg, franchise_key)):
        return _ctx("franchise_entry")

    explicit = entities.get("reader_mode")
    if explicit in (
        "adult_literary",
        "adult_genre",
        "franchise_entry",
        "mg_reader",
        "parent_shopping",
        "neutral",
    ):
        return _ctx(explicit)

    if _literary_read_signals(books):
        return _ctx("adult_literary")
    if _genre_cluster_signals(books):
        return _ctx("adult_genre")
    if len(read_list) >= 2:
        return _ctx("adult_literary")
    return _ctx("neutral")


def _franchise_named_in_message(msg: str, franchise_key: str) -> bool:
    slug = franchise_key.replace("_", " ")
    return slug in msg.lower() or franchise_key.replace("_", "") in msg.lower().replace(" ", "")


def _inferno_on_read_list(read_list: list[dict[str, Any]]) -> bool:
    return any("inferno" in (b.get("title") or "").lower() for b in read_list)


def filter_by_reader_mode(
    candidates: list[dict[str, Any]],
    ctx: ReaderModeContext,
    read_list: list[dict[str, Any]],
    *,
    explicit_audience: str | None = None,
) -> list[dict[str, Any]]:
    """Mode-aware hard filters before ranking."""
    if ctx.mode in ("parent_shopping", "mg_reader"):
        kept = [
            b
            for b in candidates
            if is_juvenile_catalog_row(b)
            or str(b.get("target_audience") or "") in ("Middle Grade", "Young Adult")
        ]
        return kept if kept else candidates

    if ctx.mode == "franchise_entry" and ctx.franchise_key:
        matched = [b for b in candidates if b.get("franchise_key") == ctx.franchise_key]
        if matched:
            return matched

    if ctx.mode == "adult_literary":
        inferno_list = _inferno_on_read_list(read_list)
        kept: list[dict[str, Any]] = []
        for book in candidates:
            if is_mass_market_romance_row(book):
                continue
            if is_xianxia_web_novel_row(book):
                continue
            if ctx.allegorical_profile and inferno_list and is_airport_thriller_row(book):
                continue
            kept.append(book)
        candidates = kept

    return filter_by_reader_audience(
        candidates,
        read_list,
        explicit_audience=explicit_audience,
    )


def mmr_lambda_for_mode(ctx: ReaderModeContext, *, exclude_prior: bool = False) -> float:
    """
    Relevance vs diversity tradeoff for recall MMR.
    Literary profiles prefer relevance; 'more options' still shouldn't go commercial.
    """
    if ctx.mode == "adult_literary":
        return 0.88 if exclude_prior else 0.82
    if ctx.mode == "adult_genre":
        return 0.75 if exclude_prior else 0.70
    return 0.65


def _complexity_bonus(book: dict[str, Any], floor: str | None) -> float:
    if not floor:
        return 0.0
    val = book.get("structural_complexity")
    if val == floor:
        return 0.07
    book_rank = _COMPLEXITY_RANK.get(str(val), 1)
    floor_rank = _COMPLEXITY_RANK.get(floor, 1)
    if book_rank >= floor_rank:
        return 0.03
    if book_rank < floor_rank - 1:
        return -0.06
    return 0.0


def _intensity_bonus(book: dict[str, Any], floor: str | None) -> float:
    if not floor:
        return 0.0
    val = book.get("content_intensity")
    if val == floor:
        return 0.06
    book_rank = _INTENSITY_RANK.get(str(val), 1)
    floor_rank = _INTENSITY_RANK.get(floor, 1)
    if book_rank >= floor_rank:
        return 0.03
    if book_rank < floor_rank - 1:
        return -0.05
    return 0.0


def mode_affinity_bonus(book: dict[str, Any], ctx: ReaderModeContext) -> float:
    """Soft score adjustment after dense/BM25 fusion."""
    tropes = _book_tropes(book)
    trope_set = set(tropes)
    bonus = 0.0
    text = " ".join(
        filter(
            None,
            [book.get("title"), book.get("subjects"), book.get("genres"), book.get("description")],
        )
    )

    if ctx.mode == "adult_literary":
        if book.get("work_origin") == "licensed_ip":
            bonus -= 0.14
        if "literary-fiction" in trope_set:
            bonus += 0.10
        if trope_set & _LITERARY_TROPES:
            bonus += 0.05
        if trope_set & _COZY_OR_FORMULA_TROPES:
            bonus -= 0.12
        if _INSPIRATIONAL_RE.search(text):
            bonus -= 0.10
        if _GOTHIC_VAMPIRE_RE.search(text):
            bonus -= 0.18 if ctx.allegorical_profile else 0.12
        if "ghost-story" in trope_set and "literary-fiction" not in trope_set:
            bonus -= 0.08
        if _WOMENS_COMMERCIAL_RE.search(text):
            bonus -= 0.12
        if ctx.allegorical_profile:
            if ("urban-fantasy" in trope_set or "high-fantasy" in trope_set) and "literary-fiction" not in trope_set:
                bonus -= 0.10
            if "dystopian" in trope_set:
                bonus += 0.06
            if is_mass_market_romance_row(book):
                bonus -= 0.25
            if is_airport_thriller_row(book):
                bonus -= 0.15
            if is_xianxia_web_novel_row(book):
                bonus -= 0.20
            if is_anthology_row(book):
                bonus -= 0.06
        if book.get("structural_complexity") == "Light" and ctx.complexity_floor == "Dense":
            bonus -= 0.06
        if book.get("content_intensity") == "Clean" and ctx.intensity_floor == "Gritty":
            bonus -= 0.05
        bonus += _complexity_bonus(book, ctx.complexity_floor)
        bonus += _intensity_bonus(book, ctx.intensity_floor)

    elif ctx.mode == "adult_genre":
        if trope_set & _GENRE_CLUSTER_TROPES:
            bonus += 0.06
        bonus += _complexity_bonus(book, ctx.complexity_floor)

    elif ctx.mode == "franchise_entry":
        if ctx.franchise_key and book.get("franchise_key") == ctx.franchise_key:
            bonus += 0.22
        if book.get("work_origin") == "series":
            bonus += 0.04
        title = (book.get("title") or "").lower()
        if _SERIES_ENTRY_TITLE_RE.search(title):
            bonus += 0.10

    elif ctx.mode in ("mg_reader", "parent_shopping"):
        if is_juvenile_catalog_row(book):
            bonus += 0.15
        aud = str(book.get("target_audience") or "")
        if aud == "Middle Grade":
            bonus += 0.10
        elif aud == "Young Adult":
            bonus += 0.05
        if book.get("content_intensity") == "Gritty":
            bonus -= 0.12

    return bonus


def apply_mode_affinity(
    scored: list[dict[str, Any]],
    ctx: ReaderModeContext,
) -> list[dict[str, Any]]:
    """Apply soft bonuses and re-sort."""
    if ctx.mode == "neutral":
        return scored
    out: list[dict[str, Any]] = []
    for row in scored:
        updated = dict(row)
        delta = mode_affinity_bonus(updated, ctx)
        updated["score"] = float(updated.get("score", 0.0)) + delta
        updated["mode_affinity"] = delta
        out.append(updated)
    out.sort(key=lambda b: (-float(b.get("score", 0.0)), -float(b.get("rerank_score", 0.0))))
    return out
