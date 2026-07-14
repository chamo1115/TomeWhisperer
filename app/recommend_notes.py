"""Ensure every recommended pick has a reader-facing blurb.

MANDATORY UX: every pick MUST include a personalized fit reason woven into a
single synthesized paragraph (why it fits + what the book is) — never ship
catalog-only descriptions or labeled mini-sections. Do not remove this
requirement in future refactors.

All reader-facing blurb text must be English — never paste non-English Open
Library catalog copy; prefer enrichment pitches or English paraphrase cues.
"""

from __future__ import annotations

import re
from typing import Any

from app.books_ol_enrichment import parse_json_list_field
from app.catalog_pitches import looks_non_english_catalog_text, prefer_english_catalog_text
from app.llm import BookNote, RecommendOut

# Legacy headers — still stripped if an older model emits them.
WHY_HEADER = "**Why I think you'll like this:**"
ABOUT_HEADER = "**About this book:**"
WHY_TODAY_HEADER = "**Why this fits today:**"

_WHY_SECTION_RE = re.compile(
    r"why\s+i\s+think\s+you(?:'|')?ll\s+like|why\s+this\s+fits\s+today",
    re.IGNORECASE,
)

_PERSONALIZATION_RE = re.compile(
    r"why\s+i\s+think\s+you(?:'|')?ll\s+like|"
    r"why\s+this\s+fits\s+today|"
    r"you\s+asked\s+for|"
    r"you\s+noted|"
    r"your\s+note|"
    r"you\s+haven(?:'|')?t\s+left\s+a\s+note|"
    r"if\s+you(?:'|')?(?:ve|d)\s+(?:read|enjoyed|liked)|"
    r"if\s+\*.+\*\s+landed\s+for\s+you|"
    r"this\s+pick\s+lines\s+up|"
    r"shares\s+\w+(?:\s+\w+){0,3}\s+with\s+this\s+pick|"
    r"closest\s+finished-read\s+echo|"
    r"concrete\s+bridge|"
    r"given\s+how\s+you|"
    r"your\s+read\s+list|"
    r"based\s+on\s+your\s+(?:reading\s+)?taste|"
    r"i\s+matched\s+this|"
    r"fits\s+(?:today|that\s+lane|your)|"
    r"natural\s+next\s+step|"
    r"reader-reward|"
    r"catalog\s+signals\s+alone|"
    r"no\s+forced\s+read-list",
    re.IGNORECASE,
)

_SECTION_HEADER_RE = re.compile(
    r"\*\*Why I think you(?:'|')?ll like this:\*\*\s*"
    r"|\*\*Why this fits today:\*\*\s*"
    r"|\*\*About this book:\*\*\s*"
    r"|^Why I think you(?:'|')?ll like this:\s*"
    r"|^Why this fits today:\s*"
    r"|^About this book:\s*",
    re.IGNORECASE | re.MULTILINE,
)


def collapse_sectioned_blurb(blurb: str) -> str:
    """Turn Why/About headers into one flowing paragraph."""
    text = (blurb or "").strip()
    if not text:
        return text
    text = _SECTION_HEADER_RE.sub(" ", text)
    parts = [p.strip() for p in re.split(r"\n+", text) if p.strip()]
    collapsed = " ".join(parts)
    return re.sub(r"\s{2,}", " ", collapsed).strip()


def sanitize_blurb(blurb: str, book: dict[str, Any]) -> str:
    """Drop redundant title/author prefix already shown in the list header."""
    text = collapse_sectioned_blurb(blurb)
    if not text:
        return text
    title = (book.get("title") or "").strip()
    author = (book.get("author") or "").strip()
    if not title:
        return text
    patterns = [
        rf"^{re.escape(title)}\s+by\s+{re.escape(author)}\s*[,.:—–-]?\s*",
        rf"^{re.escape(title)}\s*[,.:—–-]\s*",
        rf"^\"{re.escape(title)}\"\s+by\s+{re.escape(author)}\s*[,.:—–-]?\s*",
    ]
    for pat in patterns:
        text = re.sub(pat, "", text, flags=re.IGNORECASE)
    return text.strip()


