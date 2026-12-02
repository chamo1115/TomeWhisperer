"""M1.9 Slice B — photo OCR candidates → catalog match preview (no DB write).

Pipeline legos (swap independently):
  Lego 1: OCR + rule cleanup          → app.photo_ocr.ocr_image
  Lego 2: optional candidate cleaner  → CandidateCleaner (IdentityCleaner = no-op)
  Lego 3: catalog match + confidence  → build_photo_import_preview
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Protocol

from pydantic import BaseModel, Field

from app.book_match import MIN_CONFIDENT_MATCH_SCORE, pick_exact_title_match, score_title_match
from app.paste_import import MAX_IMPORT_TITLES
from app.photo_ocr import (
    OcrResult,
    OcrTitleCandidate,
    load_gold_list,
    normalize_title_key,
    titles_fuzzy_match,
    _looks_like_all_caps_name,
    _looks_like_author_token,
    _looks_like_book_title,
    _looks_like_detailed_author,
    _looks_like_person_name,
    _looks_like_strong_title,
)
from app.photo_screenshot import strip_marketing_subtitle
from app.shelf_ingest import (
    ShelfEntry,
    expand_glued_ocr_candidates,
    resolve_import_catalog_match,
    search_title_author_for_entry,
)


@dataclass
class PhotoImportPreviewRow:
    """One preview row for photo import (confirm UI later)."""

    ocr_title: str
    ocr_author: str | None
    ocr_confidence: float
    match_tier: str  # high | low | custom
    needs_review: bool
    catalog_book_id: int | None = None
    catalog_title: str | None = None
    catalog_author: str | None = None
    match_score: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PhotoImportPreviewRow:
        return cls(
            ocr_title=str(data.get("ocr_title") or ""),
            ocr_author=(str(data["ocr_author"]) if data.get("ocr_author") else None),
            ocr_confidence=float(data.get("ocr_confidence") or 0.0),
            match_tier=str(data.get("match_tier") or "custom"),
            needs_review=bool(data.get("needs_review")),
            catalog_book_id=(
                int(data["catalog_book_id"])
                if data.get("catalog_book_id") is not None
                else None
            ),
            catalog_title=(
                str(data["catalog_title"]) if data.get("catalog_title") else None
            ),
            catalog_author=(
                str(data["catalog_author"]) if data.get("catalog_author") else None
            ),
            match_score=(
                float(data["match_score"]) if data.get("match_score") is not None else None
            ),
        )


@dataclass
class PhotoImportPreview:
    image_path: str
    rows: list[PhotoImportPreviewRow] = field(default_factory=list)
    cleaner_name: str = "identity"
    truncated: bool = False
    elapsed_ms: float = 0.0
    error: str | None = None
    # M1.91 — "none" for shelf/cover; amazon/tiktok/… when UI chrome detected.
    screenshot_kind: str = "none"

    def to_dict(self) -> dict[str, Any]:
        return {
            "image_path": self.image_path,
            "cleaner_name": self.cleaner_name,
            "truncated": self.truncated,
            "elapsed_ms": self.elapsed_ms,
            "error": self.error,
            "screenshot_kind": self.screenshot_kind,
            "rows": [r.to_dict() for r in self.rows],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PhotoImportPreview:
        rows_raw = data.get("rows") or []
        rows = [
            PhotoImportPreviewRow.from_dict(r)
            for r in rows_raw
            if isinstance(r, dict)
        ]
        return cls(
            image_path=str(data.get("image_path") or ""),
            rows=rows,
            cleaner_name=str(data.get("cleaner_name") or "identity"),
            truncated=bool(data.get("truncated")),
            elapsed_ms=float(data.get("elapsed_ms") or 0.0),
            error=(str(data["error"]) if data.get("error") else None),
            screenshot_kind=str(data.get("screenshot_kind") or "none"),
        )


class CandidateCleaner(Protocol):
    """Lego 2 — optional LLM (or other) cleanup between OCR and catalog match."""

    name: str

    async def clean(
        self,
        candidates: list[OcrTitleCandidate],
        *,
        raw_text: str = "",
    ) -> list[OcrTitleCandidate]:
        ...


class IdentityCleaner:
    """No-op cleaner — pass OCR candidates straight to catalog match."""

    name = "identity"

    async def clean(
        self,
        candidates: list[OcrTitleCandidate],
        *,
        raw_text: str = "",
    ) -> list[OcrTitleCandidate]:
        return list(candidates)


DEFAULT_PHOTO_CLEANER_MODEL = "qwen2.5:3b"

_CLEANER_SYSTEM = """You clean noisy book-spine OCR into a list of real books.

