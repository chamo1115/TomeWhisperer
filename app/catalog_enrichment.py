"""M1.75c-POC: structured book metadata from OL text via local Ollama (Lane A)."""

from __future__ import annotations

import json
import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

ENRICHMENT_VERSION = "m1.75c-poc-1"
ENRICHMENT_SOURCE = "ollama_poc_v1"

Audience = Literal["Middle Grade", "Young Adult", "Adult"]
Complexity = Literal["Light", "Moderate", "Dense"]
Intensity = Literal["Clean", "Moderate", "Gritty"]
Pacing = Literal["fast-paced", "moderate", "slow-burn"]

# Controlled trope vocabulary (POC subset — extend as needed).
CANONICAL_TROPES = (
    "found-family",
    "enemies-to-lovers",
    "friends-to-lovers",
    "slow-burn-romance",
    "love-triangle",
    "second-chance-romance",
    "forbidden-love",
    "chosen-one",
    "coming-of-age",
    "fish-out-of-water",
    "mentor-figure",
    "unreliable-narrator",
    "dual-timeline",
    "multiple-pov",
    "first-person",
    "epistolary",
    "heist",
    "murder-mystery",
    "cozy-mystery",
    "psychological-thriller",
    "survival",
    "road-trip",
    "time-travel",
    "alternate-history",
    "dystopian",
    "space-opera",
    "hard-sci-fi",
    "soft-sci-fi",
    "urban-fantasy",
    "high-fantasy",
    "low-fantasy",
    "myth-retelling",
    "magic-school",
    "portal-fantasy",
    "ghost-story",
    "gothic",
    "satire",
    "dark-humor",
    "literary-fiction",
    "historical-fiction",
    "war-story",
    "family-saga",
    "redemption-arc",
    "morally-grey-protagonist",
    "strong-female-lead",
    "buddy-cop",
    "workplace",
    "small-town",
    "academia",
    "sports",
    "music-and-arts",
)

ENRICH_SYSTEM = """You classify books for a recommendation search index.
Use ONLY the catalog text provided — do not invent plot events not supported by the text.
For tropes, pick ONLY from the allowed list (exact hyphenated strings).
Return JSON only."""


def enrichment_tier(description: str | None) -> Literal["A", "B", "C"]:
    desc = (description or "").strip()
    if not desc:
        return "C"
    if len(desc) >= 120:
        return "A"
    return "B"


def _filter_tropes(raw: list[str]) -> list[str]:
    allowed = {t.lower() for t in CANONICAL_TROPES}
    out: list[str] = []
    seen: set[str] = set()
    for item in raw:
        key = str(item).strip().lower().replace(" ", "-")
        if key in allowed and key not in seen:
            seen.add(key)
            out.append(key)
        if len(out) >= 8:
            break
    return out


class BookEnrichment(BaseModel):
    target_audience: Audience
    structural_complexity: Complexity
    content_intensity: Intensity
    pacing: Pacing
    tropes: list[str] = Field(default_factory=list)
    themes: list[str] = Field(default_factory=list, max_length=8)
    llm_pitch_snippet: str = Field(..., min_length=20, max_length=500)

    @field_validator("tropes", mode="before")
    @classmethod
    def normalize_tropes(cls, v: Any) -> list[str]:
        if v is None:
            return []
        if isinstance(v, str):
            v = [t.strip() for t in re.split(r"[,;]", v) if t.strip()]
        return _filter_tropes(list(v))

    @field_validator("themes", mode="before")
    @classmethod
    def normalize_themes(cls, v: Any) -> list[str]:
        if v is None:
            return []
        if isinstance(v, str):
            v = [t.strip() for t in re.split(r"[,;]", v) if t.strip()]
        out: list[str] = []
        seen: set[str] = set()
        for item in list(v)[:12]:
            s = str(item).strip()[:60]
            if s and s.lower() not in seen:
                seen.add(s.lower())
                out.append(s)
            if len(out) >= 8:
                break
        return out