def _humanize_facet(value: str) -> str:
    return value.replace("-", " ").strip()


def _facet_phrase(facets: list[str]) -> str:
    if not facets:
        return ""
    if len(facets) == 1:
        return facets[0]
    if len(facets) == 2:
        return f"{facets[0]} and {facets[1]}"
    return ", ".join(facets[:-1]) + f", and {facets[-1]}"


_GENERIC_FIT_RE = re.compile(
    r"(?i)same kind of reader[- ]reward|this pick lines up on|landed for you, this pick",
)

_CAPABILITY_DOUBT_RE = re.compile(
    r"(?i)\b(?:"
    r"tough to decide|hard to (?:choose|pick|decide)|"
    r"so many (?:saved )?titles|"
    r"overwhelm(?:ing|ed)?|"
    r"impossible to choose|"
    r"difficult to (?:choose|pick|decide)"
    r")\b",
)


def looks_like_generic_fit_blurb(text: str) -> bool:
    return bool(_GENERIC_FIT_RE.search(text or ""))


def normalize_title_markup(text: str, book: dict[str, Any] | None = None) -> str:
    """Prefer *Title* markdown over quoted titles so Telegram HTML can italicize them.

    Only rewrites known book titles (and optional author). Does not touch apostrophes
    inside contractions like that's / don't.
    """
    out = text or ""
    title = ((book or {}).get("title") or "").strip()
    author = ((book or {}).get("author") or "").strip()
    if not title:
        return out
    for q in ("'", "'", "'", '"', "“", "”"):
        pat = rf"{re.escape(q)}{re.escape(title)}{re.escape(q)}"
        out = re.sub(pat, f"*{title}*", out, flags=re.IGNORECASE)
    # Quoted Title by Author → *Title*
    if author:
        out = re.sub(
            rf"[''\"“”]{re.escape(title)}[''\"“”]\s+by\s+{re.escape(author)}\b",
            f"*{title}*",
            out,
            flags=re.IGNORECASE,
        )
        out = re.sub(
            rf"\*{re.escape(title)}\*\s+by\s+{re.escape(author)}\b",
            f"*{title}*",
            out,
            flags=re.IGNORECASE,
        )
    return out


def fit_anchor_titles_for_book(
    book: dict[str, Any],
    read_rows: list[dict[str, Any]] | None,
    *,
    used_titles: set[str] | None = None,
    limit: int = 1,
) -> list[str]:
    """Phase C: thematically overlapping finished reads for THIS pick only."""
    if not read_rows or not book:
        return []
    from app.memory_retrieve import pick_read_contrast_titles

    contrasts = pick_read_contrast_titles(book, read_rows, limit=max(limit + 2, 3))
    used = used_titles or set()
    chosen: list[str] = []
    for row in contrasts:
        title = (row.get("title") or "").strip()
        if not title or title in used:
            continue
        chosen.append(title)
        if len(chosen) >= limit:
            return chosen
    # Allow one reuse only when every strong contrast was already used.
    for row in contrasts:
        title = (row.get("title") or "").strip()
        if title and title not in chosen:
            chosen.append(title)
            break
    return chosen[:limit]


