"""Ensure every recommended pick has a reader-facing blurb.

MANDATORY UX: every pick MUST include a personalized "Why I think you'll like this"
paragraph tied to the reader's read list and/or taste summary — never ship catalog-only
descriptions. Do not remove this requirement in future refactors.
"""

from __future__ import annotations

import re
from typing import Any

from app.books_ol_enrichment import parse_json_list_field
from app.catalog_pitches import enrichment_pitch_for_book
from app.llm import BookNote, RecommendOut

WHY_HEADER = "**Why I think you'll like this:**"
ABOUT_HEADER = "**About this book:**"

_WHY_SECTION_RE = re.compile(
    r"why\s+i\s+think\s+you(?:'|')?ll\s+like",
    re.IGNORECASE,
)


def sanitize_blurb(blurb: str, book: dict[str, Any]) -> str:
    """Drop redundant title/author prefix already shown in the list header."""
    text = blurb.strip()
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


def build_why_youll_like_section(
    book: dict[str, Any],
    *,
    read_titles: list[str] | None = None,
    read_taste_summary: str = "",
    query_led: bool = False,
    rec_want: str = "",
) -> str:
    """Personalized tie-back to the reader's list and confirmed taste facets."""
    tropes = [_humanize_facet(t) for t in parse_json_list_field(book.get("tropes"))]
    themes = [_humanize_facet(t) for t in parse_json_list_field(book.get("themes"))]
    facets: list[str] = []
    for item in tropes + themes:
        if item and item not in facets:
            facets.append(item)
        if len(facets) >= 3:
            break
    facet_line = _facet_phrase(facets)

    ask = rec_want.strip()
    if query_led and ask:
        if len(ask) > 160:
            ask = ask[:157].rstrip() + "…"
        if facet_line:
            body = (
                f"You asked for {ask} — this pick lines up on {facet_line}, "
                "not just a random overlap with your read history."
            )
        else:
            body = (
                f"You asked for {ask} — I chose this because it fits that lane "
                "on tone and subject, not because it repeats a title you already read."
            )
        return f"{WHY_HEADER} {body}"

    anchors = [f"*{t}*" for t in (read_titles or [])[:2] if t.strip()]
    anchor_join = " and ".join(anchors)

    if anchors and facet_line:
        body = (
            f"If {anchor_join} landed for you, this pick lines up on {facet_line} — "
            "the same kind of reader-reward you're already chasing."
        )
    elif anchors:
        body = (
            f"Given how you responded to {anchor_join}, I'd expect this to feel like a "
            "natural next step in the same reading lane — tone and depth over a buzzword match."
        )
    elif facet_line:
        body = (
            f"Your read list points to appetite for {facet_line}; this title sits in that "
            "overlap rather than a random catalog hit."
        )
    elif read_taste_summary.strip():
        summary = read_taste_summary.strip()
        if len(summary) > 220:
            summary = summary[:217].rstrip() + "…"
        body = (
            f"Based on your reading taste ({summary}), this should feel deliberate — "
            "not just similar keywords."
        )
    else:
        body = (
            "I matched this from how your read list clusters — tone and depth, not a single "
            "keyword overlap."
        )

    return f"{WHY_HEADER} {body}"


def _catalog_about_text(book: dict[str, Any]) -> str:
    pitch = enrichment_pitch_for_book(book)
    if pitch:
        return sanitize_blurb(pitch, book)

    desc = (book.get("description") or "").strip()
    if len(desc) >= 40:
        return sanitize_blurb(desc, book)

    title = book.get("title") or "This book"
    subjects = (book.get("subjects") or book.get("genres") or "").strip()
    subject_bits = [s.strip() for s in subjects.split(",") if s.strip()][:4]
    tag_line = ", ".join(subject_bits) if subject_bits else "general fiction"
    return (
        f"*{title}* is a thinner catalog entry (tags: {tag_line}). "
        "Ask me to discuss this pick by number if you want more detail."
    )


def blurb_has_why_section(blurb: str) -> bool:
    return bool(_WHY_SECTION_RE.search(blurb))


