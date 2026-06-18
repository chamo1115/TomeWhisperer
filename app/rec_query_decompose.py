"""M1.6 P1.7d: structured recommend query → retrieve_query_blob."""

from __future__ import annotations

import os
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.book_match import parse_title_author, pick_best_match
from app.books_ol_enrichment import normalize_enrichment_fields
from app.catalog_enrichment import CANONICAL_TROPES, _filter_tropes
from app.store import Store

QuerySource = Literal[
    "anchor_catalog",
    "anchor_miss",
    "read_profile",
    "rules",
    "llm",
    "generic",
]

_CANONICAL_SET = {t.lower() for t in CANONICAL_TROPES}

# Map natural-language facets → canonical tropes (POC subset).
_FACET_PHRASES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("psychological depth", ("psychological-thriller", "literary-fiction", "morally-grey-protagonist")),
    ("psychological", ("psychological-thriller", "literary-fiction")),
    ("moral ambiguity", ("morally-grey-protagonist", "literary-fiction")),
    ("historically", ("historical-fiction",)),
    ("historical fiction", ("historical-fiction",)),
    ("historical", ("historical-fiction",)),
    ("suspenseful", ("psychological-thriller",)),
    ("suspense", ("psychological-thriller",)),
    ("survival", ("survival",)),
    ("sci-fi", ("hard-sci-fi", "soft-sci-fi", "space-opera")),
    ("science fiction", ("hard-sci-fi", "soft-sci-fi")),
    ("found family", ("found-family",)),
    ("slow burn", ("slow-burn-romance",)),
)

_ANCHOR_PATTERNS = (
    r"(?:as seen in|as in)\s+(.+?)(?:\s*[—–;]|\s+but\b|\s+set in\b|\.|,|$)",
    r"(?:like|similar to|more like|in the style of|in the vein of)\s+(.+?)(?:\s*[—–;]|\s+but\b|\s+set in\b|\.|,|$)",
)

# Lowercase tokens often appended from rec_want / facet text, not part of a title.
# Do not include "and", "the", etc. — compound titles need those words.
_TRAILING_ANCHOR_TOKENS: frozenset[str] = frozenset(
    {
        "something",
        "anything",
        "similarly",
        "grounded",
        "inclined",
        "suspenseful",
        "survival",
        "first",
        "contact",
        "hard",
        "soft",
        "sci",
        "fi",
        "sci-fi",
        "scifi",
        "space",
        "opera",
        "political",
        "intrigue",
        "historical",
        "thriller",
        "fiction",
        "depth",
        "psychological",
        "latin",
        "america",
        "africa",
        "asia",
        "europe",
        "recommend",
        "picks",
        "books",
        "read",
        "next",
    }
    | _CANONICAL_SET
)

_ANCHOR_TRAILING_CLAUSE_RE = re.compile(
    r"\s+(?:but|something|anything|similarly|with|set in|that|which|when|where)\b",
    re.IGNORECASE,
)


class RecQueryConstraints(BaseModel):
    pacing: str | None = None
    target_audience: str | None = None
    setting_regions: list[str] = Field(default_factory=list)


class DecomposedRecQuery(BaseModel):
    anchor_title: str | None = None
    anchor_author: str | None = None
    emphasize_tropes: list[str] = Field(default_factory=list)
    emphasize_themes: list[str] = Field(default_factory=list)
    constraints: RecQueryConstraints = Field(default_factory=RecQueryConstraints)
    avoid_tropes: list[str] = Field(default_factory=list)
    free_text: str = ""
    use_read_list_profile: bool = False

    @field_validator("emphasize_tropes", "avoid_tropes", mode="before")
    @classmethod
    def canonicalize_tropes(cls, v: Any) -> list[str]:
        if v is None:
            return []
        if isinstance(v, str):
            v = [t.strip() for t in re.split(r"[,;]", v) if t.strip()]
        return _filter_tropes(list(v))


@dataclass
class RetrieveQueryContext:
    blob: str
    decomposed: DecomposedRecQuery
    anchor_book: dict[str, Any] | None = None
    source: QuerySource = "generic"
    anchor_in_catalog: bool = False


