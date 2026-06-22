"""M1.75f: rules-based catalog enrichment (no Ollama) for tier B/C rows."""

from __future__ import annotations

import re
from typing import Any, Literal

from app.catalog_enrichment import (
    BookEnrichment,
    _filter_tropes,
    apply_enrichment_to_row,
    build_embed_text,
    build_search_text_blob,
    enrichment_tier,
)
from app.catalog_ip_tags import (
    apply_ip_tags_to_row,
    infer_franchise_key,
    infer_work_origin,
    is_juvenile_title_row,
)

ENRICHMENT_VERSION = "m1.75f-rules-1"
ENRICHMENT_SOURCE = "agent_rules_v1"

Audience = Literal["Middle Grade", "Young Adult", "Adult"]
Complexity = Literal["Light", "Moderate", "Dense"]
Intensity = Literal["Clean", "Moderate", "Gritty"]
Pacing = Literal["fast-paced", "moderate", "slow-burn"]

# (regex on combined text, tropes to add)
_SUBJECT_TROPE_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    (r"\bhard\s+sci", ("hard-sci-fi",)),
    (r"\bscience[- ]fiction\b|\bsci[- ]fi\b", ("soft-sci-fi",)),
    (r"\bspace\s+opera\b", ("space-opera",)),
    (r"\bdystop", ("dystopian",)),
    (r"\btime\s+travel", ("time-travel",)),
    (r"\balternate\s+history", ("alternate-history",)),
    (r"\bsurvival\b", ("survival",)),
    (r"\bhorror\b", ("ghost-story", "psychological-thriller")),
    (r"\bghost\b|\bhaunted\b", ("ghost-story",)),
    (r"\bgothic\b", ("gothic",)),
    (r"\bmurder\b|\bmystery\b|\bdetective\b", ("murder-mystery",)),
    (r"\bthriller\b|\bsuspense\b", ("psychological-thriller",)),
    (r"\bromance\b", ("slow-burn-romance",)),
    (r"\benemies.to.lovers\b", ("enemies-to-lovers",)),
    (r"\bfriends.to.lovers\b", ("friends-to-lovers",)),
    (r"\bforbidden\s+love\b", ("forbidden-love",)),
    (r"\bcoming.of.age\b|\bjuvenile\b", ("coming-of-age",)),
    (r"\byoung\s+adult\b", ("coming-of-age",)),
    (r"\bfantasy\b", ("high-fantasy",)),
    (r"\burban\s+fantasy\b", ("urban-fantasy",)),
    (r"\bhistorical\b", ("historical-fiction",)),
    (r"\bliterary\b", ("literary-fiction",)),
    (r"\bwar\b|\bworld\s+war\b", ("war-story",)),
    (r"\bfamily\s+saga\b|\bgenerational\b", ("family-saga",)),
    (r"\bheist\b|\bcaper\b", ("heist",)),
    (r"\broad\s+trip\b", ("road-trip",)),
    (r"\bsatire\b|\bsatirical\b", ("satire",)),
    (r"\bacademia\b|\buniversity\b", ("academia",)),
    (r"\bsmall\s+town\b", ("small-town",)),
    (r"\bsports?\b|\bathletic\b", ("sports",)),
    (r"\bmyth\b|\bretelling\b", ("myth-retelling",)),
    (r"\bmagic\s+school\b", ("magic-school",)),
    (r"\bportal\b", ("portal-fantasy",)),
    (r"\bpolitical\b|\bintrigue\b", ("multiple-pov",)),
    (r"\bfirst.contact\b|\balien\b", ("hard-sci-fi", "survival")),
    (r"\bchosen\s+one\b|\bprophecy\b", ("chosen-one",)),
    (r"\bmentor\b", ("mentor-figure",)),
    (r"\bunreliable\b", ("unreliable-narrator",)),
    (r"\bmultiple\s+(pov|narrator)", ("multiple-pov",)),
    (r"\bepistolary\b|\bletters\b", ("epistolary",)),
    (r"\bredemption\b", ("redemption-arc",)),
    (r"\bmoral(?:ly)?\s+(grey|gray|ambigu)", ("morally-grey-protagonist",)),
    (r"\bstrong\s+(female|woman)\b", ("strong-female-lead",)),
    (r"\bfound\s+family\b", ("found-family",)),
    (r"\bcozy\b", ("cozy-mystery",)),
)

