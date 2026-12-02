"""Backlog / What next? post-processing (reader state Phase 3)."""

from __future__ import annotations

import re
from typing import Any

from app.llm import BacklogPickNote, BacklogRecommendOut


def constrain_backlog_pick_keys(
    keys: list[str],
    candidates: list[dict[str, Any]],
    *,
    pick_min: int,
    pick_max: int,
) -> list[str]:
    """Keep picks inside the ranked candidate pool; backfill from rank order."""
    if not candidates:
        return []
    allowed = {c["key"] for c in candidates}
    out: list[str] = []
    seen: set[str] = set()
    for key in keys:
        if key in allowed and key not in seen:
            out.append(key)
            seen.add(key)
    for row in candidates:
        if len(out) >= pick_max:
            break
        key = row["key"]
        if key not in seen:
            out.append(key)
            seen.add(key)
    if len(out) < pick_min:
        for row in candidates:
            key = row["key"]
            if key not in seen:
                out.append(key)
                seen.add(key)
            if len(out) >= pick_min:
                break
    return out[:pick_max]


def constrain_backlog_pick_rows(
    picks: list[dict[str, Any]],
    candidates: list[dict[str, Any]],
    *,
    pick_min: int,
    pick_max: int,
) -> list[dict[str, Any]]:
    keys = [p["key"] for p in picks if p.get("key")]
    constrained_keys = constrain_backlog_pick_keys(
        keys, candidates, pick_min=pick_min, pick_max=pick_max
    )
    by_key = {c["key"]: c for c in candidates}
    return [by_key[k] for k in constrained_keys if k in by_key]


def pinned_backlog_intro(
    *,
    pick_count: int,
    backlog_size: int,
    reader_state: dict[str, Any] | None,
) -> str:
    from app.reader_state import synthesize_backlog_taste_clause

    taste = synthesize_backlog_taste_clause(reader_state)
    if pick_count <= 1:
        head = (
            f"You've got {backlog_size} books waiting — here's the one that "
            f"fits best right now."
        )
    else:
        head = (
            f"You've got {backlog_size} books waiting — here are {pick_count} "
            f"that fit where you've been as a reader lately."
        )
    return f"{head} {taste}"


def default_backlog_follow_up(pick_count: int) -> str:
    if pick_count <= 1:
        return "Want me to tell you more about this pick?"
    if pick_count == 2:
        return "Want me to compare these two picks, or tell you more about either one?"
    return (
        "Tell me which number you'd like to discuss, or ask me to compare two of these picks."
    )


def _read_titles_mentioned(blurb: str, read_rows: list[dict[str, Any]]) -> list[str]:
    from app.list_match_utils import title_matches_query

    hits: list[str] = []
    text = blurb or ""
    for row in read_rows:
        title = (row.get("title") or "").strip()
        if not title:
            continue
        if title_matches_query(text, title) or re.search(
            re.escape(title), text, flags=re.I
        ):
            hits.append(title)
    return hits


def _strip_read_title_from_blurb(blurb: str, title: str) -> str:
    """Remove sentences that cite a finished read already used on another pick."""
    if not blurb or not title:
        return blurb
    parts = re.split(r"(?<=[.!?])\s+", blurb.strip())
    kept: list[str] = []
    pat = re.compile(re.escape(title), re.I)
    for sent in parts:
        if pat.search(sent):
            continue
        kept.append(sent)
    if kept:
        return " ".join(kept).strip()
    return blurb


def dedupe_read_anchors_in_out(
    out: BacklogRecommendOut,
    candidates: list[dict[str, Any]],
    read_rows: list[dict[str, Any]],
) -> BacklogRecommendOut:
    """Ensure the same finished read is not the primary anchor on multiple picks."""
    if not read_rows or not out.pick_notes:
        return out
    used_anchors: set[str] = set()
    by_key = {c["key"]: c for c in candidates}
    notes_by_key = {n.candidate_key: n for n in out.pick_notes}

    for key in out.pick_keys:
        note = notes_by_key.get(key)
        if not note:
            continue
        mentioned = _read_titles_mentioned(note.blurb, read_rows)
        blurb = note.blurb
        for title in mentioned:
            if title in used_anchors:
                blurb = _strip_read_title_from_blurb(blurb, title)
            else:
                used_anchors.add(title)
        if blurb != note.blurb:
            note.blurb = blurb.strip() or note.blurb
    return out


