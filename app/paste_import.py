"""Universal messy paste import parser (M1.68 Phase 6).

Optimize for how humans actually write — not perfect CSVs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from app.book_match import parse_title_author
from app.title_list_parse import clean_title_fragment, split_title_segments

MAX_IMPORT_TITLES = 50

Status = Literal["read", "want", "reading"]

_BULLET_PREFIX_RE = re.compile(r"^[\-\*•]\s+")
_NUMBERED_PREFIX_RE = re.compile(r"^(?:\d{1,2}[\.\)\:]|\d{2})\s+")
_CHECKLIST_PREFIX_RE = re.compile(
    r"^(?:"
    r"[\-\*•]\s*(?:\[[ xX]\]|☐|☑|✓|✔)\s+|"
    r"\[[ xX]\]\s+|"
    r"[☐☑✓✔]\s+"
    r")+"
)
_CHECKED_ITEM_RE = re.compile(r"\[[xX]\]")
_UNCHECKED_ITEM_RE = re.compile(r"\[\s\]")

_QUOTE_WRAP_RE = re.compile(r'^["\'](.+)["\']$')

_WANT_IMPORT_PREFIX_RE = re.compile(
    r"^(?:to[- ]?read|want(?:\s+to\s+read)?|want(?:ed)?|wants?|wishlist)\s*:\s*",
    re.I,
)

_READ_LIST_HEADER_RE = re.compile(
    r"^(?:"
    r"books?\s+i(?:'|')?ve\s+read|"
    r"books?\s+i(?:'|')?ve\s+finished|"
    r"books?\s+i\s+finished|"
    r"books?\s+i\s+loved|"
    r"my\s+reads?|"
    r"reading\s+history|"
    r"read\s*list|"
    r"read|"
    r"have\s+read|"
    r"finished(?:\s+books?)?|"
    r"completed(?:\s+books?)?|"
    r"recently\s+finished|"
    r"books?\s+i(?:'|')?ve\s+read\s+recently"
    r")\s*:?\s*$",
    re.I,
)

_WANT_HEADER_RE = re.compile(
    r"^(?:"
    r"want(?:\s+to\s+read|\s+list|\s+books)?|"
    r"wants?\s*(?:list|to\s+read)?|"
    r"to[- ]?read(?:\s+list)?|"
    r"tbr|"
    r"wishlist|"
    r"books?\s+i\s+want\s+to\s+read|"
    r"books?\s+to\s+read|"
    r"next\s+up|"
    r"up\s+next|"
    r"where\s+to\s+get\s+next|"
    r"next|"
    r"reading\s+queue|"
    r"queue|"
    r"want|"
    r"need\s+to\s+(?:get\s+to|read)"
    r")\s*:?\s*$",
    re.I,
)

_READING_HEADER_RE = re.compile(
    r"^(?:"
    r"currently\s+reading|"
    r"reading\s+now|"
    r"in\s+progress|"
    r"^reading\s*$"
    r")\s*:?\s*$",
    re.I,
)

_MAYBE_HEADER_RE = re.compile(r"^maybe\s*:?\s*$", re.I)

_PROSE_INTRO_RE = re.compile(
    r"^(?:"
    r"books?\s+i(?:'|')?ve\s+(?:read|finished)(?:\s+recently|\s+this\s+year)?|"
    r"here(?:'s| are)\s+(?:some\s+)?books?\s+i(?:'|')?ve\s+finished(?:\s+this\s+year)?|"
    r"these\s+are\s+some\s+books?\s+i\s+loved|"
    r"here(?:'s| is)\s+everything\s+i\s+can\s+remember(?:\s+reading)?(?:\s+over\s+the\s+past\s+year)?|"
    r"lol\s+here(?:'s| is)\s+everything(?:\s+i\s+can\s+remember)?|"
    r"here(?:'s| is)\s+my\s+list"
    r")\s*\.?:?\s*$",
    re.I,
)

_INLINE_READ_INTRO_RE = re.compile(
    r"^(?:books?\s+i(?:'|')?ve\s+(?:read|finished)(?:\s+recently)?|"
    r"here(?:'s| are)\s+(?:some\s+)?books?\s+i(?:'|')?ve\s+finished)\s*:\s*",
    re.I,
)

_NOISE_LINE_RE = re.compile(
    r"^(?:"
    r"i\s+don'?t\s+really\s+remember|"
    r"can'?t\s+remember(?:\s+much)?|"
    r"not\s+sure\s+what|"
    r"^not\s+sure\s*$|"
    r"^books\s*$"
    r")\s*\.?!?\s*$",
    re.I,
)

_MAYBE_TITLE_RE = re.compile(r"^maybe\s*:?\s*(.+?)\??\s*$", re.I)

_STAR_LINE_RE = re.compile(r"[★☆]")
_FRACTION_RATING_RE = re.compile(r"\((\d)\s*/\s*5\)")
_INLINE_STAR_RE = re.compile(r"([★☆]+)")

_WANT_IMPORT_INTRO_RE = re.compile(
    r"^(?:"
    r"(?:please\s+)?(?:add|save|put)\b.+\b(?:to|on|into)\s+(?:my\s+)?(?:"
    r"want(?:\s+list|\s+to\s+read)?|tbr|wishlist|to[\s-]?read\s+list"
    r")\b|"
    r"(?:here(?:'s| is| are)|below|following)\b.+\b(?:want|to[\s-]?read|tbr)\b|"
    r"add\s+(?:the\s+)?(?:below|following)\b"
    r")\s*:?\s*$",
    re.I,
)

_READ_IMPORT_INTRO_RE = re.compile(
    r"^(?:"
    r"(?:please\s+)?(?:add|log)\b.+\b(?:to|on|into)\s+(?:my\s+)?(?:"
    r"read\s+list|reads?|finished(?:\s+books?)?|have\s+read"
    r")\b|"
    r"(?:here(?:'s| is| are)|below|following)\b.+\b(?:read|finished|have\s+read)\b"
    r")\s*:?\s*$",
    re.I,
)

_IMPORT_EXCLUDE_RE = re.compile(
    r"\b(?:"
    r"recommend|suggest|discuss|tell me more|what should i read|what can i read|"
    r"read next|help me find|where can i get|find book|"
    r"remove|delete|finished reading|just finished|i finished|i read|i've read|"
    r"make a case|why do you think(?:\s+i(?:'ll| will)?\s+like)?|persuade me|"
    r"from my reading history|why will i like|why would i like"
    r")\b",
    re.I,
)

_GREETING_RE = re.compile(
    r"^(?:/start(?:@\w+)?|start|hi|hello|hey|howdy|yo|sup)[!.?\s]*$",
    re.I,
)

_MIXED_SENTENCE_PATTERNS: list[
    tuple[re.Pattern[str], Status, int | None, bool]
] = [
    (re.compile(r"^(?:i\s+)?loved\s+(.+?)[\.!]?\s*$", re.I), "read", 5, False),
    (re.compile(r"^(.+?)\s+was\s+(?:also\s+)?(?:absolutely\s+)?(?:incredible|amazing)[\.!]?\s*$", re.I), "read", 5, False),
    (re.compile(r"^(?:pretty\s+good\s+overall\.?\s*)?(.+?)\s*$", re.I), "read", None, False),  # handled below
    (
        re.compile(
            r"^(?:didn'?t|did not)\s+(?:really\s+)?(?:enjoy|like|love|finish)\s+(.+?)[\.!]?\s*$",
            re.I,
        ),
        "read",
        2,
        False,
    ),
    (re.compile(r"^hated\s+(.+?)[\.!]?\s*$", re.I), "read", 2, False),
    (re.compile(r"^(.+?)\s+\(dnf[^)]*\)\s*$", re.I), "read", 2, False),
    (re.compile(r"^dnf\s+(.+?)[\.!]?\s*$", re.I), "read", 2, False),
    (re.compile(r"^didn'?t\s+finish\s+(.+?)[\.!]?\s*$", re.I), "read", 2, False),
    (
        re.compile(
            r"^(?:need\s+to\s+read|want\s+to\s+read|should\s+read|must\s+read|"
            r"need\s+to\s+get\s+to)\s+(.+?)[\.!]?\s*$",
            re.I,
        ),
        "want",
        None,
        False,
    ),
    (
        re.compile(
            r"^(.+?)\s+because\s+(\w+)\s+recommended(?:\s+it)?[\.!]?\s*$",
            re.I,
        ),
        "want",
        None,
        False,
    ),
    (
        re.compile(
            r"^(?:also\s+)?(\w+)\s+keeps?\s+telling\s+me\s+to\s+read\s+(.+?)[\.!]?\s*$",
            re.I,
        ),
        "want",
        None,
        False,
    ),
    (
        re.compile(
            r"^bought\s+(.+?)\s+after\s+hearing\s+(.+?)\s+mention\s+it[\.!]?\s*$",
            re.I,
        ),
        "read",
        None,
        False,
    ),
]

_PAREN_STATUS_HINTS: list[tuple[re.Pattern[str], Status, int | None]] = [
    (re.compile(r"\b(?:loved|amazing|incredible|favorite|favourite)\b", re.I), "read", 5),
    (re.compile(r"\b(?:meh|didn'?t love|did not love|boring)\b", re.I), "read", 2),
    (re.compile(r"\b(?:dnf|didn'?t finish|abandoned)\b", re.I), "read", 2),
    (re.compile(r"\b(?:pretty good|enjoyed|liked)\b", re.I), "read", 4),
    (re.compile(r"\b(?:need to read|want to read|tbr)\b", re.I), "want", None),
]


@dataclass
class ImportEntry:
    """One parsed row from a paste import block."""

    fragment: str
    read_note: str | None = None
    want_note: str | None = None
    rating: int | None = None
    status: Status | None = None
    recommender: str | None = None
    provenance_source: str | None = None
    uncertain: bool = False


@dataclass
class CombinedImportResult:
    """Parsed rows from a paste that may contain read + want + reading sections."""

    read_entries: list[ImportEntry]
    want_entries: list[ImportEntry]
    uncertain_entries: list[ImportEntry] = field(default_factory=list)
    truncated: bool = False
    final_section: Status | Literal["maybe"] | None = None

    @property
    def is_combined(self) -> bool:
        return bool(self.read_entries and self.want_entries)

    @property
    def total_entries(self) -> int:
        return len(self.read_entries) + len(self.want_entries)


def rating_from_note_text(text: str) -> int | None:
    """Map Q8 sentiment keywords in note text to rating 5/4/2."""
    if not text or not text.strip():
        return None
    lower = text.lower()
    if re.search(r"\b(?:dnf|didn'?t finish|did not finish|abandoned)\b", lower):
        return 2
    if re.search(r"\b(?:hated|terrible|awful|boring|didn'?t like|did not like)\b", lower):
        return 2
    if re.search(r"\bmeh\b", lower):
        return 2
    if re.search(
        r"\b(?:loved|amazing|incredible|favorite|favourite|absolutely|best book)\b",
        lower,
    ):
        return 5
    if re.search(r"\b(?:pretty good|enjoyed|liked|good overall)\b", lower):
        return 4
    return None


def _parse_star_rating(text: str) -> int | None:
    if not _STAR_LINE_RE.search(text):
        return None
    filled = text.count("★")
    if filled == 0:
        return None
    if filled >= 5:
        return 5
    if filled >= 4:
        return 4
    if filled >= 3:
        return 4
    return 2


def _parse_fraction_rating(text: str) -> int | None:
    m = _FRACTION_RATING_RE.search(text)
    if not m:
        return None
    value = int(m.group(1))
    if value >= 5:
        return 5
    if value >= 4:
        return 4
    if value <= 2:
        return 2
    return 4


def _strip_quotes(text: str) -> str:
    text = text.strip()
    m = _QUOTE_WRAP_RE.match(text)
    if m:
        return m.group(1).strip()
    return text


def _strip_checklist_and_bullets(line: str) -> str:
    line = line.strip()
    prev = None
    while line != prev:
        prev = line
        line = _BULLET_PREFIX_RE.sub("", line)
        line = _NUMBERED_PREFIX_RE.sub("", line)
        line = _CHECKLIST_PREFIX_RE.sub("", line).strip()
    return line.strip()


def _is_want_import_intro(line: str) -> bool:
    stripped = _strip_checklist_and_bullets(line).strip().rstrip(":.")
    if not stripped:
        return False
    if _WANT_IMPORT_INTRO_RE.match(stripped):
        return True
    lower = stripped.lower()
    if re.search(r"\b(?:add|save|put)\b", lower) and re.search(
        r"\b(?:want\s+list|want\s+to\s+read|tbr|wishlist)\b", lower
    ):
        return True
    return False


def _is_read_import_intro(line: str) -> bool:
    stripped = _strip_checklist_and_bullets(line).strip().rstrip(":.")
    if not stripped:
        return False
    return bool(_READ_IMPORT_INTRO_RE.match(stripped))


def _section_header_kind(line: str) -> Status | Literal["maybe"] | None:
    if _is_want_import_intro(line):
        return "want"
    if _is_read_import_intro(line):
        return "read"
    stripped = _strip_checklist_and_bullets(line).strip()
    if not stripped:
        return None
    if _READ_LIST_HEADER_RE.match(stripped) or _PROSE_INTRO_RE.match(stripped):
        return "read"
    if _READING_HEADER_RE.match(stripped):
        return "reading"
    if _WANT_HEADER_RE.match(stripped):
        return "want"
    if _MAYBE_HEADER_RE.match(stripped):
        return "maybe"
    lower = stripped.lower().rstrip(":")
    if lower in {"read", "finished", "have read"}:
        return "read"
    if lower in {"want", "to read", "tbr", "next"}:
        return "want"
    if lower in {"currently reading", "reading now", "reading"}:
        return "reading"
    if lower == "maybe":
        return "maybe"
    return None


def _is_import_section_header(line: str) -> bool:
    return _section_header_kind(line) is not None


def _strip_want_inline_prefix(line: str) -> str:
    return _WANT_IMPORT_PREFIX_RE.sub("", line, count=1).strip()


def _checkbox_line_target(line: str) -> Status | None:
    if _CHECKED_ITEM_RE.search(line):
        return "read"
    if _UNCHECKED_ITEM_RE.search(line):
        return "want"
    return None


def _is_noise_line(line: str) -> bool:
    stripped = _strip_checklist_and_bullets(line).strip()
    if not stripped:
        return True
    if _NOISE_LINE_RE.match(stripped):
        return True
    if _is_import_section_header(line):
        return False
    if _PROSE_INTRO_RE.match(stripped):
        return True
    return False


def _looks_like_prose_intro(line: str) -> bool:
    stripped = _strip_checklist_and_bullets(line).strip().rstrip(".:")
    if not stripped:
        return False
    return bool(_PROSE_INTRO_RE.match(stripped)) or bool(_PROSE_INTRO_RE.match(stripped + ":"))


def _is_star_only_line(line: str) -> bool:
    stripped = line.strip().replace(" ", "")
    if not stripped or not _STAR_LINE_RE.search(stripped):
        return False
    return all(ch in "★☆" for ch in stripped)


def _standalone_sentiment_rating(line: str) -> int | None:
    """Rating-only lines like 'Absolutely amazing.' before the next title."""
    stripped = _strip_checklist_and_bullets(line).strip().rstrip(".!")
    if not stripped:
        return None
    lower = stripped.lower()
    if lower in {
        "absolutely amazing",
        "amazing",
        "incredible",
        "loved it",
        "pretty good overall",
        "pretty good",
        "good overall",
    }:
        return 5 if "good" not in lower else 4
    if len(stripped.split()) <= 5:
        rating = rating_from_note_text(stripped)
        if rating is not None and _build_fragment(stripped) is None:
            return rating
    return None


def _format_provenance_note(entry: ImportEntry, *, for_want: bool) -> str | None:
    """Human note for list storage.

    Prefer the user's/parser free-text note unchanged so discuss can quote it
    exactly. Structured person/label still travel in metadata via writers.
    Only synthesize ``Recommended by… / via…`` when there is no free-text note.
    """
    from app.provenance import format_reason_note, provenance_from_paste

    base = entry.want_note if for_want else entry.read_note
    if base and str(base).strip():
        return str(base).strip()
    return format_reason_note(
        provenance_from_paste(
            recommender=entry.recommender,
            provenance_source=entry.provenance_source,
            note=None,
        )
    )


def import_entries_to_dicts(
    entries: list[ImportEntry],
    *,
    for_want: bool = False,
) -> list[dict[str, str | int | None]]:
    rows: list[dict[str, str | int | None]] = []
    for entry in entries:
        note = _format_provenance_note(entry, for_want=for_want)
        rows.append(
            {
                "fragment": entry.fragment,
                "read_note": note if not for_want else None,
                "want_note": note if for_want else None,
                "rating": entry.rating,
                "recommender": entry.recommender,
                "provenance_source": entry.provenance_source,
            }
        )
    return rows


def _split_line_title_and_note(line: str) -> tuple[str, str | None, int | None, Status | None]:
    """Split a line into title, note, optional rating, optional status hint."""
    line = _strip_checklist_and_bullets(line)
    line = _strip_quotes(line)
    if not line:
        return "", None, None, None

    inline_rating = _parse_fraction_rating(line) or _parse_star_rating(line)
    line = _FRACTION_RATING_RE.sub("", line).strip()
    line = _INLINE_STAR_RE.sub("", line).strip(" -–—")

    if re.search(r"\s[—–]\s", line):
        head, tail = re.split(r"\s[—–]\s", line, maxsplit=1)
        note = tail.strip() if tail and len(tail.strip()) >= 2 else None
        rating = inline_rating or (rating_from_note_text(note) if note else None)
        return head.strip(), note, rating, None

    m = re.match(r"^(.+?)\s+-\s+(.+)$", line)
    if m and len(m.group(2).strip()) >= 2:
        head = m.group(1).strip()
        tail = m.group(2).strip()
        # "Title by Author - note" — author before the dash, note after.
        if re.search(r"\sby\s", head, re.I):
            note = tail
            rating = inline_rating or rating_from_note_text(note)
            return head, note, rating, None
        # "Title - note" (no author) — note may mention "by Someone" inside.
        note = tail
        rating = inline_rating or rating_from_note_text(note)
        return head, note, rating, None

    m = re.match(r"^(.+?\sby\s+.+?)\s+-\s+(.+)$", line, re.I)
    if m and len(m.group(2).strip()) >= 2:
        note = m.group(2).strip()
        rating = inline_rating or rating_from_note_text(note)
        return m.group(1).strip(), note, rating, None

    m = re.match(r"^(.+?)\s+\(([^)]+)\)\s*$", line)
    if m:
        title = m.group(1).strip()
        paren = m.group(2).strip()
        status_hint: Status | None = None
        rating = inline_rating or rating_from_note_text(paren)
        for pat, hint_status, hint_rating in _PAREN_STATUS_HINTS:
            if pat.search(paren):
                status_hint = hint_status
                if hint_rating is not None:
                    rating = hint_rating
                break
        note = paren if len(paren.strip()) >= 2 else None
        if status_hint == "want":
            return title, note, rating, "want"
        return title, note, rating, status_hint

    m = re.match(r"^(.+?)\s*:\s+(.+)$", line)
    if m and len(m.group(2).strip()) >= 4 and not re.search(r"\sby\s", m.group(1), re.I):
        title = m.group(1).strip()
        note = m.group(2).strip()
        rating = inline_rating or rating_from_note_text(note)
        return title, note, rating, None

    rating = inline_rating or rating_from_note_text(line)
    return line, None, rating, None


def _normalize_title_casing(title: str) -> str:
    """Title-case all-lowercase paste fragments (e.g. hyperion → Hyperion)."""
    letters = [c for c in title if c.isalpha()]
    if not letters or any(c.isupper() for c in letters):
        return title
    return title.title()


def _build_fragment(title_part: str) -> str | None:
    from app.title_list_parse import clean_title_fragment as _clean

    title_part = _strip_quotes(title_part.strip())
    if not title_part:
        return None
    title, author = parse_title_author(title_part)
    cleaned = _clean(title or title_part)
    if not cleaned:
        return None
    cleaned = _normalize_title_casing(cleaned)
    if author and re.search(r"\sby\s", title_part, re.I):
        return f"{cleaned} by {author}"
    return cleaned


def _entry_from_title_parts(
    title_part: str,
    *,
    note: str | None = None,
    rating: int | None = None,
    status: Status | None = None,
    recommender: str | None = None,
    provenance_source: str | None = None,
    uncertain: bool = False,
    for_want: bool = False,
) -> ImportEntry | None:
    fragment = _build_fragment(title_part)
    if not fragment:
        return None
    final_rating = rating
    if final_rating is None and note:
        final_rating = rating_from_note_text(note)
    return ImportEntry(
        fragment=fragment,
        read_note=note if not for_want else None,
        want_note=note if for_want else None,
        rating=final_rating,
        status=status,
        recommender=recommender,
        provenance_source=provenance_source,
        uncertain=uncertain,
    )


def _mixed_sentence_sentiment_note(
    pattern: re.Pattern[str],
    match: re.Match[str],
    line: str,
) -> str | None:
    """Extract a short read_note from prose sentiment patterns."""
    key = pattern.pattern
    if key.startswith("^(?:i\\s+)?loved"):
        return "loved it"
    if "didn" in key and "enjoy" in key:
        return "didn't enjoy"
    if "incredible|amazing" in key:
        word = match.group(2).lower() if match.lastindex and match.lastindex >= 2 else "amazing"
        if re.search(r"\balso\b", line, re.I):
            return f"also {word}"
        if re.search(r"\babsolutely\b", line, re.I):
            return f"absolutely {word}"
        return word
    if key.startswith("^hated"):
        return "hated it"
    if key.startswith("^dnf\\s"):
        return "dnf"
    if "didn\\'?t\\s+finish" in key:
        return "didn't finish"
    return None


def _parse_mixed_sentence(line: str) -> ImportEntry | None:
    stripped = _strip_checklist_and_bullets(line).strip()
    if not stripped or _is_noise_line(stripped):
        return None

    m = re.match(
        r"^(.+?)\s+because\s+(\w+)\s+recommended(?:\s+it)?[\.!]?\s*$",
        stripped,
        re.I,
    )
    if m:
        title_part = m.group(1).strip()
        recommender = m.group(2).strip().title()
        return _entry_from_title_parts(
            title_part,
            note=f"{recommender} recommended it",
            status="want",
            recommender=recommender,
            for_want=True,
        )

    m = re.match(
        r"^(?:also\s+)?(\w+)\s+keeps?\s+telling\s+me\s+to\s+read\s+(.+?)[\.!]?\s*$",
        stripped,
        re.I,
    )
    if m:
        recommender = m.group(1).strip().title()
        title_part = m.group(2).strip()
        return _entry_from_title_parts(
            title_part,
            note=f"{recommender} keeps telling me to read",
            status="want",
            recommender=recommender,
            for_want=True,
        )

    m = re.match(
        r"^bought\s+(.+?)\s+after\s+hearing\s+(.+?)\s+mention\s+it[\.!]?\s*$",
        stripped,
        re.I,
    )
    if m:
        title_part = m.group(1).strip()
        source = m.group(2).strip()
        # Keep the user's sentence intact for quote-faithful memory.
        return _entry_from_title_parts(
            title_part,
            note=stripped.rstrip(".!"),
            provenance_source=source,
            status="read",
        )

    for pattern, status, rating, _ in _MIXED_SENTENCE_PATTERNS:
        m = pattern.match(stripped)
        if not m:
            continue
        if pattern.pattern.startswith("^(?:pretty"):
            continue
        title_part = m.group(1).strip()
        note = _mixed_sentence_sentiment_note(pattern, m, stripped) if rating is not None else None
        return _entry_from_title_parts(
            title_part,
            note=note,
            rating=rating,
            status=status,
            for_want=status == "want",
        )

    m = re.match(r"^pretty\s+good\s+overall\.?\s*(.+?)\s*$", stripped, re.I)
    if m:
        return _entry_from_title_parts(
            m.group(1).strip(),
            note="pretty good overall",
            rating=4,
            status="read",
        )

    m = re.match(r"^absolutely\s+amazing\.?\s*(.+?)\s*$", stripped, re.I)
    if m:
        return _entry_from_title_parts(
            m.group(1).strip(),
            note="absolutely amazing",
            rating=5,
            status="read",
        )

    return None


def _entry_from_import_line(
    line: str,
    *,
    default_status: Status | None = None,
    force_uncertain: bool = False,
) -> ImportEntry | None:
    if _is_import_section_header(line) or _is_noise_line(line) or _looks_like_prose_intro(line):
        return None

    stripped = _strip_checklist_and_bullets(line).strip()
    if not stripped:
        return None

    maybe_m = _MAYBE_TITLE_RE.match(stripped)
    if maybe_m:
        title_part = maybe_m.group(1).strip().rstrip("?")
        entry = _entry_from_title_parts(
            title_part,
            status="want",
            uncertain=True,
            for_want=True,
        )
        return entry

    # Parenthetical notes before mixed-sentence patterns (DNF regex would drop the note).
    if re.search(r"\([^)]+\)", stripped):
        title_part, note, rating, status_hint = _split_line_title_and_note(stripped)
        if title_part:
            status = status_hint or default_status
            for_want = status in ("want", "reading")
            if force_uncertain:
                return _entry_from_title_parts(
                    title_part,
                    note=note,
                    rating=rating,
                    status="want",
                    uncertain=True,
                    for_want=True,
                )
            return _entry_from_title_parts(
                title_part,
                note=note,
                rating=rating,
                status=status,
                for_want=for_want,
            )

    mixed = _parse_mixed_sentence(stripped)
    if mixed:
        if default_status and mixed.status is None:
            mixed.status = default_status
        return mixed

    title_part, note, rating, status_hint = _split_line_title_and_note(stripped)
    if not title_part:
        return None

    status = status_hint or default_status
    for_want = status in ("want", "reading")
    if force_uncertain:
        return _entry_from_title_parts(
            title_part,
            note=note,
            rating=rating,
            status="want",
            uncertain=True,
            for_want=True,
        )
    return _entry_from_title_parts(
        title_part,
        note=note,
        rating=rating,
        status=status,
        for_want=for_want,
    )


def _resolve_target(
    entry: ImportEntry,
    *,
    current_section: Status | Literal["maybe"] | None,
    line: str,
    document_target: Status | None = None,
) -> tuple[Status, bool]:
    """Return (bucket status, uncertain flag)."""
    if entry.uncertain or current_section == "maybe":
        return "want", True

    checkbox = _checkbox_line_target(line)
    if entry.status:
        return entry.status, False
    if checkbox:
        return checkbox, False
    if current_section == "reading":
        return "reading", False
    if current_section == "want":
        return "want", False
    if current_section == "read":
        return "read", False
    if document_target in ("want", "reading"):
        return document_target, False
    if document_target == "read":
        return "read", False
    return "read", False


def _append_entry(
    buckets: dict[str, list[ImportEntry]],
    seen: dict[str, set[str]],
    entry: ImportEntry,
    *,
    target: Status,
    uncertain: bool,
) -> None:
    if uncertain:
        key = entry.fragment.lower()
        if key not in seen["uncertain"]:
            seen["uncertain"].add(key)
            buckets["uncertain"].append(entry)
        return

    bucket = "want" if target in ("want", "reading") else "read"
    key = entry.fragment.lower()
    if key in seen[bucket]:
        return
    seen[bucket].add(key)

    if target == "reading":
        note = entry.want_note or entry.read_note
        reading_note = "currently reading"
        entry.want_note = f"{reading_note} — {note}" if note else reading_note
        entry.read_note = None
        entry.status = "reading"

    buckets[bucket].append(entry)


def _parse_single_line_block(text: str, target: Status) -> list[ImportEntry]:
    body = _INLINE_READ_INTRO_RE.sub("", text.strip(), count=1)
    body = _strip_want_inline_prefix(body)
    entries: list[ImportEntry] = []
    seen: set[str] = set()
    for part in split_title_segments(body):
        entry = _entry_from_import_line(part, default_status=target)
        if not entry:
            continue
        key = entry.fragment.lower()
        if key in seen:
            continue
        seen.add(key)
        entries.append(entry)
    return entries


def parse_combined_import(
    user_msg: str,
    *,
    initial_section: Status | Literal["maybe"] | None = None,
) -> CombinedImportResult:
    """
    Parse a paste block, routing rows to read vs want by section header,
    checkbox, mixed sentences, or per-line status hints.

    initial_section: active shelf from a prior Telegram chunk (split paste).
    """
    text = (user_msg or "").strip()
    if not text:
        return CombinedImportResult([], [], [])

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    if len(lines) == 1 and re.search(r",|;", lines[0]):
        target: Status = "want" if infer_import_target(text) == "want" else "read"
        entries = _parse_single_line_block(lines[0], target)
        truncated = len(entries) > MAX_IMPORT_TITLES
        capped = entries[:MAX_IMPORT_TITLES]
        if target == "want":
            return CombinedImportResult([], capped, [], truncated, final_section="want")
        return CombinedImportResult(capped, [], [], truncated, final_section="read")

    if len(lines) == 1:
        body_line = _strip_want_inline_prefix(lines[0])
        entry = _entry_from_import_line(body_line)
        if not entry:
            return CombinedImportResult([], [], [])
        if entry.uncertain:
            return CombinedImportResult([], [], [entry])
        target = entry.status or initial_section or infer_import_target(text)
        if target in ("want", "reading"):
            return CombinedImportResult([], [entry], [], final_section="want")
        return CombinedImportResult([entry], [], [], final_section="read")

    buckets: dict[str, list[ImportEntry]] = {
        "read": [],
        "want": [],
        "uncertain": [],
    }
    seen: dict[str, set[str]] = {
        "read": set(),
        "want": set(),
        "uncertain": set(),
    }
    current_section: Status | Literal["maybe"] | None = initial_section
    pending_rating_for_next: int | None = None
    last_added: tuple[str, ImportEntry] | None = None
    document_target: Status = infer_import_target(text)

    for line in lines:
        header_kind = _section_header_kind(line)
        if header_kind is not None:
            current_section = header_kind
            continue

        stripped = _strip_checklist_and_bullets(line).strip()
        if _looks_like_prose_intro(line) or _is_want_import_intro(line) or _is_read_import_intro(line):
            if _is_want_import_intro(line):
                current_section = "want"
            elif _is_read_import_intro(line):
                current_section = "read"
            continue

        if _is_star_only_line(stripped):
            star_rating = _parse_star_rating(stripped)
            if star_rating is not None and last_added is not None:
                _bucket, last_entry = last_added
                if last_entry.rating is None:
                    last_entry.rating = star_rating
            continue

        standalone_rating = _standalone_sentiment_rating(line)
        if standalone_rating is not None:
            pending_rating_for_next = standalone_rating
            continue

        entry = _entry_from_import_line(
            line,
            default_status=None if current_section == "maybe" else current_section,
            force_uncertain=current_section == "maybe",
        )
        if not entry:
            continue

        if pending_rating_for_next is not None and entry.rating is None:
            entry.rating = pending_rating_for_next
            pending_rating_for_next = None

        target, uncertain = _resolve_target(
            entry,
            current_section=current_section,
            line=line,
            document_target=document_target,
        )
        _append_entry(buckets, seen, entry, target=target, uncertain=uncertain)
        bucket = "uncertain" if uncertain else ("want" if target in ("want", "reading") else "read")
        last_added = (bucket, entry)

    read_entries = buckets["read"]
    want_entries = buckets["want"]
    uncertain_entries = buckets["uncertain"]

    truncated = False
    if len(read_entries) > MAX_IMPORT_TITLES:
        truncated = True
        read_entries = read_entries[:MAX_IMPORT_TITLES]
    if len(want_entries) > MAX_IMPORT_TITLES:
        truncated = True
        want_entries = want_entries[:MAX_IMPORT_TITLES]

    return CombinedImportResult(
        read_entries,
        want_entries,
        uncertain_entries,
        truncated,
        final_section=current_section,
    )


def _checklist_import_target(user_msg: str) -> Status | None:
    lines = [ln for ln in (user_msg or "").splitlines() if ln.strip()]
    checked = sum(1 for ln in lines if _CHECKED_ITEM_RE.search(ln))
    unchecked = sum(1 for ln in lines if _UNCHECKED_ITEM_RE.search(ln))
    if checked >= 1 and unchecked >= 1:
        return None
    if checked >= 2:
        return "read"
    if unchecked >= 2:
        return "want"
    return None


def infer_import_target(user_msg: str) -> Literal["read", "want"]:
    text = (user_msg or "").strip()
    lower = text.lower()
    first_line = lower.splitlines()[0].strip() if lower else ""
    first_stripped = _strip_checklist_and_bullets(first_line).strip()

    checklist_target = _checklist_import_target(text)
    if checklist_target:
        return checklist_target

    if _READ_LIST_HEADER_RE.match(first_stripped) or _PROSE_INTRO_RE.match(first_stripped):
        return "read"
    if _WANT_HEADER_RE.match(first_stripped) or _READING_HEADER_RE.match(first_stripped):
        return "want"
    if _WANT_IMPORT_PREFIX_RE.match(first_line):
        return "want"
    if re.search(r"\b(?:want list|wishlist|tbr|books to read)\b", first_line):
        return "want"
    if re.search(r"\b(?:currently reading|need to read|need to get to)\b", lower):
        return "want"
    return "read"


def parse_import_entries(user_msg: str) -> tuple[list[ImportEntry], bool]:
    """Parse a paste block into import rows (single-list legacy API)."""
    combined = parse_combined_import(user_msg)
    if combined.read_entries and not combined.want_entries:
        return combined.read_entries, combined.truncated
    if combined.want_entries and not combined.read_entries:
        return combined.want_entries, combined.truncated
    if combined.is_combined:
        target = infer_import_target(user_msg)
        entries = combined.read_entries if target == "read" else combined.want_entries
        return entries, combined.truncated
    return [], combined.truncated


def parse_plain_import_titles(user_msg: str) -> tuple[list[str], bool]:
    entries, truncated = parse_import_entries(user_msg)
    return [e.fragment for e in entries], truncated


def _looks_like_multiline_book_list(text: str) -> bool:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) < 2:
        return False
    signals = 0
    for line in lines:
        if _CHECKLIST_PREFIX_RE.match(line) or re.match(r"^[\-\*•]\s*\[[ xX]\]", line):
            signals += 1
        elif re.search(r"\sby\s", line, re.I):
            signals += 1
        elif _NUMBERED_PREFIX_RE.match(line):
            signals += 1
        elif _section_header_kind(line) is not None:
            signals += 1
    return signals >= 2


def looks_like_paste_chunk_start(text: str) -> bool:
    """True when a lone first chunk is likely the start of a multiline paste."""
    lines = [ln.strip() for ln in (text or "").strip().splitlines() if ln.strip()]
    if not lines:
        return False
    first = lines[0]
    if _section_header_kind(first) is not None:
        return True
    return _looks_like_prose_intro(first)


def looks_like_list_paste_for_routing(text: str) -> bool:
    """True when multiline text is book list import, not a find_book request."""
    msg = (text or "").strip()
    if not msg:
        return False
    if looks_like_import_intro_paste(msg):
        return True
    combined = parse_combined_import(msg)
    if combined.total_entries >= 2:
        return True
    if _looks_like_multiline_book_list(msg):
        return True
    entries, _ = parse_import_entries(msg)
    return len(entries) >= 2


def looks_like_import_intro_paste(user_msg: str) -> bool:
    """
    True when multiline text is book ingestion (paste import), not a list command.

    Catches intros like "Books I've read recently:" that substring-match list phrases.
    """
    text = (user_msg or "").strip()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) < 2:
        return False

    first = lines[0]
    if _looks_like_prose_intro(first) or _section_header_kind(first) is not None:
        return True

    combined = parse_combined_import(text)
    if combined.total_entries >= 2:
        return True
    if combined.uncertain_entries and combined.total_entries >= 1:
        return True

    return _looks_like_multiline_book_list(text)


def looks_like_goodreads_csv(user_msg: str) -> bool:
    first = (user_msg or "").strip().splitlines()[0].lower() if user_msg else ""
    return "book id" in first and "title" in first and "author" in first


def looks_like_annotated_paste(user_msg: str) -> bool:
    entries, _ = parse_import_entries(user_msg)
    return any((e.read_note or e.want_note) for e in entries) and len(entries) >= 2


def entry_has_capture_context(entry: ImportEntry) -> bool:
    """True when an import entry carries reason / person / label worth preserving."""
    if entry.recommender or entry.provenance_source:
        return True
    note = (entry.want_note or entry.read_note or "").strip()
    if not note:
        return False
    frag = (entry.fragment or "").strip()
    if len(frag) < 2:
        return False
    # Avoid treating a mistaken section-header fragment as a titled note.
    if _section_header_kind(frag) is not None:
        return False
    return True


def looks_like_provenance_one_liner(user_msg: str) -> bool:
    """Single annotated capture that must use import writers (not bare add_want/log_read).

    Examples:
    - ``Want:\\nProject Hail Mary because Anna recommended it``
    - ``Want:\\nMy Local Zine Title — from the bookstore shelf``
    - ``Read:\\nBought Circe after hearing Lex Fridman mention it``
    """
    text = (user_msg or "").strip()
    if not text:
        return False
    combined = parse_combined_import(text)
    entries = list(combined.read_entries) + list(combined.want_entries)
    if len(entries) != 1:
        return False
    return entry_has_capture_context(entries[0])


def looks_like_paste_import(user_msg: str) -> bool:
    """Multiline title paste, prose memory dump, or 3+ comma-separated titles.

    Also true for a **single** annotated line with person/label/reason (M1.91 C5)
    so provenance is not dropped by chat ``add_want`` / ``log_read``.
    """
    from app.find_book_utils import has_link_intent_on_first_line
    from app.read_log import looks_like_chat_single_log_read

    text = (user_msg or "").strip()
    if not text or _GREETING_RE.match(text):
        return False
    # Provenance one-liners beat chat single log_read (e.g. "Bought X after hearing…").
    if looks_like_provenance_one_liner(text):
        return True
    if looks_like_chat_single_log_read(text):
        return False
    if looks_like_goodreads_csv(text):
        return False
    if _NOISE_LINE_RE.match(text.strip()):
        return False

    from app.discuss_utils import looks_like_discuss_continuation_question

    if "?" in text and looks_like_discuss_continuation_question(text):
        return False

    combined = parse_combined_import(text)
    if combined.total_entries >= 2:
        return True
    if combined.uncertain_entries and combined.total_entries >= 1:
        return True

    multiline_list = _looks_like_multiline_book_list(text)
    if has_link_intent_on_first_line(text) and not multiline_list:
        return False
    if not multiline_list and _IMPORT_EXCLUDE_RE.search(text):
        return False

    entries, _ = parse_import_entries(text)
    if len(entries) >= 2:
        return True
    if re.search(r",|;", text):
        return len(entries) >= 3
    return False


def format_uncertain_import_note(entries: list[ImportEntry]) -> str:
    if not entries:
        return ""
    titles = ", ".join(f"*{e.fragment}*" for e in entries[:5])
    extra = f" (+{len(entries) - 5} more)" if len(entries) > 5 else ""
    return (
        f"I wasn't sure about {titles}{extra} — reply *add {entries[0].fragment}* "
        "if you want them on your list."
    )
