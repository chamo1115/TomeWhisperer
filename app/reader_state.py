"""Cached reader trajectory + persona for Job 2 (M1.8 reader state v1)."""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, TYPE_CHECKING

from app.memory_retrieve import _parse_iso_timestamp

if TYPE_CHECKING:
    from app.store import Store

READER_STATE_VERSION = 1
PROFILE_KEY = "reader_state_v1"
STALE_KEY = "reader_state_stale"

PAGE_HEAVY_THRESHOLD = 500
PAGE_LIGHT_MAX = 350
TTL_HOURS = 24
DECAY_HALF_LIFE_DAYS = 90.0
BACKLOG_RANK_TOP_K_DEFAULT = 12
WANT_LIST_RANK_CAP = 100

_COMPLEXITY_PAGE_PROXY = {"Light": 250, "Moderate": 400, "Dense": 650}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _primary_author(author: str | None) -> str:
    if not author:
        return ""
    return (author.split(",")[0]).strip().casefold()


def effective_page_count(
    row: dict[str, Any],
    catalog: dict[str, Any] | None,
) -> int | None:
    """Resolve pages from catalog row or complexity proxy."""
    if catalog:
        pages = catalog.get("page_count")
        if pages is not None:
            try:
                p = int(pages)
                if p > 0:
                    return p
            except (TypeError, ValueError):
                pass
        complexity = (catalog.get("structural_complexity") or "").strip()
        if complexity in _COMPLEXITY_PAGE_PROXY:
            return _COMPLEXITY_PAGE_PROXY[complexity]
    return None


def recency_weight(finished_at: str | None, *, now: datetime | None = None) -> float:
    """Exponential decay by days since finish (half-life DECAY_HALF_LIFE_DAYS)."""
    now = now or _utcnow()
    dt = _parse_iso_timestamp(finished_at)
    if dt is None:
        return 0.35
    days = max(0.0, (now - dt).total_seconds() / 86400.0)
    return 0.5 ** (days / DECAY_HALF_LIFE_DAYS)


def _list_row_sort_key(row: dict[str, Any]) -> tuple[int, int, str]:
    """Stable sort for catalog + custom rows (custom rows have ``id=None``)."""
    book_id = row.get("id")
    title = (row.get("title") or "").strip().casefold()
    if book_id is None:
        return (1, 0, title)
    try:
        return (0, int(book_id), title)
    except (TypeError, ValueError):
        return (1, 0, title)


def _fingerprint_list_rows(
    read_list: list[dict[str, Any]],
    want_list: list[dict[str, Any]],
    *,
    currently_reading: list[dict[str, Any]] | None = None,
) -> str:
    parts: list[str] = []
    for row in sorted(read_list, key=_list_row_sort_key):
        parts.append(
            "|".join(
                [
                    "r",
                    str(row.get("id")),
                    (row.get("title") or "").strip().casefold(),
                    (row.get("read_note") or "").strip(),
                    str(row.get("rating")),
                    str(row.get("finished_at")),
                ]
            )
        )
    for row in sorted(want_list, key=_list_row_sort_key):
        parts.append(
            "|".join(
                [
                    "w",
                    str(row.get("id")),
                    (row.get("title") or "").strip().casefold(),
                    (row.get("want_note") or "").strip(),
                    str(row.get("added_at")),
                ]
            )
        )
    for row in sorted(
        currently_reading or [],
        key=lambda r: (str(r.get("book_id")), (r.get("title") or "").casefold()),
    ):
        parts.append(
            "|".join(
                [
                    "s",
                    str(row.get("book_id")),
                    (row.get("title") or "").strip().casefold(),
                    str(row.get("started_at")),
                ]
            )
        )
    payload = "\n".join(parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32]


def _author_streak(finishes: list[dict[str, Any]]) -> int:
    if not finishes:
        return 0
    target = _primary_author(finishes[0].get("author"))
    if not target:
        return 0
    streak = 0
    for row in finishes:
        if _primary_author(row.get("author")) == target:
            streak += 1
        else:
            break
    return streak


