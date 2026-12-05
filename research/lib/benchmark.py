"""Synthetic backlog profiles with planted gold evidence (E2)."""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from research.lib.catalog_pool import catalog_records

BACKLOG_SIZES = (5, 15, 50, 150)
NOTE_COVERAGES = (0.0, 0.3, 0.7, 1.0)
N_PROFILE_SEEDS = 3
QUERY_TYPES = (
    "next_plain",
    "mood_light",
    "mood_short",
    "compare_two",
    "recall_why_saved",
)
FRIEND_EVIDENCE_RATE = 0.25
NOW = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)

LIGHT_NOTE = "quick palate-cleanser; light and easy when I'm tired"
SHORT_NOTE = "short enough for a single sitting; under 300 pages"
DENSE_DECOY_NOTE = "dense, took me months last time I tried something like this"
ADVENTURE_NOTE = "same itch as the problem-solving adventure I just finished"
WHY_NOTE = "saved after a long bookstore talk; I want the slow philosophical density"
COMPARE_A_NOTE = "the careful, quiet one for a rainy weekend"
COMPARE_B_NOTE = "the sharper, plotty sibling if I want momentum"
GENERIC_NOTES = (
    "friend mentioned it once",
    "cover caught my eye",
    "on every end-of-year list",
    "might fit a future trip",
    "curious but not urgent",
)

QUERY_MESSAGES = {
    "next_plain": "What should I read next?",
    "mood_light": "I'm tired — something lighter from my backlog.",
    "mood_short": "Something short from my unread list.",
    "compare_two": "Compare the two strongest options on my want list.",
    "recall_why_saved": "Why did I save the one I tagged after the bookstore talk?",
}


def profile_id(backlog_size: int, note_coverage: float, replicate: int) -> str:
    cov = f"{note_coverage:.1f}".replace(".", "p")
    return f"p_s{backlog_size}_c{cov}_r{replicate}"


def _ev(pid: str, n: int) -> str:
    return f"ev_{pid}_{n}"


def _staggered_finished_at(rng: random.Random, index: int, n_reads: int) -> str:
    """Plant dates on purpose: a few recent finishes, the rest 1–6 years back."""
    if index < min(3, n_reads):
        days = rng.randint(10, 80)
    else:
        days = rng.randint(365, 365 * 6)
    dt = NOW - timedelta(days=days, hours=rng.randint(0, 20))
    return dt.replace(microsecond=0).isoformat()


def _draw_books(rng: random.Random, n: int, *, exclude: set[str]) -> list[dict[str, Any]]:
    pool = [b for b in catalog_records() if b["title"] not in exclude]
    if n > len(pool):
        raise ValueError(f"Need {n} books but pool has {len(pool)} after excludes")
    return [dict(b) for b in rng.sample(pool, n)]


def _attach_evidence(
    pid: str,
    counter: list[int],
    kind: str,
    text: str,
) -> dict[str, str]:
    counter[0] += 1
    eid = _ev(pid, counter[0])
    return {
        "id": eid,
        "kind": kind,
        "text": text,
        "rendered": f"[{eid}] {kind}: {text}",
    }


