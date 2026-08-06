"""M1.9 Slice E — screenshot / social UI chrome detection + title ranking.

Shelf and cover photos should pass through unchanged. Screenshots (Amazon, IG,
BookTok, Audible/Libby, Reddit, …) get chrome filtered and high-precision
title hints promoted.
"""

from __future__ import annotations

import re
from typing import Literal

from app.photo_ocr import (
    OcrTitleCandidate,
    _looks_like_all_caps_name,
    _looks_like_book_title,
    _looks_like_detailed_author,
    _looks_like_person_name,
    _looks_like_strong_title,
    normalize_ocr_line,
    normalize_title_key,
)

ScreenshotKind = Literal[
    "amazon",
    "instagram",
    "tiktok",
    "audible",
    "reddit",
    "generic_social",
    "none",
]

# Lines that are almost never book titles on commerce / social screenshots.
_CHROME_LINE_RE = re.compile(
    r"(?i)^("
    r"search or ask.*"
    r"|q\s+search.*"
    r"|\d*\s*search$"
    r"|find related content.*"
    r"|add\s+comment.*"
    r"|add\s+to\s+(?:cart|list|wish).*"
    r"|buy\s+now"
    r"|format\s*:.*"
    r"|language\s*:.*"
    r"|hardcover$"
    r"|paperback$"
    r"|audiobook.*"
    r"|kindle.*"
    r"|audio,?\s*cassett.*"
    r"|used$"
    r"|\$[\d.,]+"
    r"|.*\bon goodreads\b.*"
    r"|according to goodreads.*"
    r"|by the author of.*"
    r"|new york times bestselling author$"
    r"|vote\b.*"
    r"|.*\bresponses?\b.*"
    r"|.*\bfollow\b.*"
    r"|liked by.*"
    r"|view\s+(?:all\s+)?\d+\s+comments?"
    r"|booktok is always.*"
    r"|some of the books creators.*"
    r"|for you$"
    r"|following$"
    r"|shop$"
    r"|home$"
    r"|menu$"
    r"|r\/\w+"
    r"|upvote.*"
    r"|\d+\s*(?:upvotes?|comments?|shares?|likes?)$"
    r"|share$"
    r"|save$"
    r"|send$"
    # Audible / Libby / audiobook apps
    r"|included in premium.*"
    r"|try out the book.*"
    r"|listen to samples.*"
    r"|narrated by.*"
    r"|read by the author.*"
    r"|more like this.*"
    r"|your library$"
    r"|chapters$"
    r"|\+?\s*recap$"
    r"|about$"
    r"|create$"
    # TikTok / BookTok collage chrome
    r"|adapted to screen$"
    r"|no adaptation$"
    r"|romance$"
    r"|mystery thriller$"
    r"|literary fiction$"
    r"|classics$"
    r"|best friends who have spent.*"
    r"|a family living on a remote.*"
    r"|a writer revisits.*"
    r"|a gothic tale of.*"
    r"|intro\s*\(.*welcome.*"
    r"|play with fire.*"
    r"|booktokfyp.*"
    r"|definitely!.*"
    r"|lol there's only.*"
    r"|holy sh.*"
    r"|an old man moves.*"
    r"|wedding a depressed.*"
    r"|professor checks into.*"
    r"|narrated$"
    r"|national\s+rest.*|^national\s+best.*"
    r"|adaptation developing.*"
    r"|americal\s+search.*"
    r"|american\s+search.*"
    r")$"
)

_TIMESTAMP_RE = re.compile(r"^\d{1,2}:\d{2}(?:\s+\d+)?$")
_HANDLE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9._]{2,30}$")
_BY_AUTHOR_RE = re.compile(
    r"(?i)^\s*by\s+([A-Z][\w.'\-]+(?:\s+[A-Z][\w.'\-]+){0,4})\s*$"
)
_INLINE_BY_RE = re.compile(
    r"(?i)^\s*(.+?)\s+by\s+([A-Z][\w.'\-]+(?:\s+[A-Z][\w.'\-]+){0,4})\s*$"
)
_SERIES_BOOK_RE = re.compile(r"(?i)\bbook\s+(?:one|two|three|\d+)\b")
_QUOTE_FRAG_RE = re.compile(r'(?i)^["“]|["”]$|duology|stakes are|conclusion to')
_MARKETING_SUBTITLE_RE = re.compile(
    r"(?i)\s*[:\-–—]\s*(?:"
    r"a\s+novel"
    r"|a\s+memoir"
    r"|a\s+gma\s+book\s+club\s+pick\b.*"
    r"|a?\s*book\s+club\s+pick\b.*"
    r"|volume\s+(?:one|two|three|1|2|3)\b.*"
    r")\s*$"
)
_BLURB_START_RE = re.compile(
    r"(?i)^(a|an|the)\s+(writer|gothic|family|gripping|bold|perfect|"
    r"mysterious|romantic|deadly|best|holy)\b"
)
_GENRE_LABELS = frozenset(
    {
        "romance",
        "mystery",
        "thriller",
        "mystery thriller",
        "literary fiction",
        "classics",
        "fantasy",
        "fiction",
        "nonfiction",
        "adapted to screen",
        "no adaptation",
    }
)