def build_why_youll_like_body(
    book: dict[str, Any],
    *,
    read_titles: list[str] | None = None,
    read_taste_summary: str = "",
    query_led: bool = False,
    rec_want: str = "",
    concrete_trait: str = "",
) -> str:
    """Personalized tie-back — only cite reads when they thematically fit THIS pick."""
    tropes = [_humanize_facet(t) for t in parse_json_list_field(book.get("tropes"))]
    themes = [_humanize_facet(t) for t in parse_json_list_field(book.get("themes"))]
    facets: list[str] = []
    for item in tropes + themes:
        if item and item not in facets:
            facets.append(item)
        if len(facets) >= 3:
            break
    facet_line = _facet_phrase(facets)
    trait = (concrete_trait or (facets[0] if facets else "")).strip()

    ask = rec_want.strip()
    if query_led and ask:
        if len(ask) > 160:
            ask = ask[:157].rstrip() + "…"
        if facet_line:
            return (
                f"You asked for {ask} — this title earns a spot via {facet_line}, "
                "grounded in the ask rather than a generic read-list echo."
            )
        return (
            f"You asked for {ask} — I chose this for tone and subject fit with that ask, "
            "not because it repeats a title you already finished."
        )

    anchors = [t.strip() for t in (read_titles or []) if t and t.strip()][:1]
    if anchors and trait:
        return (
            f"*{anchors[0]}* shares {trait} with this pick — that's the concrete bridge, "
            "not a vague you-liked-books analogy."
        )
    if anchors:
        return (
            f"*{anchors[0]}* is the closest finished-read echo here on tone and depth; "
            "use that as context while you weigh starting this one."
        )
    if facet_line:
        return (
            f"On catalog signals alone this sits in {facet_line} territory — "
            "a deliberate match to that lane rather than a keyword grab."
        )
    if read_taste_summary.strip():
        summary = read_taste_summary.strip()
        if len(summary) > 220:
            summary = summary[:217].rstrip() + "…"
        return (
            f"Based on your reading taste ({summary}), this should feel deliberate — "
            "not just similar keywords."
        )
    return (
        "I'd start from what the book itself offers on tone and depth — "
        "no forced read-list comparison when the overlap is weak."
    )


def build_why_youll_like_section(
    book: dict[str, Any],
    *,
    read_titles: list[str] | None = None,
    read_taste_summary: str = "",
    query_led: bool = False,
    rec_want: str = "",
) -> str:
    """Deprecated name kept for callers — returns synthesized why body (no header)."""
    return build_why_youll_like_body(
        book,
        read_titles=read_titles,
        read_taste_summary=read_taste_summary,
        query_led=query_led,
        rec_want=rec_want,
    )


def _catalog_about_text(book: dict[str, Any]) -> str:
    grounded = prefer_english_catalog_text(book)
    if grounded:
        return sanitize_blurb(grounded, book)

    subjects = (book.get("subjects") or book.get("genres") or "").strip()
    subject_bits = [s.strip() for s in subjects.split(",") if s.strip()][:4]
    tag_line = ", ".join(subject_bits) if subject_bits else "general fiction"
    return (
        f"It's a thinner English catalog entry (tags: {tag_line}). "
        "Ask me to discuss this pick by number if you want more detail."
    )


def _synthesize_paragraph(why: str, about: str) -> str:
    why = why.strip()
    about = about.strip()
    if not about:
        return why
    if not why:
        return about
    if about.lower().startswith(why[:40].lower()) if len(why) >= 40 else False:
        return about
    return f"{why} {about}"


def blurb_has_why_section(blurb: str) -> bool:
    """True when blurb has personalization (header or synthesized fit language)."""
    return bool(_PERSONALIZATION_RE.search(blurb or ""))


def _blurb_includes_catalog_substance(blurb: str, book: dict[str, Any]) -> bool:
    grounded = prefer_english_catalog_text(book)
    if not grounded or len(grounded) < 40:
        return True
    # Significant token overlap between blurb and English catalog/pitch.
    from app.memory_retrieve import _evidence_tokens

    return len(_evidence_tokens(blurb) & _evidence_tokens(grounded)) >= 2


def ensure_catalog_in_blurb(blurb: str, book: dict[str, Any]) -> str:
    """Append English catalog substance when the model omitted what the book is about."""
    text = (blurb or "").strip()
    if not text:
        return _catalog_about_text(book)
    if _blurb_includes_catalog_substance(text, book):
        return text
    about = _catalog_about_text(book)
    if not about or about.lower() in text.lower():
        return text
    return _synthesize_paragraph(text, about)