_THEME_RULES: tuple[tuple[str, str], ...] = (
    (r"\bidentity\b", "identity"),
    (r"\brevenge\b", "revenge"),
    (r"\bguilt\b", "guilt"),
    (r"\bredemption\b", "redemption"),
    (r"\bpower\b", "power and corruption"),
    (r"\bsurvival\b", "survival"),
    (r"\bfriendship\b", "friendship"),
    (r"\bfamily\b", "family"),
    (r"\blove\b", "love"),
    (r"\bwar\b", "war"),
    (r"\bjustice\b", "justice"),
    (r"\bfaith\b", "faith"),
    (r"\bpolitics\b", "political intrigue"),
    (r"\btechnology\b", "technology"),
    (r"\bnature\b", "nature"),
    (r"\bisolation\b", "isolation"),
    (r"\bsecrets?\b", "secrets"),
)


def _combined_catalog_text(row: dict[str, Any]) -> str:
    parts = [
        row.get("title") or "",
        row.get("author") or "",
        row.get("description") or "",
        row.get("subjects") or "",
        row.get("genres") or "",
    ]
    return " ".join(parts).lower()


def infer_tropes_from_text(text: str) -> list[str]:
    found: list[str] = []
    for pattern, tropes in _SUBJECT_TROPE_RULES:
        if re.search(pattern, text, re.I):
            found.extend(tropes)
    return _filter_tropes(found)


def infer_themes_from_text(text: str) -> list[str]:
    themes: list[str] = []
    seen: set[str] = set()
    for pattern, label in _THEME_RULES:
        if re.search(pattern, text, re.I) and label.lower() not in seen:
            seen.add(label.lower())
            themes.append(label)
        if len(themes) >= 6:
            break
    return themes


def infer_audience(text: str) -> Audience:
    if re.search(
        r"\b("
        r"picture\s+books?|board\s+books?|early\s+reader|early\s+chapter|"
        r"chapter\s+books?|beginning\s+readers?|learn\s+to\s+read|phonics|"
        r"my\s+weird\s+school|royal\s+diaries|magic\s+tree\s+house|"
        r"ages?\s+[0-9]\s*[-–]\s*[0-9]|grades?\s+[k0-9]"
        r")\b",
        text,
        re.I,
    ):
        return "Middle Grade"
    if re.search(r"\bpicture\s+books?\b|\bboard\s+books?\b|\bages?\s+[0-5]\b", text, re.I):
        return "Middle Grade"
    if re.search(r"\bmiddle\s+grade\b|\bjuvenile\b|\bchildren'?s\b", text, re.I):
        return "Middle Grade"
    if re.search(r"\byoung\s+adult\b|\bya\b", text, re.I):
        return "Young Adult"
    return "Adult"


def infer_pacing(text: str, tropes: list[str]) -> Pacing:
    if re.search(r"\bfast[- ]paced\b|\baction\b|\bthriller\b", text, re.I):
        return "fast-paced"
    if re.search(r"\bslow[- ]burn\b|\bliterary\b|\bintrospective\b", text, re.I):
        return "slow-burn"
    if "psychological-thriller" in tropes or "literary-fiction" in tropes:
        return "slow-burn"
    if "murder-mystery" in tropes or "heist" in tropes:
        return "fast-paced"
    return "moderate"


def infer_complexity(text: str, audience: Audience) -> Complexity:
    if audience == "Middle Grade":
        return "Light"
    if re.search(r"\bliterary\b|\bphilosophical\b|\bdense\b|\bexperimental\b", text, re.I):
        return "Dense"
    if re.search(r"\blight\b|\bhumor\b|\bcozy\b", text, re.I):
        return "Light"
    return "Moderate"