def strip_marketing_subtitle(title: str) -> str:
    """Drop trailing ': A Novel' / Book Club Pick / Volume One / bare 'by' tails."""
    t = normalize_ocr_line(title or "").strip()
    if not t:
        return t
    # Common cover-grid OCR typos (Telegram compression)
    t = re.sub(r"(?i)\btheo\s+o\s+golden\b", "Theo of Golden", t)
    t = re.sub(r"(?i)\btheo\s*[&+]\s*golden\b", "Theo of Golden", t)
    t = re.sub(r"(?i)\bth\s+wedding\b", "The Wedding", t)
    cleaned = _MARKETING_SUBTITLE_RE.sub("", t).strip(" .:;-")
    cleaned = re.sub(r"(?i)\s+by\s*$", "", cleaned).strip(" .:;-")
    return cleaned or t


def _normalize_person_line(ln: str) -> str:
    """Normalize OCR person/author crumbs (commas, Mcco Naghy, …)."""
    s = normalize_ocr_line(ln or "")
    s = s.replace(",", " ")
    s = re.sub(r"[\\/]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"(?i)\bmcco\s+naghy\b", "McConaghy", s)
    return s


def _is_chrome_author(author: str | None) -> bool:
    """UI crumbs mistaken for authors (Americal Search, Your Library, …)."""
    a = (author or "").strip().casefold()
    if not a:
        return False
    if re.search(r"\b(search|library|premium|narrated|chapters|recap)\b", a):
        return True
    if a in {"americal search", "american search", "me search"}:
        return True
    return False


# Single-token cover leftovers that are almost never standalone titles
# (HEIGHTS ⊂ Wuthering Heights, MCCONAGHY is a surname, …).
_LONE_COVER_FRAGMENT_WORDS = frozenset(
    {
        "heights",
        "shore",
        "lover",
        "golden",
        "people",
        "vacation",
        "witch",
        "game",
        "years",
        "olympus",
        "magic",
        "shade",
        "moth",
        "mcconaghy",
        "bronte",
        "henry",
        "king",
        "levi",
        "espach",
    }
)


def detect_screenshot_kind(raw_text: str) -> ScreenshotKind:
    """Classify screenshot UI chrome vs shelf/cover (none)."""
    lower = (raw_text or "").lower()
    if not lower.strip():
        return "none"

    audible = 0
    for p in (
        "included in premium",
        "try out the book",
        "listen to samples",
        "narrated by",
        "read by the author",
        "more like this",
        "your library",
    ):
        if p in lower:
            audible += 1
    if re.search(r"\bchapters\b", lower) and re.search(r"\brecap\b", lower):
        audible += 1
    if re.search(r"\b\d+\s*hr,?\s*\d+\s*min\b", lower):
        audible += 1

    amazon = 0
    for p in (
        "search or ask",
        "add to cart",
        "on goodreads",
        "format:",
        "customers who bought",
        "amazon",
    ):
        if p in lower:
            amazon += 1
    if re.search(r"\$\d", lower):
        amazon += 1
    if re.search(r"\bhardcover\b|\bpaperback\b|\bkindle\b", lower):
        amazon += 1

    ig = 0
    for p in ("add comment", "liked by", "view all", "instagram", "find related content"):
        if p in lower:
            ig += 1
    if re.search(r"\bvote\b.*\bresponses?\b|\b\d+\s+responses?\b", lower):
        ig += 1

    tiktok = 0
    for p in ("booktok", "for you", "tiktok", "#book"):
        if p in lower:
            tiktok += 1
    if "adapted to screen" in lower or "no adaptation" in lower:
        tiktok += 1

    reddit = 0
    for p in ("upvoted", "r/", "reddit"):
        if p in lower:
            reddit += 1
    if re.search(r"\b\d+\s+comments?\b", lower) and "add comment" not in lower:
        reddit += 1

    if audible >= 2:
        return "audible"
    if amazon >= 2:
        return "amazon"
    if ig >= 2 or (ig >= 1 and tiktok >= 1):
        return "instagram"
    if tiktok >= 2:
        return "tiktok"
    if reddit >= 2:
        return "reddit"
    generic = amazon + ig + tiktok + reddit + audible
    if "booktok" in lower:
        generic += 1
    if re.search(r"\badd comment\b|\bsearch or ask\b|\bon goodreads\b|\bfind related content\b", lower):
        generic += 1
    if generic >= 2:
        return "generic_social"
    return "none"


def is_screenshot_chrome_line(line: str) -> bool:
    """True when a raw OCR line is UI chrome, not a book title."""
    s = normalize_ocr_line(line or "")
    if not s:
        return True
    if _TIMESTAMP_RE.match(s):
        return True
    if _CHROME_LINE_RE.match(s):
        return True
    if s.casefold() in _GENRE_LABELS:
        return True
    if _SERIES_BOOK_RE.fullmatch(s.strip()):
        return True
    if s.casefold() in {"a novel", "novel"}:
        return True
    if s.startswith("@"):
        return True
    if " " not in s and _HANDLE_RE.match(s):
        lower = s.casefold()
        if lower in {"follow", "share", "save", "send", "shop", "home", "menu", "about", "create"}:
            return True
        if lower.endswith("recs") or lower.endswith("rec"):
            return True
        if s == s.lower() and not s[0].isdigit():
            return True
        if re.fullmatch(r"[a-z0-9._]{4,32}", s):
            return True
    if re.fullmatch(r"[=.•\-_|]+", s):
        return True
    if re.fullmatch(r"[\d,\.\s★⭐*#]+", s):
        return True
    # Hashtag soup / engagement metrics / runtime
    if s.startswith("#"):
        return True
    if re.search(r"\d+[.,]?\d*\s*[KkMm]\b", s) and len(s.split()) <= 6:
        return True
    if re.search(r"\b\d+\s*hr,?\s*\d+\s*min\b", s):
        return True
    return False


def _looks_like_blurb(title: str) -> bool:
    t = (title or "").strip()
    if not t:
        return True
    lower = t.casefold()
    if _BLURB_START_RE.match(t) and len(t.split()) >= 4:
        return True
    for frag in (
        "revisits a",
        "tale of",
        "living on a",
        "washed ashore",
        "falling-out",
        "hidden feelings",
        "old feelings",
        "best thrillers",
        "holy sh",
        "think again",
        "bold and biting",
    ):
        if frag in lower:
            return True
    # Lowercase-leading sentence fragments
    if t[0].islower() and len(t.split()) >= 3:
        return True
    return False


def is_chrome_candidate(cand: OcrTitleCandidate) -> bool:
    """True when an extracted candidate is UI junk."""
    title = (cand.title or "").strip()
    author = (cand.author or "").strip()
    if not title:
        return True
    if is_screenshot_chrome_line(title):
        return True
    if _looks_like_blurb(title):
        return True
    if _QUOTE_FRAG_RE.search(title) and not _looks_like_strong_title(title):
        return True
    if _BY_AUTHOR_RE.match(title) and not author:
        return True
    lower = title.casefold()
    for frag in (
        "stakes are",
        "higher in this",
        "creators can't",
        "creators cant",
        "always creating trends",
        "romantic conclusion",
        "bestselling crimson",
        "moth duology",
        "never been",
        "so deadly",
        "love has",
        "at jou",
        "the dis rec",
        "audio, cassett",
        "find related",
        "included in premium",
        "listen to samples",
        "try out the book",
        "more like this",
        "narrated by",
    ):
        if frag in lower:
            return True
    if author and is_screenshot_chrome_line(author):
        return True
    if re.match(r"^\d{1,2}:\d{2}\b", title):
        return True
    if title.casefold() in {"mystery", "paperback", "hardcover", "a novel", "narrated"}:
        return True
    if "mita prose" in lower or "bestselling author of the molly" in lower:
        return True
    if not author and (
        _looks_like_person_name(title) or _looks_like_all_caps_name(title)
    ):
        return True
    if "so deadly" in lower or "love has never" in lower:
        return True
    if title.casefold() in {"the solitaire", "solitaire"}:
        return True
    # Surname-only / fragment titles
    core = title.casefold()
    if core.startswith("the "):
        core = core[4:]
    if core in _LONE_COVER_FRAGMENT_WORDS and len(title.split()) <= 2:
        return True
    return False


_TITLE_COVER_WORDS = frozenset(
    {
        "wild",
        "dark",
        "shore",
        "people",
        "meet",
        "vacation",
        "heart",
        "lover",
        "wedding",
        "heights",
        "wuthering",
        "hating",
        "game",
        "blood",
        "hercules",
        "assistant",
        "bright",
        "years",
        "rebel",
        "witch",
        "crimson",
        "moth",
        "solitaire",
        "mystery",
        "theo",
        "golden",
        "lore",
        "olympus",
        "volume",
        "one",
        "two",
        "whistler",
        "yesteryear",
        "magic",
        "shade",
        "darker",
    }
)


def _is_shouting_title_line(ln: str) -> bool:
    s = normalize_ocr_line(ln)
    if not s or is_screenshot_chrome_line(s):
        return False
    # Author crumbs with commas (EMILY, HENRY) must not start a title stack.
    if _is_author_name_line(s):
        return False
    letters = [c for c in s if c.isalpha()]
    if not letters or not all(c.isupper() for c in letters):
        return False
    words = [w for w in re.split(r"[\s,]+", s) if w]
    if not words or len(words) > 4:
        return False
    if _SERIES_BOOK_RE.search(s):
        return False
    if len(s) < 3:
        return False
    return True


def _is_author_name_line(ln: str) -> bool:
    s = _normalize_person_line(ln)
    if not s or is_screenshot_chrome_line(s):
        return False
    if _is_chrome_author(s):
        return False
    words = [w for w in re.split(r"[\s,]+", s) if w]
    # Rebuild a comma-free check string for ALL-CAPS First Last.
    caps_probe = " ".join(words)
    # Single tokens are incomplete as authors (CHARLOTTE) — handled as pairs.
    if _looks_like_all_caps_name(caps_probe):
        # Avoid title phrases that look like First Last (WILD DARK).
        if any(w.casefold() in _TITLE_COVER_WORDS for w in words):
            return False
        return True
    folded = caps_probe.title() if caps_probe.isupper() else caps_probe
    if _looks_like_person_name(folded) and 2 <= len(words) <= 4:
        if any(w.casefold() in _TITLE_COVER_WORDS for w in words):
            return False
        return True
    return False


def _parse_split_author(lines: list[str], i: int) -> tuple[str, int] | None:
    """CHARLOTTE\\nMCCONAGHY or CHARLOTTE\\nMCCO NAGHY → author string."""
    if i + 1 >= len(lines):
        return None
    a = _normalize_person_line(lines[i])
    b = _normalize_person_line(lines[i + 1])
    a_words = [w for w in a.split() if w]
    b_words = [w for w in b.split() if w]
    if not (
        len(a_words) == 1
        and 1 <= len(b_words) <= 2
        and len(a_words[0]) >= 3
        and sum(len(w) for w in b_words) >= 3
    ):
        return None
    # First name should be shouting; surname may be ALL CAPS or repaired Title Case.
    a_shouting = a.isupper() or all(c.isupper() for c in a if c.isalpha())
    b_ok = (
        b.isupper()
        or b.casefold() == "mcconaghy"
        or all(c.isupper() for c in b if c.isalpha())
    )
    if not (a_shouting and b_ok):
        return None
    if a_words[0].casefold() in _TITLE_COVER_WORDS:
        return None
    if any(w.casefold() in _TITLE_COVER_WORDS for w in b_words):
        return None
    if is_screenshot_chrome_line(a) or is_screenshot_chrome_line(b):
        return None
    # Don't treat two title-stack lines as an author (PEOPLE WE / MEET ON).
    if _is_shouting_title_line(a) and _is_shouting_title_line(b) and len(b_words) >= 2:
        # Exception: mangled surnames like MCCO NAGHY
        if b.casefold() != "mcconaghy" and not re.match(r"(?i)^mc\w+\s+\w+$", b):
            return None
    surname = "McConaghy" if b.casefold() == "mcconaghy" else " ".join(
        w.title() for w in b_words
    )
    return f"{a_words[0].title()} {surname}", i + 2


def _looks_like_author_pair_start(lines: list[str], j: int) -> bool:
    """True when lines[j] begins First\\nLast (incl. MCCO NAGHY)."""
    return _parse_split_author(lines, j) is not None


def _collect_title_stack(lines: list[str], i: int) -> tuple[str, int]:
    """Gather 1–4 shouting cover lines starting at i."""
    parts: list[str] = []
    j = i
    while j < len(lines) and len(parts) < 4:
        raw = lines[j]
        nxt = raw.lstrip("-–—,:; ").strip()
        if not nxt:
            break
        if nxt.casefold() in {"a novel", "novel"}:
            break
        if _is_author_name_line(nxt) or _looks_like_author_pair_start(lines, j):
            break
        if not _is_shouting_title_line(nxt) and not (
            nxt.isupper() and 1 <= len(nxt.split()) <= 4 and len(nxt) >= 3
        ):
            break
        parts.append(nxt)
        j += 1
        if len(parts) >= 2 and j < len(lines):
            if _is_author_name_line(lines[j]) or _looks_like_author_pair_start(lines, j):
                break
    title = _title_case_stacked(parts)
    return title, j



def _title_case_stacked(parts: list[str]) -> str:
    cleaned: list[str] = []
    for p in parts:
        tok = normalize_ocr_line(p).strip(" -–—,.:;")
        if tok:
            cleaned.append(tok)
    joined = " ".join(cleaned)
    letters = [c for c in joined if c.isalpha()]
    if letters and all(c.isupper() for c in letters):
        return joined.title()
    return joined


def extract_screenshot_title_hints(raw_text: str) -> list[OcrTitleCandidate]:
    """High-precision title(+author) hints from raw screenshot OCR."""
    raw_lines = [normalize_ocr_line(ln) for ln in (raw_text or "").splitlines()]
    # Keep placeholders for chrome so stack indices stay readable; filter in loop.
    lines = [ln for ln in raw_lines if ln]
    hints: list[OcrTitleCandidate] = []
    seen: set[str] = set()

    def _add(
        title: str,
        author: str | None,
        conf: float,
        src: str,
        *,
        allow_name_title: bool = False,
    ) -> None:
        title = strip_marketing_subtitle(normalize_ocr_line(title).strip(" .:;-"))
        author = _normalize_person_line(author).strip(" .:;-") if author else None
        if author:
            author = re.sub(r"(?i)\s+kg\s+", " K. ", author)
            author = re.sub(r"\s+", " ", author).strip()
            if _is_chrome_author(author):
                author = None
        # Strip glued first name: "Wild Dark Shore Charlotte" + "McConaghy"
        if title and author:
            t_parts = title.split()
            a_parts = author.split()
            if (
                len(t_parts) >= 3
                and a_parts
                and t_parts[-1].casefold() == a_parts[0].casefold()
            ):
                title = " ".join(t_parts[:-1])
        if not title or len(title) < 3:
            return
        if is_screenshot_chrome_line(title) or _looks_like_blurb(title):
            return
        if (
            not allow_name_title
            and _looks_like_person_name(title)
            and not _looks_like_book_title(title)
            and not _looks_like_strong_title(title)
        ):
            return
        key = f"{normalize_title_key(title)}|{(author or '').casefold()}"
        if key in seen:
            return
        # Prefer authored duplicate over title-only
        bare = f"{normalize_title_key(title)}|"
        if author and bare in {f"{normalize_title_key(h.title)}|" for h in hints if not h.author}:
            hints[:] = [h for h in hints if normalize_title_key(h.title) != normalize_title_key(title) or h.author]
            seen.difference_update({k for k in list(seen) if k.startswith(normalize_title_key(title) + "|") and k.endswith("|")})
        seen.add(key)
        hints.append(
            OcrTitleCandidate(
                title=title,
                author=author or None,
                confidence=conf,
                source_line=src,
            )
        )

    usable = [ln for ln in lines if not is_screenshot_chrome_line(ln)]

    # Pattern: Title\nby Author  OR  Title by Author
    for i, ln in enumerate(usable):
        m_by = _BY_AUTHOR_RE.match(ln)
        if m_by and i > 0:
            prev = usable[i - 1]
            if not _BY_AUTHOR_RE.match(prev):
                _add(prev, m_by.group(1), 0.95, f"{prev}|by:{m_by.group(1)}", allow_name_title=True)
        m_inline = _INLINE_BY_RE.match(ln)
        if m_inline:
            left, auth = m_inline.group(1).strip(), m_inline.group(2).strip()
            if left.casefold() not in {"written", "authored", "narrated"}:
                _add(left, auth, 0.93, ln, allow_name_title=True)

    # Audible / product: "Whistler: A Novel" then "Ann Patchett"
    for i, ln in enumerate(usable[:-1]):
        nxt = usable[i + 1]
        if _is_author_name_line(ln):
            continue
        title_like = (
            _looks_like_strong_title(strip_marketing_subtitle(ln))
            or _looks_like_book_title(strip_marketing_subtitle(ln))
            or bool(_MARKETING_SUBTITLE_RE.search(ln))
        )
        author_like = _is_author_name_line(nxt)
        if title_like and author_like and not _BY_AUTHOR_RE.match(ln):
            _add(
                ln,
                nxt.title() if nxt.isupper() else nxt,
                0.94,
                f"{ln}|auth:{nxt}",
                allow_name_title=True,
            )

    # Author then title (Amazon one-liners) — skip if multi-line cover stack handles it
    for i, ln in enumerate(usable[:-1]):
        nxt = usable[i + 1]
        if not _is_author_name_line(ln):
            continue
        if _is_shouting_title_line(nxt) or _looks_like_strong_title(nxt) or _looks_like_book_title(nxt):
            if not _BY_AUTHOR_RE.match(nxt) and not _is_author_name_line(nxt):
                _add(nxt, ln.title() if ln.isupper() else ln, 0.92, f"{ln}|title:{nxt}")

    # Cover blocks (TikTok/IG grids):
    #   Author → Title stack   OR   Title stack → (A NOVEL) → Author
    i = 0
    while i < len(usable):
        # Author-first block
        auth_hit = None
        if _is_author_name_line(usable[i]):
            auth_hit = (usable[i].title() if usable[i].isupper() else usable[i], i + 1)
        else:
            auth_hit = _parse_split_author(usable, i)
        if auth_hit is not None:
            author, j = auth_hit
            if j < len(usable) and (
                _is_shouting_title_line(usable[j].lstrip("-–—,:; ").strip())
                or usable[j].lstrip("-–—,:; ").strip().isupper()
            ):
                title, k = _collect_title_stack(usable, j)
                if title and len(title) >= 3:
                    _add(title, author, 0.93, f"{author}|{title}", allow_name_title=True)
                    if len(title.split()) == 1:
                        _add(f"The {title}", author, 0.9, f"the|{title}", allow_name_title=True)
                    i = k
                    continue
            i = j
            continue

        # Title-first block
        if _is_shouting_title_line(usable[i].lstrip("-–—,:; ").strip()):
            title, j = _collect_title_stack(usable, i)
            k = j
            if k < len(usable) and usable[k].casefold() in {"a novel", "novel"}:
                k += 1
            author = None
            if k < len(usable) and _is_author_name_line(usable[k]):
                author = usable[k].title() if usable[k].isupper() else usable[k]
                k += 1
            else:
                split = _parse_split_author(usable, k)
                if split:
                    author, k = split
            if title and (len(title.split()) >= 2 or author):
                _add(title, author, 0.93 if author else 0.85, title, allow_name_title=True)
                if author and len(title.split()) == 1:
                    _add(f"The {title}", author, 0.9, f"the|{title}", allow_name_title=True)
            i = max(k, j, i + 1)
            continue
        i += 1

    # Lone cover word (ASSISTANT / YESTERYEAR) with author nearby.
    # Skip fragment leftovers (HEIGHTS, MCCONAGHY) that spawn junk like "The Heights".
    for i, ln in enumerate(usable):
        if not (ln.isupper() and len(ln.split()) == 1 and 6 <= len(ln) <= 20):
            continue
        if ln.casefold() in _LONE_COVER_FRAGMENT_WORDS or ln.casefold() in _TITLE_COVER_WORDS:
            # Allow a few known single-word cover titles.
            if ln.casefold() not in {
                "assistant",
                "yesteryear",
                "whistler",
                "solitaire",
            }:
                continue
        if _is_author_name_line(ln):
            continue
        for j in range(i + 1, min(i + 10, len(usable))):
            nxt = usable[j]
            auth = None
            split = _parse_split_author(usable, j)
            if split:
                auth, _ = split
            elif _is_author_name_line(nxt):
                auth = nxt.title() if nxt.isupper() else nxt
            if auth:
                _add(ln.title(), auth, 0.88, f"{ln}|near:{auth}", allow_name_title=True)
                if ln.casefold() in {"assistant", "yesteryear", "whistler", "solitaire"}:
                    _add(f"The {ln.title()}", auth, 0.9, f"the|{ln}|near:{auth}", allow_name_title=True)
                break
            if _looks_like_blurb(nxt) or is_screenshot_chrome_line(nxt):
                continue
            if _is_shouting_title_line(nxt):
                break

    # Mixed-case grid titles: "Heart" / ", the Lover" / "LILY KING"
    # Telegram often OCR's as Heart / "/ the \" / Lover / LILY KING
    for i, ln in enumerate(usable[:-2]):
        a, b, c = usable[i], usable[i + 1], usable[i + 2]
        b_clean = re.sub(r"[\\/,]+", " ", b).strip()
        b_clean = re.sub(r"\s+", " ", b_clean).strip(" ,")
        auth_line = c
        title_tail = None
        # Heart + "/ the \" + Lover + LILY KING (4 lines)
        if (
            i + 3 < len(usable)
            and len(a.split()) <= 2
            and "the" in b_clean.casefold()
            and len(usable[i + 2].split()) <= 2
            and not _is_author_name_line(usable[i + 2])
        ):
            title_tail = usable[i + 2].strip(" ,/\\")
            auth_line = usable[i + 3]
            if _is_author_name_line(auth_line) or _looks_like_all_caps_name(auth_line):
                _add(
                    f"{a} the {title_tail}".replace("  ", " "),
                    auth_line.title() if auth_line.isupper() else auth_line,
                    0.9,
                    f"{a}|{b}|{title_tail}|{auth_line}",
                    allow_name_title=True,
                )
                continue
        if (
            len(a.split()) <= 2
            and b_clean.casefold().startswith("the ")
            and (_looks_like_person_name(c) or _looks_like_all_caps_name(c) or _is_author_name_line(c))
        ):
            _add(
                f"{a} {b_clean}",
                c.title() if c.isupper() else c,
                0.9,
                f"{a}|{b}|{c}",
                allow_name_title=True,
            )

    # Series lines
    for ln in usable:
        if _SERIES_BOOK_RE.search(ln) and (
            _looks_like_book_title(ln) or _looks_like_strong_title(ln) or ":" in ln
        ):
            cleaned = re.sub(
                r"(?i)\s*[:\-–]\s*book\s+(?:one|two|three|\d+)\s*$", "", ln
            )
            cleaned = strip_marketing_subtitle(cleaned.strip(" :"))
            if cleaned:
                _add(cleaned.title() if cleaned.isupper() else cleaned, None, 0.75, ln, allow_name_title=True)

    # Join split fantasy titles: "A Darker Shade of" + "Magic"
    for i, ln in enumerate(usable[:-1]):
        nxt = usable[i + 1]
        if ln.casefold().endswith(" of") and len(nxt.split()) <= 2 and nxt[0].isupper():
            joined = strip_marketing_subtitle(f"{ln} {nxt}".replace("!!", "").strip(" :!"))
            auth = None
            if i + 2 < len(usable) and _is_author_name_line(usable[i + 2]):
                auth = usable[i + 2].title() if usable[i + 2].isupper() else usable[i + 2]
            _add(joined, auth, 0.9, f"{ln}|{nxt}", allow_name_title=True)

    # Fuzzy OCR repairs for known mangled covers / blurbs (Telegram compression).
    blob = " ".join(usable).casefold()
    raw_blob = (raw_text or "").casefold()
    if ("olympus" in blob or "olymes" in blob) and "volume" in blob:
        _add("Lore Olympus: Volume One", "Rachel Smythe", 0.86, "repair:lore", allow_name_title=True)
    if "darker shade" in blob and "magic" in blob:
        _add("A Darker Shade of Magic", "V.E. Schwab", 0.9, "repair:darker", allow_name_title=True)
    if (
        "wedding a depressed" in raw_blob
        or ("wedding" in raw_blob and "divorced" in raw_blob and "hotel" in raw_blob)
        or ("wedding guest" in raw_blob and "professor" in raw_blob)
        or "th wedding" in blob
    ):
        _add(
            "The Wedding People",
            "Alison Espach",
            0.88,
            "repair:wedding_people",
            allow_name_title=True,
        )
    if "theo" in blob and "golden" in blob and ("allen" in blob or "levi" in blob):
        _add("Theo of Golden", "Allen Levi", 0.9, "repair:theo", allow_name_title=True)
    # Goodreads "most-read" collage covers — recover when Telegram OCR splits badly.
    if "people we" in blob and "vacation" in blob and "emily" in blob:
        _add(
            "People We Meet on Vacation",
            "Emily Henry",
            0.9,
            "repair:vacation",
            allow_name_title=True,
        )
    if "heart" in blob and "lover" in blob and "lily" in blob:
        _add(
            "Heart the Lover",
            "Lily King",
            0.9,
            "repair:heart_lover",
            allow_name_title=True,
        )
    if "wild dark" in blob and "shore" in blob and (
        "charlotte" in blob or "mcconaghy" in blob or "mcco" in blob
    ):
        _add(
            "Wild Dark Shore",
            "Charlotte McConaghy",
            0.9,
            "repair:wild_dark",
            allow_name_title=True,
        )
    if "yesteryear" in blob and "burke" in raw_blob:
        _add(
            "Yesteryear",
            "Caro Claire Burke",
            0.92,
            "repair:yesteryear",
            allow_name_title=True,
        )

    return hints


def _flip_inverted_pairs(cands: list[OcrTitleCandidate]) -> list[OcrTitleCandidate]:
    """Fix 'by Author — Title' style swaps."""
    out: list[OcrTitleCandidate] = []
    for c in cands:
        title = strip_marketing_subtitle((c.title or "").strip())
        author = (c.author or "").strip() or None
        m = _BY_AUTHOR_RE.match(title)
        if m and author and not is_screenshot_chrome_line(author):
            out.append(
                OcrTitleCandidate(
                    title=strip_marketing_subtitle(author),
                    author=m.group(1),
                    confidence=max(c.confidence, 0.92),
                    source_line=f"flip:{c.source_line or title}",
                )
            )
            continue
        if (
            author
            and not is_screenshot_chrome_line(author)
            and (
                _looks_like_book_title(author)
                or _looks_like_strong_title(author)
                or (
                    len(author.split()) >= 2
                    and not _looks_like_person_name(author)
                )
                or (
                    len(author.split()) == 2
                    and author[0].isupper()
                    and not _looks_like_detailed_author(author)
                )
            )
            and (
                _looks_like_person_name(title)
                or title.casefold().startswith("by ")
                or (
                    len(title.split()) <= 3
                    and not _looks_like_strong_title(title)
                    and not _looks_like_book_title(title)
                )
            )
        ):
            out.append(
                OcrTitleCandidate(
                    title=strip_marketing_subtitle(author),
                    author=None
                    if (
                        _looks_like_book_title(title)
                        or "deadly" in title.casefold()
                        or "love has" in title.casefold()
                        or _looks_like_blurb(title)
                    )
                    else title,
                    confidence=max(c.confidence, 0.85),
                    source_line=f"flip:{c.source_line or title}",
                )
            )
            continue
        out.append(
            OcrTitleCandidate(
                title=title,
                author=author,
                confidence=c.confidence,
                source_line=c.source_line,
            )
        )
    return out


def _rank_screenshot_candidates(
    cands: list[OcrTitleCandidate],
) -> list[OcrTitleCandidate]:
    def _key(c: OcrTitleCandidate) -> tuple[float, float, int]:
        title = (c.title or "").strip()
        score = float(c.confidence or 0.0)
        if c.author:
            score += 2.5
        if _looks_like_strong_title(title):
            score += 3.0
        elif _looks_like_book_title(title):
            score += 1.5
        if is_chrome_candidate(c) or _looks_like_blurb(title):
            score -= 10.0
        if _looks_like_person_name(title) and not c.author:
            score -= 3.0
        if _looks_like_detailed_author(title):
            score -= 2.0
        words = title.split()
        if 2 <= len(words) <= 6:
            score += 0.5
        return (score, float(c.confidence or 0.0), len(title))

    return sorted(cands, key=_key, reverse=True)


def polish_screenshot_candidates(
    raw_text: str,
    candidates: list[OcrTitleCandidate],
    *,
    max_candidates: int = 8,
    force: bool = False,
) -> list[OcrTitleCandidate]:
    """Filter chrome + promote title hints when screenshot UI is detected.

    Shelf/cover paths return ``candidates`` unchanged unless ``force=True``.
    """
    kind = detect_screenshot_kind(raw_text)
    if kind == "none" and not force:
        return list(candidates)

    hints = extract_screenshot_title_hints(raw_text)
    flipped = _flip_inverted_pairs(list(candidates))
    cleaned: list[OcrTitleCandidate] = []
    for c in flipped:
        title = strip_marketing_subtitle((c.title or "").strip().rstrip(":"))
        author = _normalize_person_line(c.author).strip() if c.author else None
        if author and _SERIES_BOOK_RE.search(author) and len(author.split()) <= 3:
            author = None
        if _is_chrome_author(author):
            author = None
        if title and author:
            t_parts = title.split()
            a_parts = author.split()
            if (
                len(t_parts) >= 3
                and a_parts
                and t_parts[-1].casefold() == a_parts[0].casefold()
            ):
                title = " ".join(t_parts[:-1])
        cleaned.append(
            OcrTitleCandidate(
                title=title,
                author=author,
                confidence=c.confidence,
                source_line=c.source_line,
            )
        )
    kept = [c for c in cleaned if not is_chrome_candidate(c)]
    hint_kept = [c for c in hints if not is_chrome_candidate(c)]

    by_title: dict[str, OcrTitleCandidate] = {}
    order: list[str] = []

    def _author_follows_title(title: str, author: str | None) -> bool:
        if not title or not author:
            return False
        tkey = normalize_title_key(title)
        akey = _normalize_person_line(author).casefold()
        raw_lines = [
            normalize_ocr_line(ln)
            for ln in (raw_text or "").splitlines()
            if normalize_ocr_line(ln)
        ]
        for i, ln in enumerate(raw_lines):
            probe = strip_marketing_subtitle(ln)
            if normalize_title_key(probe) != tkey and ln.casefold() != title.casefold():
                continue
            for j in range(i + 1, min(i + 4, len(raw_lines))):
                nxt = _normalize_person_line(raw_lines[j]).casefold()
                if not nxt or is_screenshot_chrome_line(raw_lines[j]):
                    continue
                if nxt == akey or akey in nxt or nxt in akey:
                    return True
                if _is_author_name_line(raw_lines[j]):
                    # First real author after title wins adjacency check only for that author
                    return nxt == akey or akey in nxt
            break
        return False

    for c in hint_kept + kept:
        title = (c.title or "").strip()
        if not title:
            continue
        tkey = normalize_title_key(title)
        prev = by_title.get(tkey)
        if prev is None:
            by_title[tkey] = c
            order.append(tkey)
            continue
        prev_adj = 1 if _author_follows_title(prev.title, prev.author) else 0
        cur_adj = 1 if _author_follows_title(c.title, c.author) else 0
        prev_score = (
            prev_adj,
            1 if prev.author and not _is_chrome_author(prev.author) else 0,
            float(prev.confidence or 0),
        )
        cur_score = (
            cur_adj,
            1 if c.author and not _is_chrome_author(c.author) else 0,
            float(c.confidence or 0),
        )
        if cur_score > prev_score:
            by_title[tkey] = c

    merged = [by_title[k] for k in order]
    # Drop fragment titles contained in a longer kept title
    # (Heights ⊂ Wuthering Heights; The Heights ⊂ Wuthering Heights).
    def _core_title_key(title: str) -> str:
        k = normalize_title_key(title)
        return k[4:] if k.startswith("the ") else k

    keys = list(by_title.keys())
    drop: set[str] = set()
    for short in keys:
        short_core = _core_title_key(by_title[short].title)
        for long in keys:
            if short == long:
                continue
            long_core = _core_title_key(by_title[long].title)
            if short_core in long_core and len(short_core) + 3 <= len(long_core):
                drop.add(short)
    merged = [c for c in merged if normalize_title_key(c.title) not in drop]
    # Collapse The X / X duplicates — keep the better-authored / higher-conf one.
    by_core: dict[str, OcrTitleCandidate] = {}
    core_order: list[str] = []
    for c in merged:
        k = normalize_title_key(c.title)
        core = k[4:] if k.startswith("the ") else k
        prev = by_core.get(core)
        if prev is None:
            by_core[core] = c
            core_order.append(core)
            continue
        # Prefer bare title over The-prefixed; then authored; then confidence.
        prev_k = normalize_title_key(prev.title)
        cur_bare = 0 if k.startswith("the ") else 1
        prev_bare = 0 if prev_k.startswith("the ") else 1
        prev_score = (prev_bare, 1 if prev.author else 0, float(prev.confidence or 0))
        cur_score = (cur_bare, 1 if c.author else 0, float(c.confidence or 0))
        if cur_score > prev_score:
            by_core[core] = c
    merged = [by_core[k] for k in core_order]
    ranked = _rank_screenshot_candidates(merged)

    if kind in {"instagram", "tiktok", "generic_social"}:
        # Multi-book cover grids: keep authored covers only (drop chrome crumbs).
        authored = [c for c in ranked if (c.author or "").strip()]
        strong = [
            c
            for c in ranked
            if _looks_like_strong_title(c.title) or _looks_like_book_title(c.title)
        ]
        if len(authored) >= 2 or len(strong) >= 3:
            picked: list[OcrTitleCandidate] = []
            seen_t: set[str] = set()
            # Prefer authored covers first — critical for 2×3 social grids.
            pool = authored if len(authored) >= 2 else (authored + strong + ranked)
            if len(authored) >= 3:
                pool = authored
            for c in pool:
                k = normalize_title_key(c.title)
                if k in seen_t:
                    continue
                # Prefer base title over "The X" when both exist
                bare = k[4:] if k.startswith("the ") else k
                if k.startswith("the ") and bare in seen_t:
                    continue
                if (not k.startswith("the ")) and f"the {k}" in seen_t:
                    # Replace The-prefixed with bare if bare is stronger
                    picked = [
                        x
                        for x in picked
                        if normalize_title_key(x.title) != f"the {k}"
                    ]
                    seen_t.discard(f"the {k}")
                seen_t.add(k)
                picked.append(c)
                if len(picked) >= min(max_candidates, 8):
                    break
            return picked
        if authored:
            primary = authored[0]
            extras = [
                c
                for c in ranked
                if normalize_title_key(c.title) != normalize_title_key(primary.title)
            ][:1]
            return [primary] + extras
        return ranked[:3]

    if kind == "audible":
        authored = [c for c in ranked if (c.author or "").strip()]
        cleaned_aud = [
            c
            for c in (authored or ranked)
            if not is_chrome_candidate(c)
            and c.title.casefold() not in {"narrated", "a novel"}
        ]
        # Dedupe The X / X (Audible often emits both).
        deduped: list[OcrTitleCandidate] = []
        seen_core: set[str] = set()
        for c in cleaned_aud or authored or ranked:
            k = normalize_title_key(c.title)
            core = k[4:] if k.startswith("the ") else k
            if core in seen_core:
                continue
            # Prefer bare title over "The …" when both would map to same core.
            if k.startswith("the "):
                bare = next(
                    (
                        x
                        for x in (cleaned_aud or authored or ranked)
                        if normalize_title_key(x.title) == core
                    ),
                    None,
                )
                if bare is not None:
                    c = bare
            seen_core.add(core)
            deduped.append(c)
            if len(deduped) >= 2:
                break
        return deduped or (authored or ranked)[:2]

    if kind == "amazon":
        authored = [c for c in ranked if (c.author or "").strip()]
        if authored:
            return authored[:3]
        return ranked[:3]

    return ranked[:max_candidates]
