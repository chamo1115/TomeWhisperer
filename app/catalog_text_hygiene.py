"""Catalog text hygiene: junk stripping, corruption detection, row sanitization."""

from __future__ import annotations

import re
from typing import Any

from app.list_match_utils import normalize_title_key

# API / scraper noise that must never surface in recs or embeddings.
_JUNK_TOKEN_RE = re.compile(
    r"("
    r"\bnyt:[a-z0-9_\-=]+|"
    r"=\d{4}-\d{2}-\d{2}\b|"
    r"\btrade[- ]fiction[- ]paperback|"
    r"\bnew york times(?:\s+(?:reviewed|bestseller|best[- ]selling?))?|"
    r"\bbestseller list|"
    r"\bnytimes\.com|"
    r"\bgoodreads\.com|"
    r"\bamazon\.com"
    r")\b",
    re.I,
)
_JUNK_ONLY_RE = re.compile(
    r"^(?:nyt:[a-z0-9_\-]+(?:\s+and\s+)?)+(?:new york times bestseller)?\.?$",
    re.I,
)
_XIANXIA_RE = re.compile(
    r"\b(xianxia|danmei|cultivation|demonic cultivation|web novel|webnovel)\b",
    re.I,
)
_MEMOIR_RE = re.compile(
    r"\b(memoir|autobiograph|supermodel|fashion world|celebrity)\b",
    re.I,
)
_ANTHOLOGY_RE = re.compile(
    r"\b(anthology|best of the year|year'?s best|volume \d+|collection of stories)\b",
    re.I,
)

_MASS_MARKET_ROMANCE_AUTHORS = frozenset(
    {
        "danielle steel",
        "jojo moyes",
        "janette oke",
        "nicholas sparks",
        "debbie macomber",
        "robyn carr",
    }
)

_THRILLER_AIRPORT_AUTHORS = frozenset(
    {
        "dan brown",
    }
)


def strip_junk_tokens(text: str | None) -> str | None:
    """Remove API/scraper tokens; collapse whitespace."""
    if not text:
        return None
    t = str(text).strip()
    if not t:
        return None
    t = re.sub(r"^#+\s*\[[^\]]+\]\([^)]+\)\s*", "", t).strip()
    t = re.sub(r"\\r\\n|\\n", " ", t)
    t = _JUNK_TOKEN_RE.sub(" ", t)
    t = re.sub(r"\s+", " ", t).strip(" ,;.")
    return t or None


def is_junk_catalog_text(text: str | None, *, min_meaningful_len: int = 40) -> bool:
    """True when text is empty or mostly API/scraper noise."""
    if not text or not str(text).strip():
        return True
    raw = str(text).strip()
    if _JUNK_ONLY_RE.match(raw):
        return True
    cleaned = strip_junk_tokens(raw) or ""
    if len(cleaned) < min_meaningful_len:
        if _JUNK_TOKEN_RE.search(raw):
            return True
        junk_hits = len(_JUNK_TOKEN_RE.findall(raw))
        if junk_hits >= 1 and len(cleaned) < min_meaningful_len:
            return True
    # Mostly structural tags, little prose
    alpha = sum(1 for c in cleaned if c.isalpha())
    if len(cleaned) > 0 and alpha / len(cleaned) < 0.5:
        return True
    return False


def _title_tokens(title: str) -> set[str]:
    key = normalize_title_key(title)
    parts = {p for p in key.split() if len(p) > 2}
    return {p for p in parts if p not in {"the", "and", "for", "with", "from"}}


