"""Shared parsing for batch add/remove title lists."""

from __future__ import annotations

import re

from app.book_match import parse_title_author

MAX_TITLES = 8

# Whole-message prefix: "can you also add", "now add the book", etc.
_CONVERSATIONAL_ADD_PREFIX = re.compile(
    r"^(?:now\s+)?(?:please\s+|can you\s+|could you\s+|would you\s+)?"
    r"(?:also\s+)?(?:add|save|put)\s+(?:the\s+book\s+)?",
    re.IGNORECASE,
)

# Trailing list phrase on a segment or whole message.
_LIST_TAIL = re.compile(
    r"\s+to\s+(?:my\s+)?(?:want|wants|to-read|to read|read|completed)(?:\s+list)?\s*\??$",
    re.IGNORECASE,
)

# Leading cruft on a segment after splitting.
_SEGMENT_PREFIX = re.compile(
    r"^(?:now\s+)?(?:please\s+|can you\s+|could you\s+|would you\s+|also\s+)?"
    r"(?:add|save|put)\s+(?:the\s+book\s+)?",
    re.IGNORECASE,
)

_REJECT_EXACT = frozenset(
    {
        "etc",
        "and",
        "books",
        "book",
        "it",
        "them",
        "that",
        "this",
        "loved",
        "liked",
        "loved it",
        "liked it",
        "i loved it",
        "i liked it",
        "i enjoyed it",
        "really loved it",
        "really liked it",
        "crime",
        "punishment",
    }
)

_JUNK_SUBSTRINGS = (
    "to my want",
    "to my read",
    "wants list",
    "want list",
    "read list",
    "from my",
    "now add",
    "add the book",
    "want a book",
    "want something",
    "that's less",
    "that is less",
    "that's more",
    "that is more",
    "keeps the",
    "keep the same",
    "historical component",
    "less mythological",
    "more mythological",
    "looking for a",
    "similar but",
    "rather than",
    "instead of",
)

_PREFERENCE_FRAGMENT_RE = re.compile(
    r"\b(?:want|need|prefer|keeps?)\s+(?:a\s+)?(?:book|something|the\s+same)\b",
    re.I,
)

# Two-word titles where "and" joins the phrase — not a list separator.
_PHRASE_TITLE_PAIRS = frozenset(
    {
        ("crime", "punishment"),
        ("war", "peace"),
        ("sense", "sensibility"),
        ("north", "south"),
        ("east", "west"),
        ("light", "darkness"),
        ("life", "death"),
        ("love", "friendship"),
        ("fire", "blood"),
        ("song", "silence"),
        ("lords", "ladies"),
        ("fear", "loathing"),
        ("pride", "prejudice"),
        ("day", "night"),
        ("heaven", "hell"),
        ("time", "place"),
        ("mice", "men"),
        ("master", "margarita"),
        ("romeo", "juliet"),
    }
)


def strip_add_preamble(text: str) -> str:
    return _CONVERSATIONAL_ADD_PREFIX.sub("", text.strip(), count=1).strip()


def strip_list_tail(text: str) -> str:
    return _LIST_TAIL.sub("", text.strip(), count=1).strip(" .;?-")


def _title_part_before_author(segment: str) -> str:
    return re.split(r"\s+by\s+", segment.strip(), maxsplit=1, flags=re.I)[0].strip()


def _looks_like_phrase_title_pair(left: str, right: str) -> bool:
    lw = left.strip().lower().split()
    rw = right.strip().lower().split()
    if not lw or not rw:
        return False
    return (lw[-1], rw[0]) in _PHRASE_TITLE_PAIRS or (lw[0], rw[0]) in _PHRASE_TITLE_PAIRS


def is_compound_book_title(segment: str) -> bool:
    """True when 'and' is part of one title (e.g. Crime and Punishment)."""
    title = _title_part_before_author(segment)
    lower = title.lower()
    if " and " not in lower:
        return False
    left, right = re.split(r"\s+and\s+", title, maxsplit=1, flags=re.I)
    return _looks_like_phrase_title_pair(left, right)