def build_enrich_user_prompt(row: dict[str, Any], *, tier: str) -> str:
    tropes_list = ", ".join(CANONICAL_TROPES)
    desc = (row.get("description") or "").strip()
    if tier == "B":
        desc = desc[:400]
    elif tier == "C":
        desc = "(no description — infer only broad audience/themes from subjects)"

    return f"""Title: {row.get('title') or 'Unknown'}
Author: {row.get('author') or 'Unknown'}
Subjects: {row.get('subjects') or row.get('genres') or ''}
Description:
{desc}

Allowed tropes (pick 0-6 that clearly apply): {tropes_list}

Return JSON:
{{
  "target_audience": "Middle Grade" | "Young Adult" | "Adult",
  "structural_complexity": "Light" | "Moderate" | "Dense",
  "content_intensity": "Clean" | "Moderate" | "Gritty",
  "pacing": "fast-paced" | "moderate" | "slow-burn",
  "tropes": ["from allowed list only"],
  "themes": ["short theme phrases"],
  "llm_pitch_snippet": "2-3 sentences, no spoilers, grounded in description"
}}"""


def build_search_text_blob(row: dict[str, Any], enrichment: BookEnrichment) -> str:
    parts = [
        row.get("title") or "",
        row.get("author") or "",
        ", ".join(enrichment.tropes),
        ", ".join(enrichment.themes),
        row.get("subjects") or row.get("genres") or "",
        row.get("work_origin") or "",
        (row.get("franchise_key") or "").replace("_", " "),
    ]
    return " ".join(p for p in parts if p).strip()


def build_embed_text(row: dict[str, Any], enrichment: BookEnrichment) -> str:
    tropes = ", ".join(enrichment.tropes) or "general-fiction"
    themes = ", ".join(enrichment.themes) or "fiction"
    pitch = enrichment.llm_pitch_snippet.strip()
    return (
        f"A {enrichment.pacing} {enrichment.target_audience} fiction book titled "
        f"'{row.get('title') or 'Unknown'}' by {row.get('author') or 'Unknown'}. "
        f"Features tropes like {tropes}. Themes include {themes}. "
        f"Summary: {pitch}"
    )


def apply_enrichment_to_row(row: dict[str, Any], enrichment: BookEnrichment) -> dict[str, Any]:
    row = dict(row)
    row["target_audience"] = enrichment.target_audience
    row["structural_complexity"] = enrichment.structural_complexity
    row["content_intensity"] = enrichment.content_intensity
    row["pacing"] = enrichment.pacing
    row["tropes"] = enrichment.tropes
    row["themes"] = enrichment.themes
    row["llm_pitch_snippet"] = enrichment.llm_pitch_snippet
    row["search_text_blob"] = build_search_text_blob(row, enrichment)
    row["embed_text"] = build_embed_text(row, enrichment)
    row["enrichment_source"] = ENRICHMENT_SOURCE
    row["enrichment_version"] = ENRICHMENT_VERSION
    row["enrichment_tier"] = enrichment_tier(row.get("description"))
    return row


def skip_enrichment_row(row: dict[str, Any]) -> bool:
    return row.get("enrichment_version") == ENRICHMENT_VERSION


def subjects_only_fallback(row: dict[str, Any]) -> dict[str, Any]:
    """Tier C: no LLM — minimal fields from subjects."""
    title = row.get("title") or "Unknown"
    author = row.get("author") or "Unknown"
    subjects = row.get("subjects") or row.get("genres") or ""
    pitch = f"{title} by {author}. Catalog tags: {subjects[:200]}."
    enrichment = BookEnrichment(
        target_audience="Adult",
        structural_complexity="Moderate",
        content_intensity="Moderate",
        pacing="moderate",
        tropes=[],
        themes=[t.strip() for t in subjects.split(",")[:5] if t.strip()],
        llm_pitch_snippet=pitch[:400],
    )
    return apply_enrichment_to_row(row, enrichment)
