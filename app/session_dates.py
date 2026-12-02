"""Shared finish/start date contract for ingest (M1.71.3 slice A).

All paste / chat / photo / CSV writers should call ``resolve_finished_at``
and write the same ISO on ``read_list.finished_at`` and the matching event
``created_at``, plus ``date_source`` in event metadata.

TBR rows never get a fake finish date — only ``added_at``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Literal

DateSource = Literal["parsed", "batch_default", "csv", "logged_at_fallback"]

DATE_SOURCE_PARSED: DateSource = "parsed"
DATE_SOURCE_BATCH_DEFAULT: DateSource = "batch_default"
DATE_SOURCE_CSV: DateSource = "csv"
DATE_SOURCE_LOGGED_AT_FALLBACK: DateSource = "logged_at_fallback"

_MONTHS = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sept": 9,
    "sep": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}

_MONTH_ALT = "|".join(sorted(_MONTHS, key=len, reverse=True))

# Explicit finish/start cues so we don't steal years from ISBNs / page counts.
_DATE_PREFIX = r"(?:finished|read|started|date(?:\s+read)?|in|on)\s+"

_ISO_FULL = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
_ISO_MONTH = re.compile(r"\b(\d{4})-(\d{1,2})\b")
_US_DATE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{2,4})\b")
_MONTH_YEAR = re.compile(
    rf"\b({_MONTH_ALT})\s+(\d{{4}})\b",
    re.I,
)
_DAY_MONTH_YEAR = re.compile(
    rf"\b(\d{{1,2}})\s+({_MONTH_ALT})\s+(\d{{4}})\b",
    re.I,
)
_YEAR_ONLY = re.compile(
    rf"(?:{_DATE_PREFIX}|[—(]\s*|,\s*)(\d{{4}})(?:\s*[)—]|$)",
    re.I,
)
_BARE_YEAR = re.compile(r"\b(19\d{2}|20\d{2})\b")


@dataclass(frozen=True)
class SessionDate:
    """Resolved session timestamp + how we know it."""

    iso: str
    date_source: DateSource
    parsed_raw: str | None = None
    precision: Literal["day", "month", "year"] | None = None


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _iso(year: int, month: int = 1, day: int = 1) -> str:
    return datetime(year, month, day, tzinfo=timezone.utc).isoformat()


def _year_ok(year: int, *, now: datetime | None = None) -> bool:
    now = now or datetime.now(timezone.utc)
    return 1900 <= year <= now.year + 1


def parse_session_date(
    text: str,
    *,
    now: datetime | None = None,
) -> SessionDate | None:
    """Best-effort parse of a finish/start date fragment. None if nothing usable."""
    raw = (text or "").strip()
    if not raw:
        return None
    now = now or datetime.now(timezone.utc)

    m = _ISO_FULL.search(raw)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if _year_ok(y, now=now) and 1 <= mo <= 12 and 1 <= d <= 31:
            try:
                return SessionDate(
                    iso=_iso(y, mo, d),
                    date_source=DATE_SOURCE_PARSED,
                    parsed_raw=m.group(0),
                    precision="day",
                )
            except ValueError:
                pass

    m = _DAY_MONTH_YEAR.search(raw)
    if m:
        d, mon, y = int(m.group(1)), _MONTHS[m.group(2).lower()], int(m.group(3))
        if _year_ok(y, now=now) and 1 <= d <= 31:
            try:
                return SessionDate(
                    iso=_iso(y, mon, d),
                    date_source=DATE_SOURCE_PARSED,
                    parsed_raw=m.group(0),
                    precision="day",
                )
            except ValueError:
                pass

    m = _MONTH_YEAR.search(raw)
    if m:
        mon, y = _MONTHS[m.group(1).lower()], int(m.group(2))
        if _year_ok(y, now=now):
            return SessionDate(
                iso=_iso(y, mon, 1),
                date_source=DATE_SOURCE_PARSED,
                parsed_raw=m.group(0),
                precision="month",
            )

    m = _ISO_MONTH.search(raw)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        if _year_ok(y, now=now) and 1 <= mo <= 12:
            return SessionDate(
                iso=_iso(y, mo, 1),
                date_source=DATE_SOURCE_PARSED,
                parsed_raw=m.group(0),
                precision="month",
            )

    m = _US_DATE.search(raw)
    if m:
        a, b, yraw = int(m.group(1)), int(m.group(2)), int(m.group(3))
        y = yraw if yraw >= 100 else (2000 + yraw if yraw < 70 else 1900 + yraw)
        if _year_ok(y, now=now) and 1 <= a <= 12 and 1 <= b <= 31:
            try:
                return SessionDate(
                    iso=_iso(y, a, b),
                    date_source=DATE_SOURCE_PARSED,
                    parsed_raw=m.group(0),
                    precision="day",
                )
            except ValueError:
                pass

    m = _YEAR_ONLY.search(raw)
    if m:
        y = int(m.group(1))
        if _year_ok(y, now=now):
            return SessionDate(
                iso=_iso(y, 1, 1),
                date_source=DATE_SOURCE_PARSED,
                parsed_raw=m.group(1),
                precision="year",
            )

    return None


def extract_date_from_line(text: str) -> tuple[str, SessionDate | None]:
    """Strip a parsed date from a title/note line. Returns (remainder, date)."""
    session = parse_session_date(text)
    if session is None or not session.parsed_raw:
        return (text or "").strip(), None
    remainder = (text or "").replace(session.parsed_raw, " ", 1)
    remainder = re.sub(
        r"\s*[—–\-–]\s*(?:finished|read|started|date(?:\s+read)?)\s*$",
        "",
        remainder,
        flags=re.I,
    )
    remainder = re.sub(
        r"\s*\((?:finished|read|started)?\s*\)\s*$",
        "",
        remainder,
        flags=re.I,
    )
    remainder = re.sub(r"[\s,;:—–\-]+$", "", remainder).strip()
    remainder = re.sub(r"\s{2,}", " ", remainder)
    return remainder, session


def resolve_finished_at(
    *,
    line_text: str | None = None,
    explicit: str | None = None,
    batch_default: str | None = None,
    csv_date: str | None = None,
    now_iso: str | None = None,
    now: datetime | None = None,
) -> SessionDate:
    """Resolve a finish timestamp for a **read** row.

    Priority: explicit ISO/text → CSV cell → per-line parse → batch default → logged-at fallback.
    """
    now = now or datetime.now(timezone.utc)
    fallback_iso = (now_iso or "").strip() or utcnow_iso()

    if (explicit or "").strip():
        parsed = parse_session_date(explicit, now=now)
        if parsed:
            return parsed
        # Already an ISO from a previous resolve.
        if re.match(r"^\d{4}-\d{2}-\d{2}", explicit.strip()):
            return SessionDate(
                iso=explicit.strip(),
                date_source=DATE_SOURCE_PARSED,
                parsed_raw=explicit.strip(),
                precision="day",
            )

    if (csv_date or "").strip():
        parsed = parse_session_date(csv_date, now=now)
        if parsed:
            return SessionDate(
                iso=parsed.iso,
                date_source=DATE_SOURCE_CSV,
                parsed_raw=parsed.parsed_raw,
                precision=parsed.precision,
            )

    if (line_text or "").strip():
        parsed = parse_session_date(line_text, now=now)
        if parsed:
            return parsed

    if (batch_default or "").strip():
        parsed = parse_session_date(batch_default, now=now)
        if parsed:
            return SessionDate(
                iso=parsed.iso,
                date_source=DATE_SOURCE_BATCH_DEFAULT,
                parsed_raw=parsed.parsed_raw,
                precision=parsed.precision,
            )

    return SessionDate(
        iso=fallback_iso,
        date_source=DATE_SOURCE_LOGGED_AT_FALLBACK,
        parsed_raw=None,
        precision=None,
    )


def session_date_metadata(session: SessionDate) -> dict[str, Any]:
    """Keys to merge into ``reading_events.metadata_json``."""
    meta: dict[str, Any] = {
        "date_source": session.date_source,
        "parsed_date": session.date_source != DATE_SOURCE_LOGGED_AT_FALLBACK,
    }
    if session.parsed_raw:
        meta["parsed_raw"] = session.parsed_raw
    if session.precision:
        meta["date_precision"] = session.precision
    return meta