def _build_trajectory(
    finishes: list[dict[str, Any]],
    *,
    currently_reading: list[dict[str, Any]] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or _utcnow()
    last_pages: int | None = None
    if finishes:
        last_pages = finishes[0].get("effective_pages")

    window_days = 90.0
    weighted_sum = 0.0
    weight_total = 0.0
    for row in finishes:
        pages = row.get("effective_pages")
        if pages is None:
            continue
        dt = _parse_iso_timestamp(row.get("finished_at"))
        if dt is None:
            continue
        days = (now - dt).total_seconds() / 86400.0
        if days > window_days:
            continue
        w = recency_weight(row.get("finished_at"), now=now)
        weighted_sum += w * float(pages)
        weight_total += w

    rolling_avg: float | None = None
    if weight_total > 0:
        rolling_avg = round(weighted_sum / weight_total, 1)

    palate = bool(last_pages is not None and last_pages >= PAGE_HEAVY_THRESHOLD)

    in_progress = list(currently_reading or [])
    in_progress_pages: list[int] = []
    for row in in_progress:
        pages = row.get("effective_pages")
        if pages is not None:
            in_progress_pages.append(int(pages))
    heavy_doorstop = any(p >= PAGE_HEAVY_THRESHOLD for p in in_progress_pages)

    return {
        "last_finish_pages": last_pages,
        "last_finish_title": (finishes[0].get("title") or "").strip() if finishes else None,
        "rolling_avg_pages_90d": rolling_avg,
        "palate_cleanser_suggested": palate,
        "same_author_streak": _author_streak(finishes),
        "page_heavy_threshold": PAGE_HEAVY_THRESHOLD,
        "page_light_max": PAGE_LIGHT_MAX,
        "currently_reading_count": len(in_progress),
        "in_progress_heavy_doorstop": heavy_doorstop,
        "in_progress_titles": [
            (r.get("title") or "").strip() for r in in_progress if (r.get("title") or "").strip()
        ][:6],
    }


def _build_persona_v0(
    finishes: list[dict[str, Any]],
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or _utcnow()
    genre_weights: Counter[str] = Counter()
    author_weights: Counter[str] = Counter()

    for row in finishes:
        w = recency_weight(row.get("finished_at"), now=now)
        rating = row.get("rating")
        if rating is not None:
            try:
                w *= 1.0 + min(5, int(rating)) * 0.08
            except (TypeError, ValueError):
                pass
        genres_raw = (row.get("genres") or "").replace(",", " ")
        for g in genres_raw.split():
            g = g.strip().lower()
            if g and len(g) > 2:
                genre_weights[g] += w
        author = (row.get("author") or "").split(",")[0].strip()
        if author and author != "Unknown":
            author_weights[author] += w

    top_genres = [
        {"genre": g, "weight": round(float(v), 3)}
        for g, v in genre_weights.most_common(8)
    ]
    top_authors = [
        {"author": a, "weight": round(float(v), 3)}
        for a, v in author_weights.most_common(6)
    ]
    lines: list[str] = []
    if top_authors:
        lines.append(
            "Recent authors (weighted): "
            + ", ".join(x["author"] for x in top_authors[:5])
        )
    if top_genres:
        lines.append(
            "Recent genres (weighted): "
            + ", ".join(x["genre"] for x in top_genres[:6])
        )
    return {
        "top_genres": top_genres,
        "top_authors": top_authors,
        "summary_lines": lines,
    }


def synthesize_backlog_taste_clause(reader_state: dict[str, Any] | None) -> str:
    """Warm one-liner from persona + trajectory (no author laundry list)."""
    if not reader_state:
        return "I leaned on your saved notes and what you've been finishing lately."
    persona = reader_state.get("persona") or {}
    trajectory = reader_state.get("trajectory") or {}
    genres = [
        (g.get("genre") or "").strip().lower()
        for g in (persona.get("top_genres") or [])[:4]
        if (g.get("genre") or "").strip()
    ]
    clause = ""
    if len(genres) == 1:
        clause = f"Lately your finishes keep circling {genres[0]}"
    elif len(genres) == 2:
        clause = f"Your recent reads swing between {genres[0]} and {genres[1]}"
    elif len(genres) >= 3:
        clause = (
            f"You've been weaving through {genres[0]}, {genres[1]}, "
            f"and {genres[2]}"
        )
    if trajectory.get("palate_cleanser_suggested"):
        pages = trajectory.get("last_finish_pages")
        tail = (
            f"after that last long finish (~{pages} pp) a change of pace could feel good"
            if pages
            else "after that last chunky finish a change of pace could feel good"
        )
        clause = f"{clause} — {tail}" if clause else tail.capitalize()
    if not clause:
        return "I leaned on your saved notes and what you've been finishing lately."
    return (
        f"{clause}, so these three rose to the top of your backlog for how they "
        f"match that stretch."
    )


async def build_reader_state_snapshot(
    store: Store,
    phone: str,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Full recompute from read/want lists + catalog metadata."""
    now = now or _utcnow()
    read_list = await store.get_read_list(phone)
    want_list = await store.get_want_list(phone)
    from app.reading_sessions import fetch_currently_reading

    currently_reading = await fetch_currently_reading(
        store, phone, want_rows=want_list
    )
    cr_book_ids = [
        int(r["book_id"]) for r in currently_reading if r.get("book_id") is not None
    ]
    cr_catalog: dict[int, dict[str, Any]] = {}
    if cr_book_ids:
        for book in await store.get_books_by_ids(cr_book_ids):
            cr_catalog[int(book["id"])] = book
    for row in currently_reading:
        catalog = (
            cr_catalog.get(int(row["book_id"])) if row.get("book_id") is not None else None
        )
        row["effective_pages"] = effective_page_count(row, catalog)

    state_hash = _fingerprint_list_rows(
        read_list, want_list, currently_reading=currently_reading
    )

    book_ids = [int(r["id"]) for r in read_list if r.get("id") is not None]
    catalog_by_id: dict[int, dict[str, Any]] = {}
    if book_ids:
        for book in await store.get_books_by_ids(book_ids):
            catalog_by_id[int(book["id"])] = book

    enriched: list[dict[str, Any]] = []
    for row in read_list:
        item = dict(row)
        bid = row.get("id")
        catalog = catalog_by_id.get(int(bid)) if bid is not None else None
        if catalog:
            item["genres"] = catalog.get("genres") or item.get("genres")
            item["author"] = catalog.get("author") or item.get("author")
        item["effective_pages"] = effective_page_count(item, catalog)
        item["recency_weight"] = round(recency_weight(item.get("finished_at"), now=now), 4)
        enriched.append(item)

    enriched.sort(
        key=lambda r: _parse_iso_timestamp(r.get("finished_at"))
        or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )

    recent_finishes = []
    for row in enriched[:25]:
        recent_finishes.append(
            {
                "title": row.get("title"),
                "author": row.get("author"),
                "finished_at": row.get("finished_at"),
                "rating": row.get("rating"),
                "read_note": (row.get("read_note") or "")[:300] or None,
                "effective_pages": row.get("effective_pages"),
                "recency_weight": row.get("recency_weight"),
            }
        )

    trajectory = _build_trajectory(
        enriched, currently_reading=currently_reading, now=now
    )
    persona = _build_persona_v0(enriched, now=now)

    return {
        "version": READER_STATE_VERSION,
        "as_of": now.isoformat(),
        "state_hash": state_hash,
        "recent_finishes": recent_finishes,
        "currently_reading": currently_reading,
        "trajectory": trajectory,
        "persona": persona,
        "want_count": len(want_list),
        "read_count": len(read_list),
    }


def _snapshot_is_fresh(
    cached: dict[str, Any],
    *,
    now: datetime | None = None,
) -> bool:
    now = now or _utcnow()
    as_of = _parse_iso_timestamp(cached.get("as_of"))
    if as_of is None:
        return False
    age = now - as_of
    return age <= timedelta(hours=TTL_HOURS)


async def mark_reader_state_stale(store: Store, phone: str) -> None:
    """Invalidate cache after read/want mutations (cheap; no full recompute)."""
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    profile[STALE_KEY] = True
    await store.update_profile(phone, profile)


async def persist_reader_state(store: Store, phone: str, snapshot: dict[str, Any]) -> None:
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    profile[PROFILE_KEY] = snapshot
    profile.pop(STALE_KEY, None)
    await store.update_profile(phone, profile)


async def get_reader_state(
    store: Store,
    phone: str,
    *,
    force: bool = False,
) -> dict[str, Any]:
    """
    Return cached reader_state_v1 or rebuild when stale, forced, TTL expired, or missing.
    """
    user = await store.get_or_create_user(phone)
    profile = dict(user.get("profile_json") or {})
    cached = profile.get(PROFILE_KEY)
    stale = bool(profile.get(STALE_KEY))

    if (
        not force
        and not stale
        and isinstance(cached, dict)
        and cached.get("version") == READER_STATE_VERSION
        and _snapshot_is_fresh(cached)
    ):
        read_list = await store.get_read_list(phone)
        want_list = await store.get_want_list(phone)
        current_hash = _fingerprint_list_rows(read_list, want_list)
        if current_hash == cached.get("state_hash"):
            return cached

    snapshot = await build_reader_state_snapshot(store, phone)
    await persist_reader_state(store, phone, snapshot)
    return snapshot


def _candidate_pick_dict(
    candidate: Any,
    catalog: dict[str, Any] | None,
) -> dict[str, Any]:
    """Shape expected by ``score_read_against_pick``."""
    genres = ""
    pages: int | None = None
    if catalog:
        genres = str(catalog.get("genres") or "")
        pages = effective_page_count({}, catalog)
    return {
        "title": candidate.title,
        "author": candidate.author,
        "description": (candidate.catalog_blurb or "")[:800],
        "genres": genres,
        "page_count": pages,
    }


def _genre_persona_boost(
    catalog: dict[str, Any] | None,
    persona: dict[str, Any],
) -> tuple[float, str | None]:
    if not catalog or not persona.get("top_genres"):
        return 0.0, None
    catalog_tokens = set((catalog.get("genres") or "").replace(",", " ").lower().split())
    score = 0.0
    hit: str | None = None
    for item in persona["top_genres"][:6]:
        g = (item.get("genre") or "").lower()
        w = float(item.get("weight") or 0)
        if g and g in catalog_tokens:
            score += 0.4 * w
            hit = g
    return score, hit


def _page_trajectory_boost(
    catalog: dict[str, Any] | None,
    trajectory: dict[str, Any],
) -> tuple[float, str | None]:
    if not trajectory.get("palate_cleanser_suggested") or not catalog:
        return 0.0, None
    pages = effective_page_count({}, catalog)
    if pages is None:
        complexity = (catalog.get("structural_complexity") or "").strip()
        if complexity == "Light":
            return 2.5, "palate-cleanser (light complexity)"
        return 0.0, None
    if pages <= PAGE_LIGHT_MAX:
        return 3.0, f"palate-cleanser (short: {pages} pp)"
    if pages >= PAGE_HEAVY_THRESHOLD:
        return -1.5, "long after heavy finish"
    return 0.0, None


def rank_backlog_candidates(
    candidates: list[Any],
    reader_state: dict[str, Any],
    read_rows: list[dict[str, Any]],
    catalog_by_id: dict[int, dict[str, Any]],
) -> list[Any]:
    """
    Deterministic TBR ranking (Phase 2). Mutates ``rank_score`` / ``rank_reasons`` on candidates.
    """
    from app.memory_retrieve import score_read_against_pick

    persona = reader_state.get("persona") or {}
    trajectory = reader_state.get("trajectory") or {}
    recent = reader_state.get("recent_finishes") or []

    weight_by_title = {
        (r.get("title") or "").strip().casefold(): float(r.get("recency_weight") or 0.35)
        for r in recent
    }

    for candidate in candidates:
        reasons: list[str] = []
        catalog = (
            catalog_by_id.get(int(candidate.book_id))
            if candidate.book_id is not None
            else None
        )
        pick = _candidate_pick_dict(candidate, catalog)
        score = 0.0

        read_overlap = 0.0
        for row in read_rows:
            title_key = (row.get("title") or "").strip().casefold()
            w = weight_by_title.get(title_key)
            if w is None:
                w = recency_weight(row.get("finished_at"))
            overlap = score_read_against_pick(row, pick)
            if overlap > 0:
                read_overlap += w * overlap
        if read_overlap > 0:
            score += read_overlap
            reasons.append(f"read-history fit ({read_overlap:.2f})")

        if (candidate.want_note or "").strip():
            score += 1.25
            reasons.append("want note on file")

        g_score, g_hit = _genre_persona_boost(catalog, persona)
        if g_score > 0:
            score += g_score
            reasons.append(f"persona genre: {g_hit}")

        p_score, p_reason = _page_trajectory_boost(catalog, trajectory)
        if p_score != 0:
            score += p_score
            if p_reason:
                reasons.append(p_reason)

        candidate.rank_score = round(score, 3)
        candidate.rank_reasons = reasons

    ranked = sorted(
        candidates,
        key=lambda c: (-c.rank_score, c.title or ""),
    )
    return ranked


_MOOD_SHORT = re.compile(r"\b(short|light|quick|cozy|easy|fast|lighter)\b", re.I)
_MOOD_HEAVY = re.compile(r"\b(long|epic|doorstop|chunky|heavy|door-stop)\b", re.I)
_MOOD_SURPRISE = re.compile(r"\bsurprise\s*me\b", re.I)


def build_decision_profile(
    reader_state: dict[str, Any],
    user_msg: str = "",
) -> dict[str, Any]:
    """
    Per-turn decision lens (cheap rules). Merges cached ReaderState with parsed mood.
    Used by What next? (future overrides) and justify_prior / Will I like (Phase 5).
    """
    msg = (user_msg or "").strip()
    msg_cf = msg.casefold()
    prefer_short = bool(_MOOD_SHORT.search(msg_cf))
    prefer_heavy = bool(_MOOD_HEAVY.search(msg_cf))
    surprise = bool(_MOOD_SURPRISE.search(msg_cf))
    trajectory = dict(reader_state.get("trajectory") or {})
    persona = reader_state.get("persona") or {}
    if trajectory.get("palate_cleanser_suggested") and not prefer_heavy:
        prefer_short = True
    return {
        "prefer_short_reads": prefer_short,
        "prefer_heavy_reads": prefer_heavy,
        "surprise_me": surprise,
        "persona_summary_lines": list(persona.get("summary_lines") or []),
        "trajectory": trajectory,
        "user_msg_excerpt": msg[:200] if msg else "",
    }


def assess_justify_fit_warnings(
    pick: dict[str, Any],
    catalog: dict[str, Any] | None,
    profile: dict[str, Any],
) -> list[str]:
    """Honest non-fit hints for justify_prior when pick fights trajectory."""
    warnings: list[str] = []
    pages = effective_page_count(pick, catalog)
    traj = profile.get("trajectory") or {}

    if pages is not None and pages >= PAGE_HEAVY_THRESHOLD:
        if profile.get("prefer_short_reads"):
            last = traj.get("last_finish_pages")
            tail = f" (last finish ~{last} pp)" if last else ""
            warnings.append(
                f"This pick is ~{pages} pp while trajectory favors shorter/lighter next{tail}."
            )
        elif traj.get("palate_cleanser_suggested"):
            warnings.append(
                f"After a heavy recent finish, another ~{pages} pp book may feel like a stretch "
                "unless they want to stay in epic mode — say so honestly."
            )
    elif (
        pages is not None
        and pages <= PAGE_LIGHT_MAX
        and profile.get("prefer_short_reads")
    ):
        warnings.append(f"Length (~{pages} pp) aligns with a lighter stretch — good to say explicitly.")

    if traj.get("in_progress_heavy_doorstop"):
        warnings.append(
            "They already have a heavy in-progress read — stacking another big title may be a lot."
        )
    return warnings


def format_decision_profile_for_justify(
    profile: dict[str, Any],
    *,
    fit_warnings: list[str] | None = None,
) -> str:
    """Injected prompt block for Will I like / justify_prior."""
    lines = [
        "\n\nDecisionProfile (same spine as What next? — cite for fit OR honest non-fit):"
    ]
    for line in profile.get("persona_summary_lines") or []:
        stripped = (line or "").strip()
        if stripped:
            lines.append(f"- {stripped}")
    traj = profile.get("trajectory") or {}
    if traj.get("last_finish_title"):
        lft = traj["last_finish_title"]
        lfp = traj.get("last_finish_pages")
        lines.append(
            f"- Last finish: *{lft}*"
            + (f" (~{lfp} pp)" if lfp else "")
        )
    if traj.get("palate_cleanser_suggested"):
        lines.append("- Trajectory: likely ready for a palate-cleanser / change of pace.")
    if profile.get("prefer_short_reads"):
        lines.append("- Constraint: favor shorter or lighter reads.")
    if profile.get("prefer_heavy_reads"):
        lines.append("- Constraint: user signaled openness to longer/epic reads.")
    if profile.get("surprise_me"):
        lines.append("- Constraint: surprise-me — lean on strong notes and contrast, not safe picks.")
    for w in fit_warnings or []:
        lines.append(f"- Honest non-fit note: {w}")
    if len(lines) == 1:
        lines.append(
            "- Neutral profile — lean on Preferred fit anchors and the want note; "
            "do not invent taste."
        )
    return "\n".join(lines)


def recency_weight_map(reader_state: dict[str, Any]) -> dict[str, float]:
    """Title-key → recency weight for discuss anchor selection."""
    from app.list_match_utils import normalize_title_key

    out: dict[str, float] = {}
    for row in reader_state.get("recent_finishes") or []:
        title = (row.get("title") or "").strip()
        if not title:
            continue
        key = normalize_title_key(title)
        if key:
            out[key] = float(row.get("recency_weight") or 0.35)
    return out
