"""M1.91 Phase A — shared capture provenance contract.

Writers (photo / paste / whisper / later URL·CSV) should normalize through this
module so Reading Memory stores the same keys everywhere.

Contract (locked):
- ``source_person`` optional; ``null`` means self/unknown — never fake ``"myself"``.
- ``source_label`` for BookTok / Lex / bookstore / podcast, etc.
- Same book + new recommender → append another event (callers); this module only
  shapes one provenance payload + human note string.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

SourceType = Literal[
    "photo",
    "screenshot",
    "paste",
    "whisper",
    "url",
    "csv",
    "chat",
]

SOURCE_TYPES: frozenset[str] = frozenset(
    {
        "photo",
        "screenshot",
        "paste",
        "whisper",
        "url",
        "csv",
        "chat",
    }
)

# Tokens that mean "the user themselves" — collapse to null person.
_SELF_PERSON_TOKENS = frozenset(
    {
        "myself",
        "me",
        "self",
        "i",
        "user",
        "the user",
    }
)

_META_SOURCE_TYPE = "source_type"
_META_SOURCE_PERSON = "source_person"
_META_SOURCE_LABEL = "source_label"


@dataclass(frozen=True)
class Provenance:
    """One capture attribution (single source / moment)."""

    source_type: str
    source_person: str | None = None
    source_label: str | None = None
    reason: str | None = None

    def __post_init__(self) -> None:
        if self.source_type not in SOURCE_TYPES:
            raise ValueError(f"invalid source_type: {self.source_type!r}")


def normalize_source_type(raw: str | None, *, default: str = "chat") -> str:
    """Lowercase/strip; unknown values fall back to ``default`` if in SOURCE_TYPES."""
    s = (raw or "").strip().casefold()
    if s in SOURCE_TYPES:
        return s
    if default in SOURCE_TYPES:
        return default
    return "chat"


def normalize_source_person(raw: str | None) -> str | None:
    """Return a display person name, or None for self/unknown.

    ``\"myself\"`` / ``\"me\"`` / empty → None (PP16).
    """
    if raw is None:
        return None
    s = " ".join(str(raw).split()).strip()
    if not s:
        return None
    if s.casefold() in _SELF_PERSON_TOKENS:
        return None
    return s


def normalize_source_label(raw: str | None) -> str | None:
    if raw is None:
        return None
    s = " ".join(str(raw).split()).strip()
    return s or None


def normalize_reason(raw: str | None) -> str | None:
    if raw is None:
        return None
    s = " ".join(str(raw).split()).strip()
    return s or None


def build_provenance(
    *,
    source_type: str,
    source_person: str | None = None,
    source_label: str | None = None,
    reason: str | None = None,
) -> Provenance:
    """Normalize fields into a validated :class:`Provenance`."""
    st = normalize_source_type(source_type)
    return Provenance(
        source_type=st,
        source_person=normalize_source_person(source_person),
        source_label=normalize_source_label(source_label),
        reason=normalize_reason(reason),
    )


def provenance_from_paste(
    *,
    recommender: str | None = None,
    provenance_source: str | None = None,
    note: str | None = None,
) -> Provenance:
    """Map paste-import parser fields onto the shared contract."""
    return build_provenance(
        source_type="paste",
        source_person=recommender,
        source_label=provenance_source,
        reason=note,
    )


def provenance_from_whisper(
    *,
    sender_name: str | None,
    sender_note: str | None = None,
) -> Provenance:
    """Map whisper redeem fields onto the shared contract."""
    return build_provenance(
        source_type="whisper",
        source_person=sender_name,
        source_label=None,
        reason=sender_note,
    )


def provenance_from_photo(
    *,
    is_screenshot: bool = False,
    source_person: str | None = None,
    source_label: str | None = None,
    reason: str | None = None,
) -> Provenance:
    """Map photo / screenshot ingest onto the shared contract."""
    return build_provenance(
        source_type="screenshot" if is_screenshot else "photo",
        source_person=source_person,
        source_label=source_label,
        reason=reason,
    )


def format_reason_note(prov: Provenance) -> str | None:
    """Human-readable note for ``want_note`` / ``read_note`` / event_text.

    Matches existing paste style: ``Recommended by X — via Y — reason``.
    Self-discovery (no person) may be only label + reason, e.g. ``via BookTok``.
    """
    parts: list[str] = []
    if prov.source_person:
        parts.append(f"Recommended by {prov.source_person}")
    if prov.source_label:
        # Keep "via …" even when person is set (paste already does this).
        label = prov.source_label
        if not label.casefold().startswith("via "):
            parts.append(f"via {label}")
        else:
            parts.append(label)
    if prov.reason:
        parts.append(prov.reason)
    if not parts:
        return None
    return " — ".join(parts)


def provenance_event_metadata(
    prov: Provenance,
    *,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Structured keys for ``reading_events.metadata_json``.

    Always includes ``source_type``. Person/label omitted when null so queries
    can treat missing as self/unknown.
    """
    meta: dict[str, Any] = {_META_SOURCE_TYPE: prov.source_type}
    if prov.source_person:
        meta[_META_SOURCE_PERSON] = prov.source_person
    if prov.source_label:
        meta[_META_SOURCE_LABEL] = prov.source_label
    if extra:
        for k, v in extra.items():
            if v is not None:
                meta[k] = v
    return meta


def merge_reason_notes(
    existing: str | None,
    incoming: str | None,
    *,
    append: bool = True,
) -> str | None:
    """Combine notes when a second source hits the same book.

    With ``append=True`` (default), keep prior text and add the new line if it
    is not already contained — never silent overwrite. Callers that want only
    the latest reason can pass ``append=False``.
    """
    old = normalize_reason(existing)
    new = normalize_reason(incoming)
    if not old:
        return new
    if not new:
        return old
    if not append:
        return new
    if new.casefold() in old.casefold():
        return old
    return f"{old}\n{new}"


def has_attribution(prov: Provenance) -> bool:
    """True when there is any person, label, or reason to persist."""
    return bool(prov.source_person or prov.source_label or prov.reason)