def _dedupe_preserve(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        key = item.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def facets_from_text(text: str) -> list[str]:
    lower = text.lower()
    found: list[str] = []
    for phrase, tropes in _FACET_PHRASES:
        if phrase in lower:
            found.extend(tropes)
    return _dedupe_preserve(_filter_tropes(found))


def _strip_trailing_query_tokens(fragment: str) -> str:
    """Remove rec_want / facet spillover after the book title."""
    words = fragment.split()
    while words:
        raw = words[-1]
        token = raw.lower().strip(".,;:\"'()[]—–-")
        if not token:
            words.pop()
            continue
        if token in _TRAILING_ANCHOR_TOKENS:
            words.pop()
            continue
        if token == "fi" and len(words) >= 2 and words[-2].lower().rstrip("-") == "sci":
            words.pop()
            words.pop()
            continue
        if token == "contact" and len(words) >= 2 and words[-2].lower() == "first":
            words.pop()
            words.pop()
            continue
        break
    return " ".join(words).strip(" \"'.,;—–-")


def _trim_anchor_fragment(fragment: str) -> str:
    """Keep only the book title (and optional 'by Author') from a greedy regex capture."""
    frag = fragment.strip(" \"'.")
    if not frag:
        return ""

    if re.search(r"[—–]", frag):
        frag = re.split(r"\s*[—–]\s*", frag, maxsplit=1)[0].strip()

    # Clause after hyphen when clearly not part of title (e.g. "The Martian - something similar").
    m = re.match(
        r"^(.+?)\s+-\s+(?:something|anything|similarly|set in|with)\b",
        frag,
        re.IGNORECASE,
    )
    if m:
        frag = m.group(1).strip()

    m = _ANCHOR_TRAILING_CLAUSE_RE.search(frag)
    if m:
        frag = frag[: m.start()].strip()

    frag = _strip_trailing_query_tokens(frag)
    return frag.strip(" \"'.,;—–-")


def extract_anchor_from_message(user_msg: str) -> tuple[str | None, str | None]:
    for pat in _ANCHOR_PATTERNS:
        m = re.search(pat, user_msg, re.IGNORECASE)
        if not m:
            continue
        frag = _trim_anchor_fragment(m.group(1))
        if not frag or len(frag) < 2:
            continue
        title, author = parse_title_author(frag)
        return (title or frag).strip(" \"'"), author
    return None, None


def extract_setting_regions(user_msg: str) -> list[str]:
    regions: list[str] = []
    lower = user_msg.lower()
    for name in (
        "latin america",
        "south america",
        "central america",
        "africa",
        "asia",
        "europe",
        "middle east",
        "north america",
    ):
        if name in lower:
            regions.append(name.title() if name != "latin america" else "Latin America")
    m = re.search(r"\bset in\s+(.+?)(?:\.|$)", user_msg, re.IGNORECASE)
    if m:
        chunk = m.group(1)
        for part in re.split(r",|\bor\b|\band\b", chunk):
            bit = part.strip(" \"'.")
            if len(bit) >= 3:
                regions.append(bit)
    return _dedupe_preserve(regions)


def decompose_rec_query_rules(
    user_msg: str,
    entities: dict[str, Any] | None = None,
) -> DecomposedRecQuery:
    """Heuristic decompose without LLM (tests + fallback)."""
    entities = entities or {}
    want = str(entities.get("rec_want") or "").strip()
    avoid = str(entities.get("rec_avoid") or "").strip()
    combined = f"{user_msg} {want}".strip()

    anchor_title, anchor_author = extract_anchor_from_message(user_msg.strip())
    if not anchor_title:
        anchor_title, anchor_author = extract_anchor_from_message(combined)
    emphasize_tropes = facets_from_text(combined)
    emphasize_themes: list[str] = []

    if re.search(r"\bread history\b|\bfrom my reads\b|\bmy read list\b", combined, re.I):
        use_profile = True
    elif not anchor_title and not emphasize_tropes and want:
        use_profile = "read history" in want.lower() or "reading taste" in want.lower()
    else:
        use_profile = not anchor_title and not emphasize_tropes

    pacing = None
    for p in ("fast-paced", "slow-burn", "moderate"):
        if p.replace("-", " ") in combined.lower() or p in combined.lower():
            pacing = p
            break

    audience = None
    for label in ("Adult", "Young Adult", "Middle Grade"):
        if label.lower() in combined.lower():
            audience = label
            break

    free_text = want or user_msg.strip()
    if anchor_title and free_text.lower().count(anchor_title.lower()) == 1:
        free_text = re.sub(re.escape(anchor_title), "", free_text, flags=re.I).strip(" ,.")

    return DecomposedRecQuery(
        anchor_title=anchor_title,
        anchor_author=anchor_author,
        emphasize_tropes=emphasize_tropes,
        emphasize_themes=emphasize_themes,
        constraints=RecQueryConstraints(
            pacing=pacing,
            target_audience=audience,
            setting_regions=extract_setting_regions(combined),
        ),
        avoid_tropes=_filter_tropes(facets_from_text(avoid)) if avoid else [],
        free_text=free_text[:400],
        use_read_list_profile=use_profile,
    )


def merge_anchor_emphasis(
    anchor_book: dict[str, Any],
    emphasize_tropes: list[str],
    emphasize_themes: list[str],
) -> tuple[list[str], list[str], RecQueryConstraints]:
    """Intersect user facets with anchor enrichment; fall back to user or anchor tags."""
    book = normalize_enrichment_fields(anchor_book)
    anchor_tropes = list(book.get("tropes") or [])
    anchor_themes = list(book.get("themes") or [])

    if emphasize_tropes:
        inter = [t for t in emphasize_tropes if t in anchor_tropes]
        tropes = inter if inter else emphasize_tropes
    else:
        tropes = anchor_tropes[:6]

    if emphasize_themes:
        inter_t = [t for t in emphasize_themes if t in anchor_themes]
        themes = inter_t if inter_t else emphasize_themes
    else:
        themes = anchor_themes[:5]

    constraints = RecQueryConstraints(
        pacing=book.get("pacing"),
        target_audience=book.get("target_audience"),
        setting_regions=[],
    )
    return _dedupe_preserve(tropes), _dedupe_preserve(themes), constraints


def aggregate_read_list_profile(
    read_books: list[dict[str, Any]],
) -> tuple[list[str], list[str], RecQueryConstraints]:
    """Build trope/theme profile from enriched read-list catalog rows."""
    trope_counts: Counter[str] = Counter()
    theme_counts: Counter[str] = Counter()
    pacing_counts: Counter[str] = Counter()
    audience_counts: Counter[str] = Counter()

    for book in read_books:
        row = normalize_enrichment_fields(book)
        rating = book.get("rating")
        weight = 3 if rating == 5 else 2 if rating == 4 else 1
        for t in row.get("tropes") or []:
            trope_counts[t] += weight
        for t in row.get("themes") or []:
            theme_counts[t] += weight
        if row.get("pacing"):
            pacing_counts[str(row["pacing"])] += weight
        if row.get("target_audience"):
            audience_counts[str(row["target_audience"])] += weight

    tropes = [t for t, _ in trope_counts.most_common(6)]
    themes = [t for t, _ in theme_counts.most_common(5)]
    pacing = pacing_counts.most_common(1)[0][0] if pacing_counts else None
    audience = audience_counts.most_common(1)[0][0] if audience_counts else None
    return tropes, themes, RecQueryConstraints(pacing=pacing, target_audience=audience)


def format_retrieve_query_blob(
    *,
    emphasize_tropes: list[str],
    emphasize_themes: list[str],
    constraints: RecQueryConstraints,
    free_text: str = "",
    avoid_text: str = "",
    anchor_title: str | None = None,
    profile_label: str | None = None,
) -> str:
    parts: list[str] = []
    if profile_label:
        parts.append(f"Reader taste profile: {profile_label}")
    if anchor_title:
        parts.append(f"Anchor reference (do not recommend this title): {anchor_title}")
    if emphasize_tropes:
        parts.append("Emphasize tropes: " + ", ".join(emphasize_tropes))
    if emphasize_themes:
        parts.append("Emphasize themes: " + ", ".join(emphasize_themes))
    if constraints.pacing:
        parts.append(f"Pacing: {constraints.pacing}")
    if constraints.target_audience:
        parts.append(f"Audience: {constraints.target_audience}")
    if constraints.setting_regions:
        parts.append("Setting regions: " + ", ".join(constraints.setting_regions))
    if free_text and len(free_text) >= 12:
        parts.append(f"Request nuance: {free_text}")
    if avoid_text:
        parts.append(f"Must not match: {avoid_text}")
    if not parts:
        parts.append("Find unread books that fit the reader's request and taste")
    return ". ".join(parts)


async def resolve_anchor_book(
    store: Store,
    title: str,
    author: str | None,
) -> dict[str, Any] | None:
    matches = await store.search_books_by_title_author(title, author, limit=8)
    if not matches:
        return None
    book = pick_best_match(title, matches, author)
    if book is None:
        return None
    full = await store.get_book_by_id(int(book["id"]))
    return full or book


def _use_llm_decompose() -> bool:
    raw = os.getenv("REC_QUERY_DECOMPOSE_LLM", "1").strip().lower()
    return raw not in ("0", "false", "no", "rules")


async def decompose_rec_query_llm(
    user_msg: str,
    entities: dict[str, Any],
    *,
    taste_summary: str = "",
) -> DecomposedRecQuery | None:
    from app.llm import decompose_rec_query

    parsed = await decompose_rec_query(user_msg, entities, taste_summary=taste_summary)
    if parsed is None:
        return None
    return DecomposedRecQuery(
        anchor_title=parsed.anchor_title,
        anchor_author=parsed.anchor_author,
        emphasize_tropes=parsed.emphasize_tropes,
        emphasize_themes=parsed.emphasize_themes[:8],
        constraints=RecQueryConstraints(
            pacing=parsed.pacing,
            target_audience=parsed.target_audience,
            setting_regions=parsed.setting_regions[:6],
        ),
        avoid_tropes=parsed.avoid_tropes,
        free_text=(parsed.free_text or "").strip(),
        use_read_list_profile=parsed.use_read_list_profile,
    )


async def build_retrieve_query_context(
    store: Store,
    user_msg: str,
    entities: dict[str, Any],
    read_list: list[dict[str, Any]],
    *,
    taste_summary: str = "",
    catalog_read_books: list[dict[str, Any]] | None = None,
) -> RetrieveQueryContext:
    """
    Build retrieve_query_blob for hybrid search (M1.6).
    Anchor in catalog → facet intersection; anchor miss → LLM/rules DNA;
    else → read-list trope profile.
    """
    entities = entities or {}
    avoid_text = " ".join(
        filter(None, [str(entities.get("rec_avoid") or "").strip()])
    ).strip()

    decomposed: DecomposedRecQuery | None = None
    source: QuerySource = "generic"

    if _use_llm_decompose():
        decomposed = await decompose_rec_query_llm(
            user_msg, entities, taste_summary=taste_summary
        )
        if decomposed:
            source = "llm"

    if decomposed is None:
        decomposed = decompose_rec_query_rules(user_msg, entities)
        source = "rules"

    anchor_book: dict[str, Any] | None = None
    emphasize_tropes = list(decomposed.emphasize_tropes)
    emphasize_themes = list(decomposed.emphasize_themes)
    constraints = decomposed.constraints.model_copy()
    profile_label: str | None = None

    if decomposed.anchor_title:
        anchor_book = await resolve_anchor_book(
            store, decomposed.anchor_title, decomposed.anchor_author
        )
        if anchor_book:
            source = "anchor_catalog"
            emphasize_tropes, emphasize_themes, anchor_constraints = merge_anchor_emphasis(
                anchor_book, emphasize_tropes, emphasize_themes
            )
            if not constraints.pacing and anchor_constraints.pacing:
                constraints.pacing = anchor_constraints.pacing
            if not constraints.target_audience and anchor_constraints.target_audience:
                constraints.target_audience = anchor_constraints.target_audience
        else:
            source = "anchor_miss"
            if not emphasize_tropes:
                emphasize_tropes = facets_from_text(decomposed.free_text or user_msg)

    if (
        decomposed.use_read_list_profile
        or (not decomposed.anchor_title and not emphasize_tropes and not emphasize_themes)
    ):
        books = catalog_read_books or []
        if not books:
            ids = [int(b["id"]) for b in read_list if b.get("id")]
            books = await store.get_books_by_ids(ids) if ids else []
        if books:
            rt, rh, rc = aggregate_read_list_profile(books)
            if not emphasize_tropes:
                emphasize_tropes = rt
            if not emphasize_themes:
                emphasize_themes = rh
            if not constraints.pacing:
                constraints.pacing = rc.pacing
            if not constraints.target_audience:
                constraints.target_audience = rc.target_audience
            if source in ("rules", "llm", "generic"):
                source = "read_profile"
            profile_label = taste_summary or "aggregated from read list"

    blob = format_retrieve_query_blob(
        emphasize_tropes=emphasize_tropes,
        emphasize_themes=emphasize_themes,
        constraints=constraints,
        free_text=decomposed.free_text,
        avoid_text=avoid_text,
        anchor_title=decomposed.anchor_title,
        profile_label=profile_label,
    )

    return RetrieveQueryContext(
        blob=blob,
        decomposed=decomposed,
        anchor_book=anchor_book,
        source=source,
        anchor_in_catalog=anchor_book is not None,
    )