def _split_on_and_between_books(segment: str) -> list[str]:
    """Split on 'and' only between distinct books — not inside phrase titles."""
    segment = segment.strip()
    if not segment:
        return []

    if is_compound_book_title(segment):
        return [segment]

    if " and " not in segment.lower():
        return [segment]

    parts = [p.strip() for p in re.split(r"\s+and\s+", segment, flags=re.I) if p.strip()]
    if len(parts) <= 1:
        return [segment]

    if len(parts) == 2:
        left, right = parts
        left_title = _title_part_before_author(left).strip().rstrip("?.")
        right_title = _title_part_before_author(right).strip().rstrip("?.")
        left_l = left_title.lower()
        right_l = right_title.lower()
        right_words = right_l.split()
        left_words = left_l.split()

        # "Klara and the Sun", "Life and the Universe" — one title, not two books.
        if right_l.startswith("the ") and len(right_words) <= 5:
            return [segment]
        if _looks_like_phrase_title_pair(left_title, right_title):
            return [segment]

        # Literary "The X and Y" / "A X and Y" (X,Y single tokens): The Master and Margarita.
        # Prefer commas for true two-book lists ("The Martian, Dune").
        if (
            re.fullmatch(r"(the|a|an)\s+\S+", left_l)
            and len(right_words) == 1
            and not re.search(r"#\s*\d+", right_l)
        ):
            return [segment]

        # "Of Mice and Men by Steinbeck" — author on the right, right title is one word.
        if (
            re.search(r"\s+by\s+.+$", segment, flags=re.I)
            and len(right_words) == 1
            and not re.search(r"#\s*\d+", right_l)
        ):
            return [segment]

        # Clear two-book lists: both sides are multi-word titles
        # ("The Martian and Harry Potter", "Project Hail Mary and The Martian").
        if len(left_words) >= 2 and len(right_words) >= 2:
            return parts

        # One multi-word side without the compound patterns above → two books
        # ("Harry Potter and Dune", "The Martian and Siddhartha" when left isn't The+one).
        if len(left_words) >= 2 or len(right_words) >= 2:
            return parts

        # Two single-word proper titles: "Dune and Siddhartha"
        return parts

    return parts


def split_title_segments(segment: str) -> list[str]:
    """
    Split a title list into book fragments.

    Commas/semicolons separate books. Internal 'and' in one title is preserved
    (e.g. 'The Martian, Crime and Punishment' → 2 books; not 3).
    Trailing 'X and Y' after a comma list splits into two books (Inferno, Ishmael).
    """
    segment = segment.strip()
    if not segment:
        return []

    if re.search(r",|;", segment):
        parts = [p.strip() for p in re.split(r",|;", segment) if p.strip()]
        parts = [re.sub(r"^and\s+", "", p, flags=re.I).strip() for p in parts]
        expanded: list[str] = []
        for part in parts:
            expanded.extend(_split_on_and_between_books(part))
        return expanded

    return _split_on_and_between_books(segment)


def looks_like_read_sentiment_fragment(fragment: str) -> bool:
    """True when a list segment is rating prose, not a book title."""
    lower = re.sub(r"\s+", " ", fragment.strip().lower())
    if not lower:
        return True
    if lower in _REJECT_EXACT:
        return True
    if re.match(
        r"^(?:i\s+)?(?:really\s+)?(?:loved|liked|enjoyed|hated)(?:\s+it)?\.?$",
        lower,
    ):
        return True
    if re.match(r"^it\s+was\s+(?:great|good|amazing|okay|fine)\.?$", lower):
        return True
    return False


def looks_like_preference_fragment(fragment: str) -> bool:
    """True when text is rec constraints, not a book title."""
    lower = fragment.strip().lower()
    if not lower:
        return True
    if re.search(r"\bwhy\s+did\s+i\s+(?:save|add|keep|put)\b", lower):
        return True
    if _PREFERENCE_FRAGMENT_RE.search(lower):
        return True
    if re.search(r"\bbut\s+i\s+want\b", lower):
        return True
    if " and " in lower and any(
        p in lower
        for p in ("want a book", "less ", "more ", "keeps the", "same historical")
    ):
        return True
    return False


def clean_title_fragment(fragment: str) -> str | None:
    """Return a book title only — no sentence tail or conversational prefix."""
    if looks_like_read_sentiment_fragment(fragment):
        return None
    if looks_like_preference_fragment(fragment):
        return None
    title = fragment.strip()
    if (title.startswith('"') and title.endswith('"')) or (
        title.startswith("'") and title.endswith("'")
    ):
        title = title[1:-1].strip()
    title = title.strip(" \"'?.")
    title = _SEGMENT_PREFIX.sub("", title, count=1).strip()
    title = strip_list_tail(title)
    title = re.sub(r"^[\d]+\.\s*", "", title).strip(" \"'?")
    if len(title) < 2 or len(title) > 100:
        return None
    lower = title.lower()
    if lower in _REJECT_EXACT:
        return None
    if any(j in lower for j in _JUNK_SUBSTRINGS):
        return None
    if lower.startswith(("recommend", "similar", "something like", "delete ", "remove ")):
        return None
    if re.match(r"^(can you|could you|please|also add|add the|now add)\b", lower):
        return None
    if len(title.split()) > 10:
        return None
    return title


def parse_title_list_from_add_message(user_msg: str) -> list[str]:
    """
    Extract book titles from add-to-list messages.
    e.g. 'can you also add The Martian and Harry Potter #1 to my wants list?'
    """
    segment = strip_add_preamble(user_msg)
    segment = strip_list_tail(segment)
    if not segment:
        return []

    titles: list[str] = []
    seen: set[str] = set()
    for part in split_title_segments(segment):
        raw = part.strip(" \"'")
        title, author = parse_title_author(raw)
        candidate = clean_title_fragment(title or raw)
        if not candidate:
            continue
        key = candidate.lower()
        if key in seen:
            continue
        seen.add(key)
        titles.append(raw if author and " by " in raw.lower() else candidate)
        if len(titles) >= MAX_TITLES:
            break
    return titles