def ensure_why_blurb(
    blurb: str,
    book: dict[str, Any],
    *,
    read_titles: list[str] | None = None,
    read_taste_summary: str = "",
    query_led: bool = False,
    rec_want: str = "",
) -> str:
    """Guarantee the mandatory why-section; keep catalog grounding in About."""
    text = blurb.strip()
    if blurb_has_why_section(text):
        return sanitize_blurb(text, book)

    why = build_why_youll_like_section(
        book,
        read_titles=read_titles,
        read_taste_summary=read_taste_summary,
        query_led=query_led,
        rec_want=rec_want,
    )
    about = sanitize_blurb(text, book) if text else _catalog_about_text(book)
    if about.lower().startswith("about this book"):
        return f"{why}\n{about}"
    return f"{why}\n{ABOUT_HEADER} {about}"


def blurb_from_catalog(
    book: dict[str, Any],
    *,
    read_titles: list[str] | None = None,
    read_taste_summary: str = "",
    query_led: bool = False,
    rec_want: str = "",
) -> str:
    """Grounded fallback when the LLM omits book_notes for a pick."""
    why = build_why_youll_like_section(
        book,
        read_titles=read_titles,
        read_taste_summary=read_taste_summary,
        query_led=query_led,
        rec_want=rec_want,
    )
    about = _catalog_about_text(book)
    return f"{why}\n{ABOUT_HEADER} {about}"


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
    """True when streamed/formatted prose includes a why-section per expected pick."""
    if min_picks <= 0:
        return True
    count = len(_WHY_SECTION_RE.findall(text))
    if count >= min_picks:
        return True
    # Numbered picks without explicit header: require at least one read-list anchor per pick.
    pick_blocks = re.findall(
        r"^\d+\.\s+\*[^*]+\*",
        text,
        flags=re.MULTILINE,
    )
    if len(pick_blocks) < min_picks:
        return False
    anchors = 0
    for block in re.split(r"^\d+\.\s+", text, flags=re.MULTILINE)[1:]:
        if _WHY_SECTION_RE.search(block):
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
    read_taste_summary: str = "",
    query_led: bool = False,
    rec_want: str = "",
) -> RecommendOut:
    """One book_note per final book_id, in display order — always with why-section."""
    ids = book_ids if book_ids is not None else llm_out.book_ids
    by_id = {c["id"]: c for c in candidates}
    existing = {n.book_id: n for n in llm_out.book_notes}
    notes: list[BookNote] = []
    for bid in ids:
        book = by_id.get(bid, {})
        if bid in existing and existing[bid].blurb.strip():
            blurb = ensure_why_blurb(
                existing[bid].blurb,
                book,
                read_titles=read_titles,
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
                        read_titles=read_titles,
                        read_taste_summary=read_taste_summary,
                        query_led=query_led,
                        rec_want=rec_want,
                    ),
                )
            )
    llm_out.book_notes = notes
    llm_out.intro = align_intro_with_pick_count(llm_out.intro, len(ids))
    return llm_out


def build_catalog_recommend_out(
    book_ids: list[int],
    candidates: list[dict[str, Any]],
    *,
    read_titles: list[str] | None = None,
    read_taste_summary: str = "",
    intro: str = "",
    follow_up: str | None = None,
    query_led: bool = False,
    rec_want: str = "",
) -> RecommendOut:
    """Validated picks with personalized blurbs when streamed prose must be replaced."""
    by_id = {c["id"]: c for c in candidates}
    count = len(book_ids)
    default_intro = default_recommendation_intro(
        count,
        read_titles=read_titles,
        query_led=query_led,
        rec_want=rec_want,
    )
    out = RecommendOut(
        intro=intro.strip() or default_intro,
        book_ids=book_ids,
        follow_up=follow_up or default_recommendation_follow_up(),
    )
    return ensure_recommendation_notes(
        out,
        candidates,
        book_ids,
        read_titles=read_titles,
        read_taste_summary=read_taste_summary,
        query_led=query_led,
        rec_want=rec_want,
    )