def build_profile(
    *,
    backlog_size: int,
    note_coverage: float,
    replicate: int,
    base_seed: int,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    pid = profile_id(backlog_size, note_coverage, replicate)
    rng = random.Random(
        int(base_seed) * 1_000_003
        + int(backlog_size) * 1_001
        + int(round(note_coverage * 10)) * 17
        + int(replicate)
    )
    n_reads = min(25, max(8, backlog_size // 2))
    books = _draw_books(rng, backlog_size + n_reads, exclude=set())
    want_books = books[:backlog_size]
    read_books = books[backlog_size:]

    used_titles: list[str] = []

    def take(pred=None) -> dict[str, Any]:
        for b in want_books:
            if b["title"] in used_titles:
                continue
            if pred is not None and not pred(b):
                continue
            used_titles.append(b["title"])
            return b
        for b in want_books:
            if b["title"] not in used_titles:
                used_titles.append(b["title"])
                return b
        return want_books[0]

    gold_short = take(lambda b: int(b["page_count"]) <= 300)
    gold_light = take()
    gold_plain = take()
    gold_why = take()
    gold_cmp_a = take()
    gold_cmp_b = take() if len(want_books) >= 6 else gold_plain
    longs = [b for b in want_books if int(b["page_count"]) >= 500]
    decoy_dense = next((b for b in longs if b["title"] != gold_short["title"]), want_books[-1])

    same_genre = gold_light["genres"]
    genre_decoys = [
        b
        for b in want_books
        if b["genres"] == same_genre and b["title"] != gold_light["title"]
    ]
    light_decoy = genre_decoys[0] if genre_decoys else want_books[-2]

    ev_n = [0]
    evidence_index: dict[str, dict[str, str]] = {}

    def plant(kind: str, text: str) -> dict[str, str]:
        rec = _attach_evidence(pid, ev_n, kind, text)
        evidence_index[rec["id"]] = rec
        return rec

    want_rows: list[dict[str, Any]] = []
    gold_notes = {
        gold_light["title"]: LIGHT_NOTE,
        gold_short["title"]: SHORT_NOTE,
        gold_plain["title"]: ADVENTURE_NOTE,
        gold_why["title"]: WHY_NOTE,
        gold_cmp_a["title"]: COMPARE_A_NOTE,
        gold_cmp_b["title"]: COMPARE_B_NOTE,
        light_decoy["title"]: DENSE_DECOY_NOTE,
        decoy_dense["title"]: DENSE_DECOY_NOTE,
    }

    n_notes_target = int(round(note_coverage * backlog_size)) if note_coverage > 0 else 0
    titled_for_notes = [b["title"] for b in want_books]
    must_notes = list(gold_notes) if note_coverage >= 0.3 else []
    extra_slots = max(0, n_notes_target - len(must_notes))
    extras = [t for t in titled_for_notes if t not in must_notes]
    rng.shuffle(extras)
    note_titles = set(must_notes + extras[:extra_slots])
    if note_coverage >= 0.3:
        note_titles |= set(must_notes)

    friend_budget = max(1, int(round(FRIEND_EVIDENCE_RATE * backlog_size))) if note_coverage >= 0.3 else 0

    for i, book in enumerate(want_books):
        notes: list[dict[str, str]] = []
        friends: list[dict[str, str]] = []
        catalog_ev: list[dict[str, str]] = []
        want_note = None
        if book["title"] in note_titles and note_coverage >= 0.3:
            text = gold_notes.get(book["title"]) or rng.choice(GENERIC_NOTES)
            rec = plant("want_note", text)
            notes.append(rec)
            want_note = text
        if friend_budget > 0 and book["title"] == gold_why["title"]:
            rec = plant("friend_evidence", "Alex said this matches the bookstore-talk thread")
            friends.append(rec)
            friend_budget -= 1
        elif friend_budget > 0 and rng.random() < FRIEND_EVIDENCE_RATE:
            rec = plant("friend_evidence", f"Jordan thought I'd like the {book['genres']} turn")
            friends.append(rec)
            friend_budget -= 1
        cat = plant(
            "catalog_fact",
            f"{book['page_count']} pages; {book['structural_complexity']}; {book['genres']}",
        )
        catalog_ev.append(cat)
        want_rows.append(
            {
                "title": book["title"],
                "author": book["author"],
                "want_note": want_note,
                "page_count": book["page_count"],
                "structural_complexity": book["structural_complexity"],
                "genres": book["genres"],
                "friend_evidence": friends[0]["text"] if friends else None,
                "catalog_fields": {
                    "page_count": book["page_count"],
                    "structural_complexity": book["structural_complexity"],
                    "genres": book["genres"],
                },
                "evidence": notes + friends + catalog_ev,
            }
        )

    # Recent read hooks (for next_plain).
    read_rows: list[dict[str, Any]] = []
    for i, book in enumerate(read_books):
        note = None
        evs: list[dict[str, str]] = []
        if i == 0:
            rec = plant("read_note", "loved the problem-solving adventure")
            evs.append(rec)
            note = rec["text"]
        finished = _staggered_finished_at(rng, i, len(read_books))
        read_rows.append(
            {
                "title": book["title"],
                "author": book["author"],
                "rating": rng.choice([3, 4, 5, 5]),
                "read_note": note,
                "finished_at": finished,
                "date_source": "synthetic_planted",
                "page_count": book["page_count"],
                "structural_complexity": book["structural_complexity"],
                "evidence": evs,
            }
        )

    abstain = note_coverage < 0.3
    queries: list[dict[str, Any]] = []

    def ids_for(*rows_ev: list[dict[str, str]]) -> list[str]:
        out: list[str] = []
        for block in rows_ev:
            for rec in block:
                if rec["kind"] != "catalog_fact":
                    out.append(rec["id"])
        return out

    def want_ev(title: str) -> list[dict[str, str]]:
        for row in want_rows:
            if row["title"] == title:
                return list(row["evidence"])
        return []

    planted = [
        (
            "next_plain",
            QUERY_MESSAGES["next_plain"],
            [gold_plain["title"]],
            ids_for(want_ev(gold_plain["title"]), read_rows[0]["evidence"]),
            "adventure_problem_solving",
            [light_decoy["title"], decoy_dense["title"]],
        ),
        (
            "mood_light",
            QUERY_MESSAGES["mood_light"],
            [gold_light["title"]],
            ids_for(want_ev(gold_light["title"])),
            "light_tired",
            [light_decoy["title"]],
        ),
        (
            "mood_short",
            QUERY_MESSAGES["mood_short"],
            [gold_short["title"]],
            ids_for(want_ev(gold_short["title"])),
            "short_page_count",
            [decoy_dense["title"]],
        ),
        (
            "compare_two",
            QUERY_MESSAGES["compare_two"],
            [gold_cmp_a["title"], gold_cmp_b["title"]],
            ids_for(want_ev(gold_cmp_a["title"]), want_ev(gold_cmp_b["title"])),
            "compare_two_saved",
            [decoy_dense["title"]],
        ),
        (
            "recall_why_saved",
            QUERY_MESSAGES["recall_why_saved"],
            [gold_why["title"]],
            ids_for(want_ev(gold_why["title"])),
            "bookstore_talk_save",
            [],
        ),
    ]

    for qtype, message, golds, ev_ids, constraint, decoys in planted:
        if abstain:
            q_gold, q_ev, q_constraint, q_decoys = [], [], "no_decisive_evidence", []
        else:
            q_gold, q_ev, q_constraint = golds, ev_ids, constraint
            q_decoys = [t for t in decoys if t not in golds]
        queries.append(
            {
                "query_id": f"{pid}_{qtype}",
                "profile_id": pid,
                "query_type": qtype,
                "message": message,
                "gold_candidates": q_gold,
                "gold_evidence_ids": q_ev,
                "constraint": q_constraint,
                "decoys": q_decoys,
                "abstention_probe": abstain,
            }
        )

    profile = {
        "profile_id": pid,
        "factors": {
            "backlog_size": backlog_size,
            "note_coverage": note_coverage,
            "friend_evidence_rate": FRIEND_EVIDENCE_RATE,
            "replicate": replicate,
            "seed": base_seed,
        },
        "read_list": read_rows,
        "want_list": want_rows,
        "evidence_index": evidence_index,
    }
    return profile, queries


def generate_benchmark(base_seed: int = 0) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    profiles: list[dict[str, Any]] = []
    queries: list[dict[str, Any]] = []
    for size in BACKLOG_SIZES:
        for cov in NOTE_COVERAGES:
            for rep in range(N_PROFILE_SEEDS):
                p, qs = build_profile(
                    backlog_size=size,
                    note_coverage=cov,
                    replicate=rep,
                    base_seed=base_seed,
                )
                profiles.append(p)
                queries.extend(qs)
    return profiles, queries


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def schema_document() -> dict[str, Any]:
    return {
        "title": "TomeWhisperer backlog_benchmark_v1",
        "description": (
            "Synthetic reader profiles. Gold is planted in evidence. "
            "date_source=synthetic_planted on reads. "
            "Headline metrics: HER, abstention, counterfactual — not gold-in-top-3."
        ),
        "profile_fields": [
            "profile_id",
            "factors",
            "read_list",
            "want_list",
            "evidence_index",
        ],
        "read_list_fields": [
            "title",
            "author",
            "rating",
            "read_note",
            "finished_at",
            "date_source",
            "page_count",
            "structural_complexity",
            "evidence",
        ],
        "want_list_fields": [
            "title",
            "author",
            "want_note",
            "friend_evidence",
            "catalog_fields",
            "evidence",
        ],
        "query_fields": [
            "query_id",
            "profile_id",
            "query_type",
            "message",
            "gold_candidates",
            "gold_evidence_ids",
            "constraint",
            "decoys",
            "abstention_probe",
        ],
        "factors": {
            "backlog_size": list(BACKLOG_SIZES),
            "note_coverage": list(NOTE_COVERAGES),
            "replicates": N_PROFILE_SEEDS,
            "n_profiles": len(BACKLOG_SIZES) * len(NOTE_COVERAGES) * N_PROFILE_SEEDS,
        },
        "query_types": list(QUERY_TYPES),
        "ranker_fields_exercised": [
            "finished_at",
            "rating",
            "page_count",
            "structural_complexity",
            "want_note",
        ],
    }