Rules:
- Return JSON only: {"books":[{"title":"...","author":"..."|null}, ...]}
- Fix obvious OCR typos and merge split title fragments.
- Drop junk (publishers, "Designed by", page chrome, random words).
- Prefer title+author when both are present in the OCR evidence.
- Do NOT invent books that are not supported by the OCR candidates or raw text.
- Deduplicate near-identical titles. Keep at most 40 books.
"""


class _CleanedBook(BaseModel):
    title: str
    author: str | None = None


class _CleanedBooksOut(BaseModel):
    books: list[_CleanedBook] = Field(default_factory=list)


def _evidence_blob(candidates: list[OcrTitleCandidate], raw_text: str) -> str:
    parts = [normalize_title_key(raw_text or "")]
    for c in candidates:
        parts.append(normalize_title_key(c.title))
        if c.author:
            parts.append(normalize_title_key(c.author))
    return " | ".join(p for p in parts if p)


def _is_grounded(
    title: str,
    candidates: list[OcrTitleCandidate],
    raw_text: str,
) -> bool:
    """Reject invented titles that share almost no evidence with OCR."""
    tkey = normalize_title_key(title)
    if len(tkey) < 4:
        return False
    blob = _evidence_blob(candidates, raw_text)
    if tkey in blob:
        return True
    if any(titles_fuzzy_match(title, c.title) for c in candidates):
        return True
    tokens = [t for t in tkey.split() if len(t) > 2]
    if not tokens:
        return False
    hits = sum(1 for t in tokens if t in blob)
    if len(tokens) == 1:
        return hits == 1 and len(tokens[0]) >= 6
    return hits >= max(2, (len(tokens) + 1) // 2)


def _parse_cleaner_json(text: str) -> dict[str, Any]:
    text = (text or "").strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        m_obj = re.search(r"\{[\s\S]*\}", text)
        m_arr = re.search(r"\[[\s\S]*\]", text)
        if m_obj:
            data = json.loads(m_obj.group())
        elif m_arr:
            data = json.loads(m_arr.group())
        else:
            raise
    if isinstance(data, list):
        return {"books": data}
    return data


class OllamaCandidateCleaner:
    """Lego 2 — Ollama LLM cleanup (default qwen2.5:3b)."""

    def __init__(self, model: str | None = None):
        self.model = (
            model
            or os.getenv("PHOTO_CLEANER_MODEL")
            or DEFAULT_PHOTO_CLEANER_MODEL
        ).strip()
        self.name = f"ollama:{self.model}"

    async def clean(
        self,
        candidates: list[OcrTitleCandidate],
        *,
        raw_text: str = "",
    ) -> list[OcrTitleCandidate]:
        if not candidates and not (raw_text or "").strip():
            return []

        lines = []
        for i, c in enumerate(candidates, 1):
            auth = f" | author={c.author}" if c.author else ""
            lines.append(f"{i}. title={c.title}{auth} conf={c.confidence:.2f}")
        user = (
            "OCR title candidates:\n"
            + ("\n".join(lines) if lines else "(none)")
            + "\n\nRaw OCR text (evidence only):\n"
            + (raw_text[:6000] if raw_text else "(empty)")
            + "\n\nReturn JSON {\"books\":[...]} only."
        )

        from app.llm import call_ollama

        try:
            raw = await call_ollama(
                _CLEANER_SYSTEM,
                user,
                model=self.model,
                temperature=0.0,
            )
            parsed = _CleanedBooksOut.model_validate(_parse_cleaner_json(raw))
        except Exception:
            return list(candidates)

        out: list[OcrTitleCandidate] = []
        seen: set[str] = set()
        for book in parsed.books:
            title = (book.title or "").strip()
            if not title:
                continue
            author = (book.author or None)
            if author:
                author = author.strip() or None
            if not _is_grounded(title, candidates, raw_text):
                continue
            key = normalize_title_key(title)
            if key in seen:
                continue
            seen.add(key)
            out.append(
                OcrTitleCandidate(
                    title=title,
                    author=author,
                    confidence=0.85,
                    source_line=f"llm:{self.model}",
                )
            )
        return out or list(candidates)


def get_candidate_cleaner(name: str | None = None) -> CandidateCleaner:
    """Factory: identity | ollama | qwen2.5:3b | ollama:qwen2.5:3b | model tag."""
    raw = (name or os.getenv("PHOTO_CANDIDATE_CLEANER") or "identity").strip()
    key = raw.casefold()
    if key in {"", "identity", "none", "noop", "off"}:
        return IdentityCleaner()
    if key in {"ollama", "llm", "qwen"}:
        return OllamaCandidateCleaner()
    if key == "qwen2.5:3b":
        return OllamaCandidateCleaner(model="qwen2.5:3b")
    if key.startswith("ollama:"):
        return OllamaCandidateCleaner(
            model=raw.split(":", 1)[1].strip() or DEFAULT_PHOTO_CLEANER_MODEL
        )
    return OllamaCandidateCleaner(model=raw)


def _tier_for_match(
    *,
    book: dict[str, Any] | None,
    query_title: str,
    query_author: str | None,
    ocr_confidence: float,
    title_author_ambiguous: bool = False,
) -> tuple[str, bool, float | None]:
    """Return (match_tier, needs_review, match_score)."""
    if not book:
        return "custom", True, None
    score = score_title_match(query_title, query_author, book)
    # Short / one-word OCR crumbs without author (e.g. "Michael", "Hooked") can
    # exact-match the wrong catalog row — never treat those as Import-confident.
    q_tokens = [t for t in normalize_title_key(query_title or "").split() if t]
    ambiguous_short = (
        len(q_tokens) <= 1
        and len("".join(q_tokens)) <= 10
        and not (query_author and str(query_author).strip())
    )
    # Same title, multiple catalog authors, no OCR author → never confident.
    if title_author_ambiguous and not (query_author and str(query_author).strip()):
        if score >= MIN_CONFIDENT_MATCH_SCORE:
            return "low", True, score
        return "custom", True, score
    # "The Immortal" alone often false-locks onto a short unrelated catalog title
    # when OCR wrapped a longer spine ("… Life of Henrietta Lacks"). Never high.
    catalog_tokens = [
        t for t in normalize_title_key(str(book.get("title") or "")).split() if t
    ]
    short_article_exact = (
        len(q_tokens) == 2
        and q_tokens[0] == "the"
        and len(catalog_tokens) <= 3
        and normalize_title_key(query_title) == normalize_title_key(str(book.get("title") or ""))
        and not (query_author and str(query_author).strip())
    )
    if short_article_exact:
        if score >= MIN_CONFIDENT_MATCH_SCORE:
            return "low", True, score
        return "custom", True, score
    # High: confident matcher score + decent OCR signal + not ambiguous short
    if (
        not ambiguous_short
        and score >= MIN_CONFIDENT_MATCH_SCORE + 15
        and ocr_confidence >= 0.7
    ):
        return "high", False, score
    if score >= MIN_CONFIDENT_MATCH_SCORE:
        return "low", True, score
    return "custom", True, score


def _primary_author_key(author: str | None) -> str:
    """Rough surname / primary-author token for ambiguity checks."""
    raw = (author or "").split(",")[0].strip()
    if not raw:
        return ""
    toks = [t for t in re.sub(r"[^A-Za-zÀ-ÿ\s\-']+", " ", raw).split() if len(t) > 1]
    if not toks:
        return ""
    return toks[-1].casefold()


async def catalog_title_has_multiple_authors(
    store: Any,
    title: str,
) -> bool:
    """True when exact title matches resolve to 2+ distinct primary authors (A)."""
    matches = await store.search_books_by_title_author(title, None, limit=20)
    if not matches:
        return False
    exact: list[dict[str, Any]] = []
    for book in matches:
        if pick_exact_title_match(title, [book]) is not None:
            exact.append(book)
        elif pick_exact_title_match(f"The {title}", [book]) is not None:
            exact.append(book)
    keys = { _primary_author_key(b.get("author")) for b in exact }
    keys.discard("")
    return len(keys) >= 2


def _is_author_orphan_candidate(cand: OcrTitleCandidate) -> bool:
    """Candidate that is really an author line (C), not a book title."""
    if (cand.author or "").strip():
        return False
    t = (cand.title or "").strip()
    if not t:
        return False
    if _looks_like_strong_title(t) and not (
        _looks_like_person_name(t)
        or _looks_like_detailed_author(t)
        or _looks_like_all_caps_name(t)
    ):
        return False
    if _looks_like_book_title(t) and len(t.split()) >= 3:
        return False
    return (
        _looks_like_detailed_author(t)
        or _looks_like_person_name(t)
        or _looks_like_all_caps_name(t)
        or (_looks_like_author_token(t) and len(t.split()) <= 3)
    )


def _title_looks_like_person_name(title: str) -> bool:
    t = (title or "").strip()
    if not t:
        return False
    # Real book titles must not be reclassified into author orphans
    # (*Wuthering Heights*, *Wild Dark Shore*, *Rebel Witch*, …).
    if _looks_like_strong_title(t) or _looks_like_book_title(t):
        return False
    return (
        _looks_like_person_name(t)
        or _looks_like_detailed_author(t)
        or _looks_like_all_caps_name(t)
    )


def reclassify_misplaced_author_candidates(
    candidates: list[OcrTitleCandidate],
) -> list[OcrTitleCandidate]:
    """Turn person-name 'titles' into author orphans (even if a wrong author was glued).

    OCR often emits ``Albert Camus`` with ``Tara Westover`` as author (spine bleed).
    Those must become orphans so they can attach to the real title (*The Stranger*).

    Book titles that look name-like but contain bookish nouns (*Rebel Witch*) are
    not reclassified — see ``_TITLEISH_NOUNS`` in ``photo_ocr``.
    """
    out: list[OcrTitleCandidate] = []
    for cand in candidates:
        title = (cand.title or "").strip()
        glued = (cand.author or "").strip() or None
        if not title or not _title_looks_like_person_name(title):
            out.append(cand)
            continue
        # Title is a person name → author orphan.
        out.append(
            OcrTitleCandidate(
                title=title,
                author=None,
                confidence=cand.confidence,
                source_line=cand.source_line or title,
            )
        )
        # Glued "author" that is also a name becomes its own orphan.
        if glued and _title_looks_like_person_name(glued):
            out.append(
                OcrTitleCandidate(
                    title=glued,
                    author=None,
                    confidence=cand.confidence,
                    source_line=f"{cand.source_line or title}|split:{glued}",
                )
            )
    return out


def _merge_title_with_orphan(
    title_cand: OcrTitleCandidate,
    orphan: OcrTitleCandidate,
) -> OcrTitleCandidate:
    author = (orphan.title or "").strip() or None
    return OcrTitleCandidate(
        title=title_cand.title,
        author=author,
        confidence=max(title_cand.confidence, orphan.confidence),
        source_line=f"{title_cand.source_line or title_cand.title}|author:{orphan.title}",
    )


def pair_orphan_author_candidates(
    candidates: list[OcrTitleCandidate],
    *,
    max_distance: int = 4,
    allow_pair: Any | None = None,
) -> list[OcrTitleCandidate]:
    """Attach orphan author crumbs to neighboring title-only candidates (C).

    Example: ``The Stranger`` + ``Albert Camus`` → one candidate with author set.
    Leftover orphans stay in the list as custom-friendly rows.

    ``allow_pair(title, author_name) -> bool`` optionally rejects bad proximity pairs
    (e.g. catalog author does not overlap).
    """
    if not candidates:
        return []
    orphans: list[tuple[int, OcrTitleCandidate]] = []
    mains: list[tuple[int, OcrTitleCandidate]] = []
    for i, c in enumerate(candidates):
        if _is_author_orphan_candidate(c):
            orphans.append((i, c))
        else:
            mains.append((i, c))
    if not orphans or not mains:
        return list(candidates)

    used_orphan_idx: set[int] = set()
    out: list[OcrTitleCandidate] = []
    for mi, c in mains:
        if (c.author or "").strip():
            out.append(c)
            continue
        # Prefer the nearest unused orphan by original OCR order.
        best: tuple[int, OcrTitleCandidate] | None = None
        best_dist = 10**9
        for oi, o in orphans:
            if oi in used_orphan_idx:
                continue
            dist = abs(oi - mi)
            if dist > max_distance or dist >= best_dist:
                continue
            author_name = (o.title or "").strip()
            if allow_pair is not None and not allow_pair(c.title, author_name):
                continue
            best_dist = dist
            best = (oi, o)
        if best is not None:
            oi, o = best
            used_orphan_idx.add(oi)
            out.append(_merge_title_with_orphan(c, o))
        else:
            out.append(c)

    for oi, o in orphans:
        if oi not in used_orphan_idx:
            out.append(o)
    return out


async def _catalog_authors_for_exact_title(store: Any, title: str) -> list[str]:
    matches = await store.search_books_by_title_author(title, None, limit=20)
    authors: list[str] = []
    for book in matches or []:
        if pick_exact_title_match(title, [book]) is not None or pick_exact_title_match(
            f"The {title}", [book]
        ) is not None:
            a = (book.get("author") or "").strip()
            if a:
                authors.append(a)
    return authors


def _author_name_overlaps_any(name: str, catalog_authors: list[str]) -> bool:
    from app.shelf_ingest import _author_token_overlap

    return any(_author_token_overlap(name, a) for a in catalog_authors)


async def pair_orphan_authors_for_preview(
    store: Any,
    candidates: list[OcrTitleCandidate],
) -> list[OcrTitleCandidate]:
    """Catalog-aware orphan pairing for photo preview.

    1. Reclassify person-name titles (with wrong glued authors) into orphans.
    2. Pair orphans onto ambiguous multi-author titles anywhere in the list
       when the orphan matches one of those catalog authors (*The Stranger* + Camus).
    3. Proximity-pair leftovers only when the catalog author overlaps the orphan
       (avoids Kingsolver → *Civilization*).
    """
    from app.shelf_ingest import _author_token_overlap

    candidates = reclassify_misplaced_author_candidates(candidates)
    if not candidates:
        return []

    orphans: list[tuple[int, OcrTitleCandidate]] = []
    mains: list[tuple[int, OcrTitleCandidate]] = []
    for i, c in enumerate(candidates):
        if _is_author_orphan_candidate(c):
            orphans.append((i, c))
        else:
            mains.append((i, c))
    if not orphans:
        return candidates

    used_orphan_idx: set[int] = set()
    paired_main_idx: set[int] = set()
    paired: dict[int, OcrTitleCandidate] = {}

    # Phase 1: ambiguous titles ↔ matching author orphans (any distance).
    for mi, c in mains:
        if (c.author or "").strip():
            continue
        title = (c.title or "").strip()
        if not title:
            continue
        cat_authors = await _catalog_authors_for_exact_title(store, title)
        author_keys = {_primary_author_key(a) for a in cat_authors}
        author_keys.discard("")
        if len(author_keys) < 2:
            continue
        best: tuple[int, OcrTitleCandidate, int] | None = None
        for oi, o in orphans:
            if oi in used_orphan_idx:
                continue
            name = (o.title or "").strip()
            if not name or not _author_name_overlaps_any(name, cat_authors):
                continue
            dist = abs(oi - mi)
            if best is None or dist < best[2]:
                best = (oi, o, dist)
        if best is not None:
            oi, o, _ = best
            used_orphan_idx.add(oi)
            paired_main_idx.add(mi)
            paired[mi] = _merge_title_with_orphan(c, o)

    # Phase 2: proximity with catalog author-overlap gate.
    async def _allow(title: str, author_name: str) -> bool:
        if not title or not author_name:
            return False
        book = await resolve_import_catalog_match(store, title, author_name)
        if not book:
            return False
        return _author_token_overlap(author_name, book.get("author"))

    # Sync allow_pair can't await — run proximity manually with async checks.
    remaining_orphans = [(oi, o) for oi, o in orphans if oi not in used_orphan_idx]
    for mi, c in mains:
        if mi in paired_main_idx or (c.author or "").strip():
            continue
        title = (c.title or "").strip()
        best: tuple[int, OcrTitleCandidate, int] | None = None
        for oi, o in remaining_orphans:
            if oi in used_orphan_idx:
                continue
            dist = abs(oi - mi)
            if dist > 4:
                continue
            name = (o.title or "").strip()
            if not await _allow(title, name):
                continue
            if best is None or dist < best[2]:
                best = (oi, o, dist)
        if best is not None:
            oi, o, _ = best
            used_orphan_idx.add(oi)
            paired_main_idx.add(mi)
            paired[mi] = _merge_title_with_orphan(c, o)

    out: list[OcrTitleCandidate] = []
    for mi, c in mains:
        out.append(paired.get(mi, c))
    for oi, o in orphans:
        if oi not in used_orphan_idx:
            out.append(o)
    return out


async def build_photo_import_preview(
    store: Any,
    ocr: OcrResult,
    *,
    cleaner: CandidateCleaner | None = None,
    max_rows: int = MAX_IMPORT_TITLES,
) -> PhotoImportPreview:
    """Lego 2 (optional) + Lego 3: clean candidates → catalog match → preview rows.

    Does not write to the database.
    """
    import time

    t0 = time.perf_counter()
    cleaner = cleaner or IdentityCleaner()
    from app.photo_screenshot import detect_screenshot_kind

    screenshot_kind = detect_screenshot_kind(ocr.raw_text or "")
    if ocr.error:
        return PhotoImportPreview(
            image_path=ocr.image_path,
            cleaner_name=cleaner.name,
            error=ocr.error,
            elapsed_ms=round((time.perf_counter() - t0) * 1000.0, 1),
            screenshot_kind=screenshot_kind,
        )

    cleaned = await cleaner.clean(ocr.candidates, raw_text=ocr.raw_text or "")

    # Expand glued multi-title OCR lines into separate match candidates.
    expanded: list[OcrTitleCandidate] = []
    seen_keys: set[str] = set()
    for cand in cleaned:
        parts = expand_glued_ocr_candidates(
            cand.title, cand.author, confidence=cand.confidence
        )
        for title, author, conf in parts:
            title = (title or "").strip()
            if not title:
                continue
            key = f"{title.casefold()}|{((author or '').casefold())}"
            if key in seen_keys:
                continue
            seen_keys.add(key)
            expanded.append(
                OcrTitleCandidate(
                    title=title,
                    author=author,
                    confidence=conf,
                    source_line=cand.source_line or cand.title,
                )
            )
    cleaned = await pair_orphan_authors_for_preview(store, expanded or cleaned)

    truncated = len(cleaned) > max_rows
    cleaned = cleaned[:max_rows]

    rows: list[PhotoImportPreviewRow] = []
    for cand in cleaned:
        title = strip_marketing_subtitle((cand.title or "").strip())
        if not title:
            continue
        author = (cand.author or None) and cand.author.strip() or None
        book = await resolve_import_catalog_match(store, title, author)
        if not book and title.casefold().startswith("the "):
            book = await resolve_import_catalog_match(store, title[4:].strip(), author)
            if book:
                title = title[4:].strip()
        ambiguous = False
        if book and not author:
            ambiguous = await catalog_title_has_multiple_authors(store, title)
        tier, needs_review, score = _tier_for_match(
            book=book,
            query_title=title,
            query_author=author,
            ocr_confidence=cand.confidence,
            title_author_ambiguous=ambiguous,
        )
        rows.append(
            PhotoImportPreviewRow(
                ocr_title=title,
                ocr_author=author,
                ocr_confidence=cand.confidence,
                match_tier=tier if book else "custom",
                needs_review=needs_review if book else True,
                catalog_book_id=int(book["id"]) if book and book.get("id") is not None else None,
                catalog_title=(book.get("title") if book else None),
                catalog_author=(book.get("author") if book else None),
                match_score=score if book else None,
            )
        )

    return PhotoImportPreview(
        image_path=ocr.image_path,
        rows=rows,
        cleaner_name=cleaner.name,
        truncated=truncated,
        elapsed_ms=round((time.perf_counter() - t0) * 1000.0, 1),
        screenshot_kind=screenshot_kind,
    )


def _catalog_title_matches_gold(catalog_title: str, gold_title: str) -> bool:
    """True when a catalog edition corresponds to a gold shelf title.

    Allows subtitle editions (Chip War → Chip War: The Fight…) which the
    stricter OCR fuzzy matcher intentionally rejects for series prefixes.
    Also accepts alias-normalized gold titles (e.g. Spanish OCR gold → English catalog).
    """
    candidates = [gold_title]
    aliased, _ = search_title_author_for_entry(ShelfEntry(title=gold_title, author=None))
    if aliased and aliased != gold_title:
        candidates.append(aliased)

    for gt in candidates:
        if titles_fuzzy_match(catalog_title, gt):
            return True
        ck = normalize_title_key(catalog_title)
        gk = normalize_title_key(gt)
        if not ck or not gk:
            continue
        core = ck.split(":")[0].strip()
        if core == gk or titles_fuzzy_match(core, gt):
            return True
        if ck.startswith(gk) and (len(ck) == len(gk) or ck[len(gk)] in " :-("):
            return True
    return False


def score_preview_against_gold(
    preview: PhotoImportPreview,
    gold: list[dict[str, str]],
) -> dict[str, Any]:
    """End-to-end eval: gold title → correct catalog hit (evaluation only).

    Primary metric for LLM A/B later:
      catalog_hit_recall = (# gold titles with a matching catalog row) / (# gold)

    A gold title "hits" when some preview row has a catalog_title that
    corresponds to the gold title (or, if custom-only, ocr_title matches —
    counted separately as custom_only_hit, not a catalog hit).
    """
    matched_gold: list[str] = []
    custom_only: list[str] = []
    missed: list[str] = []
    used_rows: set[int] = set()

    for g in gold:
        gtitle = g.get("title") or ""
        hit_catalog_i: int | None = None
        hit_custom_i: int | None = None
        for i, row in enumerate(preview.rows):
            if i in used_rows:
                continue
            if row.catalog_title and _catalog_title_matches_gold(row.catalog_title, gtitle):
                hit_catalog_i = i
                break
            if titles_fuzzy_match(row.ocr_title, gtitle):
                hit_custom_i = i
        if hit_catalog_i is not None:
            matched_gold.append(gtitle)
            used_rows.add(hit_catalog_i)
        elif hit_custom_i is not None:
            custom_only.append(gtitle)
            used_rows.add(hit_custom_i)
        else:
            missed.append(gtitle)

    n_gold = len(gold) or 1
    catalog_rows = [r for r in preview.rows if r.catalog_book_id is not None]
    gold_titles = [g.get("title") or "" for g in gold]
    precise = 0
    for r in catalog_rows:
        if any(
            _catalog_title_matches_gold(r.catalog_title or "", gt) for gt in gold_titles
        ):
            precise += 1

    return {
        "gold_count": len(gold),
        "preview_rows": len(preview.rows),
        "catalog_matched_rows": len(catalog_rows),
        "catalog_hit_recall": round(len(matched_gold) / n_gold, 3),
        "custom_only_recall": round(len(custom_only) / n_gold, 3),
        "any_hit_recall": round((len(matched_gold) + len(custom_only)) / n_gold, 3),
        "catalog_match_precision": round(precise / max(len(catalog_rows), 1), 3),
        "matched_gold": matched_gold,
        "custom_only_gold": custom_only,
        "missed_gold": missed,
        "high_tier": sum(1 for r in preview.rows if r.match_tier == "high"),
        "low_tier": sum(1 for r in preview.rows if r.match_tier == "low"),
        "custom_tier": sum(1 for r in preview.rows if r.match_tier == "custom"),
        "cleaner_name": preview.cleaner_name,
    }


def evaluate_preview_against_fixture(
    image_name: str,
    preview: PhotoImportPreview,
    *,
    min_catalog_hit_recall: float = 0.5,
) -> dict[str, Any]:
    """Pass/fail helper for Slice B gold-backed shelves."""
    gold = load_gold_list(image_name)
    if not gold:
        return {
            "fixture": image_name,
            "pass": len(preview.rows) >= 1 and preview.error is None,
            "reason": "no gold list — structural check only",
            "preview_rows": len(preview.rows),
        }
    score = score_preview_against_gold(preview, gold)
    ok = score["catalog_hit_recall"] >= min_catalog_hit_recall and preview.error is None
    return {
        "fixture": image_name,
        "pass": ok,
        "reason": None
        if ok
        else (
            f"catalog_hit_recall={score['catalog_hit_recall']} "
            f"(need ≥{min_catalog_hit_recall}); missed={score['missed_gold']}"
        ),
        **score,
    }