def sanitize_recommendation_intro(intro: str, *, fallback: str = "") -> str:
    """Drop or rewrite intros that cast doubt on TomeWhisperer's ability to choose."""
    text = (intro or "").strip()
    if not text:
        return fallback
    if not _CAPABILITY_DOUBT_RE.search(text):
        return text
    cleaned = re.sub(
        r"(?i)\bwith so many(?: saved)? titles,?\s*(?:it'?s\s+)?(?:tough|hard) to decide[.!]?\s*",
        "",
        text,
    )
    cleaned = _CAPABILITY_DOUBT_RE.sub("", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,.-!")
    if len(cleaned) >= 24:
        return cleaned[0].upper() + cleaned[1:] if cleaned else fallback
    return fallback or cleaned


def ensure_why_blurb(
    blurb: str,
    book: dict[str, Any],
    *,
    read_titles: list[str] | None = None,
    read_taste_summary: str = "",
    query_led: bool = False,
    rec_want: str = "",
) -> str:
    """Keep good LLM prose; enrich with catalog; rebuild only weak/generic blurbs."""
    text = normalize_title_markup(sanitize_blurb(blurb, book), book)
    if looks_non_english_catalog_text(text):
        text = ""

    # Solid model prose: keep uniqueness, just ensure catalog substance + markup.
    if (
        text
        and len(text) >= 80
        and not looks_like_generic_fit_blurb(text)
        and not _SECTION_HEADER_RE.search(blurb or "")
    ):
        return ensure_catalog_in_blurb(text, book)

    if text and blurb_has_why_section(text) and not looks_like_generic_fit_blurb(text):
        return ensure_catalog_in_blurb(text, book)

    why = build_why_youll_like_body(
        book,
        read_titles=read_titles,
        read_taste_summary=read_taste_summary,
        query_led=query_led,
        rec_want=rec_want,
    )
    about = _catalog_about_text(book)
    if text and not looks_like_generic_fit_blurb(text) and not blurb_has_why_section(text):
        # Keep LLM about-ish prose when present; still prepend fit + require catalog.
        synthesized = _synthesize_paragraph(why, text)
        return ensure_catalog_in_blurb(normalize_title_markup(synthesized, book), book)
    return normalize_title_markup(_synthesize_paragraph(why, about), book)


def blurb_from_catalog(
    book: dict[str, Any],
    *,
    read_titles: list[str] | None = None,
    read_taste_summary: str = "",
    query_led: bool = False,
    rec_want: str = "",
) -> str:
    """Grounded fallback when the LLM omits book_notes for a pick."""
    why = build_why_youll_like_body(
        book,
        read_titles=read_titles,
        read_taste_summary=read_taste_summary,
        query_led=query_led,
        rec_want=rec_want,
    )
    about = _catalog_about_text(book)
    return normalize_title_markup(_synthesize_paragraph(why, about), book)


def recommendation_has_numbered_picks(text: str, *, min_picks: int = 1) -> bool:
    """True when picks use the canonical ``1. *Title* by Author`` list format."""
    if min_picks <= 0:
        return True
    pick_blocks = re.findall(
        r"^\d+\.\s+\*[^*]+\*",
        text,
        flags=re.MULTILINE,
    )
    return len(pick_blocks) >= min_picks


def recommendation_has_intro_before_picks(text: str) -> bool:
    """True when prose appears before the first numbered pick."""
    m = re.search(r"^\d+\.\s+\*", text, flags=re.MULTILINE)
    if not m:
        return bool(text.strip())
    return bool(text[: m.start()].strip())


def recommendation_has_why_sections(text: str, *, min_picks: int = 1) -> bool:
    """True when each expected pick has personalized prose (paragraph or legacy headers)."""
    if min_picks <= 0:
        return True
    count = len(_WHY_SECTION_RE.findall(text))
    if count >= min_picks:
        return True
    pick_blocks = re.findall(
        r"^\d+\.\s+\*[^*]+\*",
        text,
        flags=re.MULTILINE,
    )
    if len(pick_blocks) < min_picks:
        return False
    anchors = 0
    for block in re.split(r"^\d+\.\s+", text, flags=re.MULTILINE)[1:]:
        body = block.split("\n", 1)[-1] if "\n" in block else ""
        # Title line is first; remaining lines are the blurb.
        lines = block.strip().split("\n")
        blurb_body = "\n".join(lines[1:]).strip() if len(lines) > 1 else ""
        if _PERSONALIZATION_RE.search(block) or _WHY_SECTION_RE.search(block):
            anchors += 1
            continue
        if len(blurb_body) >= 60:
            anchors += 1
            continue
        if re.search(r"you(?:'|')?ve read|your read|if you liked|given how you", block, re.I):
            anchors += 1
    return anchors >= min_picks


def default_recommendation_follow_up() -> str:
    return (
        "If you want me to tell you more about a specific pick, just say which number — "
        "or ask for more options in the same vein."
    )


_FOLLOW_UP_LINE_RE = re.compile(
    r"(?i)^(?:tell me more about\s*#?\d+\??|should i add\s*#?\d+.*\??|want more .*\??)\s*$"
)


def strip_llm_follow_up(text: str) -> str:
    """Drop a trailing LLM follow-up question so we can append the canonical one."""
    lines = text.rstrip().split("\n")
    while lines:
        last = lines[-1].strip()
        if not last:
            lines.pop()
            continue
        if len(last) > 150:
            break
        if _FOLLOW_UP_LINE_RE.match(last) or (
            last.endswith("?")
            and re.search(
                r"tell me more|want more|should i add|#\d|which number|same vein",
                last,
                re.I,
            )
        ):
            lines.pop()
            continue
        if re.search(
            r"want me to tell you more|more options in (?:the )?same vein",
            last,
            re.I,
        ):
            lines.pop()
            continue
        break
    return "\n".join(lines).rstrip()


def normalize_streamed_recommend_follow_up(text: str) -> str:
    text = strip_llm_follow_up(text)
    follow = default_recommendation_follow_up()
    if follow.lower() not in text.lower():
        text = text.rstrip() + "\n\n" + follow
    return text


def normalize_streamed_pick_blurbs(text: str) -> str:
    """Collapse Why/About section headers under each numbered pick into paragraphs."""
    if not text or not _SECTION_HEADER_RE.search(text):
        return text

    parts = re.split(r"(?=^\d+\.\s+\*)", text, flags=re.MULTILINE)
    out: list[str] = []
    for part in parts:
        if not part:
            continue
        if not re.match(r"^\d+\.\s+\*", part):
            out.append(part.rstrip())
            continue
        lines = part.split("\n")
        title = lines[0]
        rest = "\n".join(lines[1:]).strip()
        # Keep trailing blank/follow-up separation when rest ends before them —
        # only collapse the blurb body before a blank line that starts non-indented prose.
        follow = ""
        blurb_src = rest
        m = re.search(r"\n\n(?!\s)", rest)
        if m:
            # Possible end of picks before follow-up; only split if next chunk isn't another section header line
            tail = rest[m.end() :]
            head = rest[: m.start()]
            if head and (_SECTION_HEADER_RE.search(head) or "\n" in head.strip()):
                blurb_src = head
                follow = "\n\n" + tail
        collapsed = collapse_sectioned_blurb(blurb_src)
        block = title
        if collapsed:
            block += f"\n   {collapsed}"
        if follow:
            block += follow
        elif part.endswith("\n"):
            block += "\n"
        out.append(block)
    joined = "\n\n".join(s for s in out if s is not None)
    # Preserve a single trailing newline if original had one after the last pick block
    if text.endswith("\n") and not joined.endswith("\n"):
        joined += "\n"
    return joined


def default_recommendation_intro(
    pick_count: int,
    *,
    read_titles: list[str] | None = None,
    query_led: bool = False,
    rec_want: str = "",
) -> str:
    """Short intro when the LLM stream omits one."""
    if pick_count <= 0:
        return ""
    word = {1: "one", 2: "two", 3: "three"}.get(pick_count, str(pick_count))
    ask = rec_want.strip()
    if query_led and ask:
        if len(ask) > 120:
            ask = ask[:117].rstrip() + "…"
        return f"Based on your request — {ask} — here are {word} picks I think you'll like:"
    if read_titles:
        return (
            f"Based on what you've read (including *{read_titles[0]}*) and what you asked for, "
            f"here are {word} picks I think you'll like:"
        )
    return f"Based on what you asked for, here are {word} picks I think you'll like:"


def align_intro_with_pick_count(intro: str, pick_count: int) -> str:
    """Avoid intros that say 'two books' when three are listed."""
    text = intro.strip()
    if not text or pick_count <= 0:
        return text
    word = {1: "one", 2: "two", 3: "three"}.get(pick_count, str(pick_count))
    mismatched = re.search(
        r"\b(?P<n>one|two|three|1|2|3)\s+books?\b",
        text,
        flags=re.IGNORECASE,
    )
    if mismatched:
        said = mismatched.group("n").lower()
        said_n = {"one": 1, "two": 2, "three": 3}.get(said, int(said) if said.isdigit() else None)
        if said_n is not None and said_n != pick_count:
            return re.sub(
                r"\b(?P<n>one|two|three|1|2|3)\s+books?\b",
                f"{word} books",
                text,
                count=1,
                flags=re.IGNORECASE,
            )
    return text


def ensure_recommendation_notes(
    llm_out: RecommendOut,
    candidates: list[dict[str, Any]],
    book_ids: list[int] | None = None,
    *,
    read_titles: list[str] | None = None,
    read_rows: list[dict[str, Any]] | None = None,
    read_taste_summary: str = "",
    query_led: bool = False,
    rec_want: str = "",
) -> RecommendOut:
    """One book_note per final book_id — unique Phase C anchors when available."""
    ids = book_ids if book_ids is not None else llm_out.book_ids
    by_id = {c["id"]: c for c in candidates}
    existing = {n.book_id: n for n in llm_out.book_notes}
    notes: list[BookNote] = []
    used_anchors: set[str] = set()
    for bid in ids:
        book = by_id.get(bid, {})
        per_book_titles = fit_anchor_titles_for_book(
            book, read_rows, used_titles=used_anchors, limit=1
        )
        if not per_book_titles and not read_rows and read_titles:
            # No fit-scoring rows available — allow a single soft legacy title, not two.
            candidate = next(
                (t for t in read_titles if t and t not in used_anchors),
                read_titles[0],
            )
            if candidate:
                per_book_titles = [candidate]
        for title in per_book_titles:
            used_anchors.add(title)
        if bid in existing and existing[bid].blurb.strip():
            blurb = ensure_why_blurb(
                existing[bid].blurb,
                book,
                read_titles=per_book_titles,
                read_taste_summary=read_taste_summary,
                query_led=query_led,
                rec_want=rec_want,
            )
            notes.append(BookNote(book_id=bid, blurb=blurb))
        elif bid in by_id:
            notes.append(
                BookNote(
                    book_id=bid,
                    blurb=blurb_from_catalog(
                        by_id[bid],
                        read_titles=per_book_titles,
                        read_taste_summary=read_taste_summary,
                        query_led=query_led,
                        rec_want=rec_want,
                    ),
                )
            )
    llm_out.book_notes = notes
    fallback_intro = default_recommendation_intro(
        len(ids),
        read_titles=read_titles,
        query_led=query_led,
        rec_want=rec_want,
    )
    llm_out.intro = align_intro_with_pick_count(
        sanitize_recommendation_intro(llm_out.intro, fallback=fallback_intro),
        len(ids),
    )
    return llm_out


def build_catalog_recommend_out(
    book_ids: list[int],
    candidates: list[dict[str, Any]],
    *,
    read_titles: list[str] | None = None,
    read_rows: list[dict[str, Any]] | None = None,
    read_taste_summary: str = "",
    intro: str = "",
    follow_up: str | None = None,
    query_led: bool = False,
    rec_want: str = "",
) -> RecommendOut:
    """Validated picks with personalized blurbs when streamed prose must be replaced."""
    count = len(book_ids)
    default_intro = default_recommendation_intro(
        count,
        read_titles=read_titles,
        query_led=query_led,
        rec_want=rec_want,
    )
    out = RecommendOut(
        intro=sanitize_recommendation_intro(intro, fallback=default_intro) or default_intro,
        book_ids=book_ids,
        follow_up=follow_up or default_recommendation_follow_up(),
    )
    return ensure_recommendation_notes(
        out,
        candidates,
        book_ids,
        read_titles=read_titles,
        read_rows=read_rows,
        read_taste_summary=read_taste_summary,
        query_led=query_led,
        rec_want=rec_want,
    )