def infer_intensity(text: str) -> Intensity:
    if re.search(r"\bgritty\b|\bviolent\b|\bdark\b|\bgraphic\b", text, re.I):
        return "Gritty"
    if re.search(r"\bclean\b|\blighthearted\b|\bwholesome\b", text, re.I):
        return "Clean"
    return "Moderate"


def build_pitch_from_row(row: dict[str, Any], tropes: list[str], themes: list[str]) -> str:
    from app.catalog_text_hygiene import description_coherent_with_title, is_junk_catalog_text

    title = (row.get("title") or "Unknown").strip()
    author = (row.get("author") or "Unknown").strip()
    desc = (row.get("description") or "").strip()
    desc = re.sub(r"\[.*?\]\(.*?\)", "", desc)
    desc = re.sub(r"\*+", "", desc).strip()

    use_desc = (
        len(desc) >= 80
        and not is_junk_catalog_text(desc, min_meaningful_len=40)
        and description_coherent_with_title({**row, "description": desc})
    )
    if use_desc:
        sentences = re.split(r"(?<=[.!?])\s+", desc)
        pitch = " ".join(sentences[:2]).strip()
        if len(pitch) >= 40:
            return pitch[:480]

    trope_phrase = ", ".join(tropes[:4]) if tropes else "fiction"
    theme_phrase = ", ".join(themes[:3]) if themes else "character-driven story"
    return (
        f"{title} by {author} — a work featuring {trope_phrase}. "
        f"Themes include {theme_phrase}."
    )[:480]


def rules_enrich_row(row: dict[str, Any]) -> dict[str, Any]:
    """Apply rules enrichment; overwrites enrichment_* fields."""
    text = _combined_catalog_text(row)
    tropes = infer_tropes_from_text(text)
    if not tropes:
        tropes = _filter_tropes(["literary-fiction"])

    themes = infer_themes_from_text(text)
    if not themes:
        raw_subjects = (row.get("subjects") or row.get("genres") or "").split(",")
        themes = [s.strip()[:50] for s in raw_subjects[:4] if s.strip() and len(s.strip()) > 2]

    audience = infer_audience(text)
    if is_juvenile_title_row(row):
        audience = "Middle Grade"
    pacing = infer_pacing(text, tropes)
    complexity = infer_complexity(text, audience)
    intensity = infer_intensity(text)
    pitch = build_pitch_from_row(row, tropes, themes)

    enrichment = BookEnrichment(
        target_audience=audience,
        structural_complexity=complexity,
        content_intensity=intensity,
        pacing=pacing,
        tropes=tropes,
        themes=themes[:8],
        llm_pitch_snippet=pitch,
    )
    base = dict(row)
    franchise_key = infer_franchise_key(text, base.get("title") or "")
    base["franchise_key"] = franchise_key
    base["work_origin"] = infer_work_origin(text, base.get("title") or "", franchise_key)
    out = apply_enrichment_to_row(base, enrichment)
    out["enrichment_source"] = ENRICHMENT_SOURCE
    out["enrichment_version"] = ENRICHMENT_VERSION
    out["enrichment_tier"] = enrichment_tier(out.get("description"))
    out["search_text_blob"] = build_search_text_blob(out, enrichment)
    out["embed_text"] = build_embed_text(out, enrichment)
    return out


def needs_rules_reenrich(row: dict[str, Any]) -> bool:
    """True when row should get a rules enrichment pass."""
    tier = (row.get("enrichment_tier") or "").upper()
    version = row.get("enrichment_version") or ""
    tropes = row.get("tropes") or []
    if isinstance(tropes, str):
        tropes = [t.strip() for t in tropes.split(",") if t.strip()]

    if version == ENRICHMENT_VERSION and row.get("work_origin") and tropes:
        return False

    if version != ENRICHMENT_VERSION and tier in ("B", "C", ""):
        return True
    if tier in ("B", "C") or not tier:
        return True
    if not tropes:
        return True
    if tier == "B" and len(tropes) < 2:
        return True
    return False
