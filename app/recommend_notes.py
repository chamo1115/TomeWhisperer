"""Ensure every recommended pick has a reader-facing blurb."""

from __future__ import annotations

import re
from typing import Any

from app.catalog_pitches import enrichment_pitch_for_book
from app.llm import BookNote, RecommendOut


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


def blurb_from_catalog(
    book: dict[str, Any],
    *,
    read_titles: list[str] | None = None,
) -> str:
    """Grounded fallback when the LLM omits book_notes for a pick."""
    pitch = enrichment_pitch_for_book(book)
    if pitch:
        return sanitize_blurb(pitch, book)

    title = book.get("title") or "This book"
    desc = (book.get("description") or "").strip()
    if len(desc) >= 40:
        return sanitize_blurb(desc, book)

    subjects = (book.get("subjects") or book.get("genres") or "").strip()
    subject_bits = [s.strip() for s in subjects.split(",") if s.strip()][:4]
    tag_line = ", ".join(subject_bits) if subject_bits else "general fiction"
    anchor = ""
    if read_titles:
        anchor = f"If you liked *{read_titles[0]}*, this may overlap on {tag_line}. "
    return (
        f"{anchor}*{title}* is a thinner catalog entry (tags: {tag_line}). "
        "I matched it from your reading taste and request — ask me to discuss #N for more detail."
    )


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
            and re.search(r"tell me more|want more|should i add|#\d", last, re.I)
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
) -> RecommendOut:
    """One book_note per final book_id, in display order."""
    ids = book_ids if book_ids is not None else llm_out.book_ids
    by_id = {c["id"]: c for c in candidates}
    existing = {n.book_id: n for n in llm_out.book_notes}
    notes: list[BookNote] = []
    for bid in ids:
        if bid in existing and existing[bid].blurb.strip():
            blurb = sanitize_blurb(existing[bid].blurb, by_id.get(bid, {}))
            notes.append(BookNote(book_id=bid, blurb=blurb))
        elif bid in by_id:
            notes.append(
                BookNote(
                    book_id=bid,
                    blurb=blurb_from_catalog(by_id[bid], read_titles=read_titles),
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
    intro: str = "",
    follow_up: str | None = None,
) -> RecommendOut:
    """Validated picks with catalog blurbs when streamed prose must be replaced."""
    by_id = {c["id"]: c for c in candidates}
    count = len(book_ids)
    word = {1: "one", 2: "two", 3: "three"}.get(count, str(count))
    default_intro = (
        f"I've picked {word} books from your catalog matches that fit what you asked for."
        if count
        else ""
    )
    out = RecommendOut(
        intro=intro.strip() or default_intro,
        book_ids=book_ids,
        follow_up=follow_up or default_recommendation_follow_up(),
    )
    return ensure_recommendation_notes(
        out, candidates, book_ids, read_titles=read_titles
    )