def align_pick_notes_to_keys(out: BacklogRecommendOut) -> BacklogRecommendOut:
    notes_by_key = {n.candidate_key: n for n in out.pick_notes}
    aligned: list[BacklogPickNote] = []
    for key in out.pick_keys:
        note = notes_by_key.get(key)
        if note:
            aligned.append(note)
        else:
            aligned.append(BacklogPickNote(candidate_key=key, blurb=""))
    out.pick_notes = aligned
    return out


def postprocess_backlog_recommend_out(
    out: BacklogRecommendOut,
    candidates: list[dict[str, Any]],
    read_rows: list[dict[str, Any]],
    *,
    user_msg: str,
    reader_state: dict[str, Any] | None,
    backlog_size: int,
    pick_min: int,
    pick_max: int,
) -> BacklogRecommendOut:
    from app.recommend_notes import normalize_title_markup, sanitize_recommendation_intro
    from app.telegram_routes import is_what_next_pinned_message

    out.pick_keys = constrain_backlog_pick_keys(
        out.pick_keys, candidates, pick_min=pick_min, pick_max=pick_max
    )
    out = align_pick_notes_to_keys(out)
    out = dedupe_read_anchors_in_out(out, candidates, read_rows)

    pinned = is_what_next_pinned_message(user_msg)
    fallback = pinned_backlog_intro(
        pick_count=len(out.pick_keys),
        backlog_size=backlog_size,
        reader_state=reader_state,
    )
    if pinned:
        out.intro = fallback
    else:
        out.intro = sanitize_recommendation_intro(out.intro, fallback=fallback) or fallback

    by_key = {c["key"]: c for c in candidates}
    for note in out.pick_notes:
        book = by_key.get(note.candidate_key) or {}
        note.blurb = normalize_title_markup(note.blurb, book)

    follow = (out.follow_up or "").strip()
    from app.formatting import _sanitize_backlog_follow_up

    out.follow_up = _sanitize_backlog_follow_up(
        follow, pick_count=len(out.pick_keys)
    ) or default_backlog_follow_up(len(out.pick_keys))
    return out


def filter_backlog_stream_to_picks(cleaned: str, picks: list[dict[str, Any]]) -> str:
    """Keep intro + numbered sections only for constrained picks; renumber."""
    from app.list_match_utils import title_matches_query

    if not cleaned or not picks:
        return cleaned
    allowed_titles = [(p.get("title") or "").strip() for p in picks if p.get("title")]
    parts = re.split(r"(?=^\d+\.\s+\*)", cleaned, flags=re.MULTILINE)
    intro = (parts[0] or "").strip() if parts else ""
    blocks: list[str] = []
    for part in parts[1:]:
        m = re.match(r"^\d+\.\s+\*([^*\n]+)\*", part.strip(), flags=re.MULTILINE)
        if not m:
            continue
        raw_title = m.group(1).strip()
        if any(title_matches_query(raw_title, t) for t in allowed_titles):
            body = re.sub(r"^\d+\.\s+", "", part.strip(), count=1)
            blocks.append(body)
    lines: list[str] = []
    if intro:
        lines.append(intro)
        lines.append("")
    for i, block in enumerate(blocks, 1):
        body = re.sub(r"^\d+\.\s+", "", block.strip(), count=1)
        lines.append(f"{i}. {body}")
        lines.append("")
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def finalize_backlog_stream_text(
    cleaned: str,
    picks: list[dict[str, Any]],
    *,
    user_msg: str,
    reader_state: dict[str, Any] | None,
    backlog_size: int,
) -> str:
    from app.recommend_notes import normalize_title_markup, sanitize_recommendation_intro
    from app.telegram_routes import is_what_next_pinned_message

    text = filter_backlog_stream_to_picks(cleaned, picks)
    lines = text.split("\n")
    pinned = is_what_next_pinned_message(user_msg)
    intro_fallback = pinned_backlog_intro(
        pick_count=len(picks),
        backlog_size=backlog_size,
        reader_state=reader_state,
    )
    if lines:
        first = lines[0].strip()
        if pinned:
            lines[0] = intro_fallback
        else:
            lines[0] = (
                sanitize_recommendation_intro(first, fallback=intro_fallback)
                or intro_fallback
            )
    for pick in picks:
        title = (pick.get("title") or "").strip()
        if not title:
            continue
        text = normalize_title_markup("\n".join(lines), pick)
        lines = text.split("\n")
    return "\n".join(lines)
