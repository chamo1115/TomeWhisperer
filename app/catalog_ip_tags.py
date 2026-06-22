"""M1.75f: work_origin and franchise_key inference for catalog rows."""

from __future__ import annotations

import re
from typing import Any, Literal

WorkOrigin = Literal["standalone", "series", "licensed_ip"]

# (substring in title+text, franchise_key slug)
_FRANCHISE_KEY_RULES: tuple[tuple[str, str], ...] = (
    ("star wars", "star_wars"),
    ("lord of the rings", "middle_earth"),
    ("fellowship of the ring", "middle_earth"),
    ("the two towers", "middle_earth"),
    ("return of the king", "middle_earth"),
    ("the hobbit", "middle_earth"),
    ("silmarillion", "middle_earth"),
    ("harry potter", "harry_potter"),
    ("percy jackson", "percy_jackson"),
    ("dune", "dune"),
    ("wheel of time", "wheel_of_time"),
    ("a song of ice and fire", "westeros"),
    ("game of thrones", "westeros"),
    ("marvel", "marvel"),
    ("dc universe", "dc_comics"),
    ("batman", "dc_comics"),
    ("my weird school", "my_weird_school"),
    ("magic tree house", "magic_tree_house"),
    ("royal diaries", "royal_diaries"),
)

_LICENSED_IP_RE = re.compile(
    r"\b("
    r"media\s+tie[- ]in|movie\s+tie[- ]in|tv\s+tie[- ]in|"
    r"star\s+wars|marvel|dc\s+comics|lucasfilm|disney\s+press"
    r")\b",
    re.I,
)

_SERIES_RE = re.compile(
    r"\b("
    r"book\s+\d+|#\d+|volume\s+\d+|vol\.\s*\d+|"
    r"series|saga|trilogy|chronicles|cycle"
    r")\b",
    re.I,
)

_JUVENILE_TITLE_SIGNALS = (
    "what grandmas do best",
    "what grandpas do best",
    "ms. coco is loco",
    "my weird school",
    "royal diaries",
    "magic tree house",
    "llama llama",
    "if you give a mouse",
    "very hungry caterpillar",
    "cat in the hat",
    "gossie and gertie",
    "grumpy monkey",
)


def infer_franchise_key(text: str, title: str = "") -> str | None:
    blob = f"{title} {text}".lower()
    for needle, key in _FRANCHISE_KEY_RULES:
        if needle in blob:
            return key
    return None


def infer_work_origin(text: str, title: str = "", franchise_key: str | None = None) -> WorkOrigin:
    blob = f"{title} {text}".lower()
    key = franchise_key or infer_franchise_key(blob, "")
    if _LICENSED_IP_RE.search(blob):
        return "licensed_ip"
    if key in ("star_wars", "marvel", "dc_comics"):
        return "licensed_ip"
    if _SERIES_RE.search(blob) or key:
        return "series"
    return "standalone"


def apply_ip_tags_to_row(row: dict[str, Any]) -> dict[str, Any]:
    """Set work_origin and franchise_key without overwriting LLM enrichment."""
    out = dict(row)
    text = " ".join(
        filter(
            None,
            [
                out.get("title"),
                out.get("author"),
                out.get("description"),
                out.get("subjects"),
                out.get("genres"),
            ],
        )
    )
    title = out.get("title") or ""
    franchise_key = infer_franchise_key(text, title)
    out["franchise_key"] = franchise_key
    out["work_origin"] = infer_work_origin(text, title, franchise_key)
    return out


def refresh_search_blob_ip(row: dict[str, Any]) -> dict[str, Any]:
    """Append IP tags to search_text_blob when missing (tier A rows)."""
    out = dict(row)
    blob = (out.get("search_text_blob") or "").strip()
    extras: list[str] = []
    origin = out.get("work_origin")
    if origin:
        extras.append(str(origin))
    franchise = (out.get("franchise_key") or "").replace("_", " ")
    if franchise:
        extras.append(franchise)
    for extra in extras:
        if extra.lower() not in blob.lower():
            blob = f"{blob} {extra}".strip()
    out["search_text_blob"] = blob
    return out


def is_juvenile_title_row(row: dict[str, Any]) -> bool:
    """Title/subject heuristics for early-reader rows that slip through OL tags."""
    title = (row.get("title") or "").lower()
    if any(sig in title for sig in _JUVENILE_TITLE_SIGNALS):
        return True
    text = " ".join(
        filter(
            None,
            [
                row.get("title"),
                row.get("description"),
                row.get("subjects"),
                row.get("genres"),
            ],
        )
    ).lower()
    if re.search(
        r"\b(picture\s+books?|early\s+reader|early\s+chapter|beginning\s+readers?)\b",
        text,
        re.I,
    ):
        return True
    return False