def description_coherent_with_title(row: dict[str, Any]) -> bool:
    """
    False when description clearly belongs to a different work
    (e.g. memoir blurb on a literary novel title).
    """
    title = (row.get("title") or "").strip()
    desc = strip_junk_tokens(row.get("description")) or ""
    if not title:
        return True
    if len(desc) < 30:
        return True

    title_tokens = _title_tokens(title)
    desc_lower = desc.lower()
    title_lower = title.lower()

    # Strong title overlap — probably fine
    if any(tok in desc_lower for tok in title_tokens if len(tok) > 3):
        return True
    if title_lower[:20] in desc_lower:
        return True

    # Memoir/celebrity description on non-memoir title
    title_looks_memoir = bool(_MEMOIR_RE.search(title_lower))
    if _MEMOIR_RE.search(desc_lower) and not title_looks_memoir:
        return False

    # Author name in row but description centers different person/book
    author = (row.get("author") or "").split(",")[0].strip().lower()
    if author and len(author) > 3 and author not in desc_lower:
        # Description names a different author prominently
        other_author = re.search(
            r"\bby\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})\b",
            desc,
        )
        if other_author:
            named = other_author.group(1).lower()
            if named != author and author.split()[-1] not in named:
                return False

    return True


def is_corrupt_catalog_row(row: dict[str, Any]) -> bool:
    """Unrecoverable row — drop from retrieve pool."""
    desc = row.get("description")
    pitch = row.get("llm_pitch_snippet")
    if is_junk_catalog_text(desc, min_meaningful_len=30) and is_junk_catalog_text(
        pitch, min_meaningful_len=25
    ):
        blob = row.get("search_text_blob") or ""
        if is_junk_catalog_text(blob, min_meaningful_len=30):
            return True
    if desc and not description_coherent_with_title(row):
        return True
    if pitch and is_junk_catalog_text(pitch, min_meaningful_len=25):
        if not description_coherent_with_title({**row, "description": pitch}):
            if desc and not description_coherent_with_title(row):
                return True
    return False


def is_mass_market_romance_row(row: dict[str, Any]) -> bool:
    author = (row.get("author") or "").split(",")[0].strip().lower()
    if author in _MASS_MARKET_ROMANCE_AUTHORS:
        return True
    text = " ".join(
        filter(
            None,
            [row.get("title"), row.get("description"), row.get("subjects"), row.get("genres")],
        )
    ).lower()
    if re.search(r"\b(women'?s fiction|chick lit|beach read)\b", text):
        return True
    return False


def is_airport_thriller_row(row: dict[str, Any]) -> bool:
    author = (row.get("author") or "").split(",")[0].strip().lower()
    return author in _THRILLER_AIRPORT_AUTHORS


def is_xianxia_web_novel_row(row: dict[str, Any]) -> bool:
    text = " ".join(
        filter(
            None,
            [row.get("title"), row.get("description"), row.get("subjects"), row.get("genres")],
        )
    )
    return bool(_XIANXIA_RE.search(text))


def is_anthology_row(row: dict[str, Any]) -> bool:
    title = (row.get("title") or "").lower()
    if _ANTHOLOGY_RE.search(title):
        return True
    text = (row.get("description") or "")[:300].lower()
    return bool(_ANTHOLOGY_RE.search(text))


def sanitize_catalog_row(row: dict[str, Any]) -> dict[str, Any]:
    """Clean description/pitch/subjects on ingest or hygiene pass."""
    out = dict(row)
    for field in ("description", "llm_pitch_snippet", "search_text_blob"):
        if field in out and out[field]:
            out[field] = strip_junk_tokens(str(out[field]))
    raw_pitch = str(row.get("llm_pitch_snippet") or "")
    if out.get("llm_pitch_snippet"):
        if is_junk_catalog_text(raw_pitch, min_meaningful_len=20) or is_junk_catalog_text(
            out["llm_pitch_snippet"], min_meaningful_len=15
        ):
            out["llm_pitch_snippet"] = None
    for field in ("subjects", "genres"):
        if out.get(field):
            cleaned = strip_junk_tokens(str(out[field]))
            if cleaned:
                parts = [p.strip() for p in cleaned.split(",") if p.strip()]
                parts = [p for p in parts if not _JUNK_TOKEN_RE.search(p)]
                out[field] = ", ".join(parts) if parts else None
    if out.get("description") and not description_coherent_with_title(out):
        out["description"] = None
    return out