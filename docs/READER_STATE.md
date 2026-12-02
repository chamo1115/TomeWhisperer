# Reader state — trajectory, ranking, and cache (Job 2 spine)

**Status:** Phases 1–4 implemented (2026-11-12); **▶ Phase 5** active.  
**Owner milestones:** primarily **M1.8** (What next / backlog); **M1.74.8** Phase 5 (Will I like); **M1.71** (sessions data); later **catalog recommend** (M1.6 path).  
**Roadmap cross-ref:** [POST_PLAYTEST_ROADMAP.md](./POST_PLAYTEST_ROADMAP.md) § **M1.8**, **M1.71**, **M1.74.8**.

**Regression:** golden cases live in [tests/REGRESSION_CASES.md](../tests/REGRESSION_CASES.md) (`TW-REG-12x` reader-state family — add as phases land).

---

## Problem (why not “first 15 TBR + 10 reads”)

Today’s backlog path passes an arbitrary slice of the want list plus a flat read block into one LLM call. **Reads decorate copy; they do not rank TBR.** Survey **Job 2** needs: infer **where the reader is in their journey** → score **all (or most) saves** → explain top picks with **cited evidence**.

This doc is the **single authoritative plan** for that inference layer. Do not re-specify the same logic under M1.8 subs, M1.74.8 prompts, or ad-hoc taste blobs elsewhere — **link here**.

---

## Design principles

| Principle | Rule |
|-----------|------|
| **State before picks** | Build `ReaderState` + `DecisionProfile`, rank TBR, then LLM narrates (top‑k only). |
| **No Markov v1** | Use a **state vector + scoring**, not learned transition matrices. |
| **Time decay** | Recent finishes weigh more than books read a year ago (`finished_at`). |
| **Page trajectory** | Survey signal: after a **long** finish, many readers want a **lighter/shorter** next read; sequence of page counts matters. |
| **Explicit mood wins** | User message mood/constraints **heavy weight**; persona **never fully zeroed** unless they ask to ignore taste. |
| **Latency** | **Snapshot cached** in `profile_json`; full recompute on **invalidation**, not every What next? tap. |
| **PP10 / PP11** | SQLite + Ollama; no new retrieve engine — reuse `score_read_against_pick`, `pick_read_contrast_titles`, `build_read_taste_context`, `reader_mode`, catalog `page_count` / `structural_complexity`. |

---

## Artifacts

### `ReaderState` (cached snapshot)

Computed on invalidation; stored as `profile_json.reader_state_v1`.

| Field | Meaning |
|-------|---------|
| `version` | Schema int (start at `1`). |
| `as_of` | ISO timestamp of last full build. |
| `state_hash` | Hash of inputs (read/want ids + notes + ratings + relevant catalog fields). |
| **Recency layer** | Ordered finishes with `finished_at`, `rating`, `read_note`, `page_count`, `structural_complexity`. |
| **Trajectory tags** | e.g. `last_finish_pages`, `rolling_avg_pages_90d`, `palate_cleanser_suggested`, genre/author streak flags. |
| **Persona blob (deterministic v0)** | Recency-weighted genre/trope/author aggregates (extends `build_read_taste_context` with decay). |
| **Persona summary (optional v1)** | Short cached LLM paragraph — **only after** deterministic ranker tests green. |

**Page count sources**

- Catalog: `books.page_count`.
- Fallback: `structural_complexity` (Light / Moderate / Dense) when pages missing.
- Custom rows: unknown — do not invent pages; nudge via complexity only if enriched.

**Palate-cleanser heuristic (v0, tunable in tests)**

- If `last_finish_pages >= 500` (config `PAGE_HEAVY_THRESHOLD`) → boost TBR rows with `page_count <= 350` or `structural_complexity == Light`.
- If user says “short”, “light”, “quick” → multiply weight on light/short features (**M1.8.3** overrides).

### `DecisionProfile` (per turn, cheap)

`merge(ReaderState, user_msg_parsed)` — always computed on each What next? / decide ask.

| Input | Effect |
|-------|--------|
| Pinned `what should I read next?` | No fabricated mood; intro cites persona or stays neutral. |
| Mood / constraint phrases | High weight on matching TBR catalog + notes. |
| “Surprise me” | Boost strong want_note + old `added_at` (**M1.8.4**). |

---

## Cache & invalidation

| Event | Action |
|-------|--------|
| `add_to_read_list` / remove read / read note or rating change | Rebuild `ReaderState` (async or inline before next recommend). |
| Want add/remove / `want_note` change | Rebuild. |
| TTL safety | Optional max age 24h → lazy refresh. |

**What next? hot path**

1. `get_reader_state(phone, force=False)` → cache hit.  
2. `build_decision_profile(state, user_msg)` — rules / light parse only.  
3. `rank_want_list(candidates, profile)` — deterministic, no LLM.  
4. Top **K** (default 12) → backlog LLM → **3** picks + because.

Optional: rank cache keyed by `(state_hash, want_list_hash)` if profiling shows need.

---

## TBR ranking (Phase 2)

Score each want row (cap e.g. 100), sort desc, take top K.

| Signal | Weight (v0 — tune in tests) |
|--------|-------------------------------|
| Thematic overlap with recency-weighted reads | High (`score_read_against_pick` + decay) |
| `want_note` / friend evidence match to profile | High |
| Page fit vs trajectory (palate cleanser) | Medium |
| Genre/trope match persona | Medium |
| `added_at` “sitting longest” | Low tie-breaker (**M1.8.4**) |
| Diversity penalty | Penalize same anchor title cited twice across top 3 |

**Replaces:** `fetch_backlog_candidates(..., limit=15)` list-order slice — use **full want list** then top‑k.

---

## Consumer map (build order)

| Phase | Delivers | Milestone |
|-------|----------|-----------|
| **0** | This doc + TW-REG stubs | — |
| **1** | `reader_state.py` + cache + invalidation | **M1.8.0** |
| **2** | TBR ranker + top‑k into backlog LLM | **M1.8.0** |
| **3** | Copy: intro, contrast, footer, post-checks | **M1.8.1–M1.8.3**, **M1.8.7** |
| **4** | Exclude currently-reading; `started_at` in trajectory; card status UX | **M1.71.2–M1.71.4** → **M1.8.6** ✅ |
| **5** | Will I like / justify uses `DecisionProfile` | **M1.74.8** ← **active** |
| **—** | Honest ingest/session dates (between 5 exit and decay trust) | **M1.71.3** |
| **6** | Catalog recommend reads same snapshot | **M1.6** / intake (post-M1.8 exit) |
| **7** | `QUALITY_EVALUATION.md` + `inspect_reader_state.py` | docs |

**Do not** implement Phase 6 until Phases 2–3 exit criteria pass on a demo user.

---

## Implementation phases (detail)

### Phase 0 — Spec lock

- [x] `docs/READER_STATE.md` (this file).  
- [ ] Add `TW-REG-12x` rows: heavy finish → short TBR preferred; explicit “short” overrides persona.

**Exit:** Roadmap updated; no duplicate specs in M1.8 table.

### Phase 1 — State builder + cache

- [x] `app/reader_state.py`: `build_reader_state_snapshot(store, phone)`, `get_reader_state`, persist `reader_state_v1`.  
- [x] Invalidate from store write paths (read/want).  
- [x] `prepare_what_next_pinned` warms cache via `get_reader_state`.  
- [x] Tests: fixture user, decay weights, `last_finish_pages`, palate-cleanser flag.

**Exit:** `pytest tests/test_reader_state.py` green; snapshot stable across two simulated finishes.

### Phase 2 — TBR ranker (backlog only)

- [x] `rank_backlog_candidates` + ranked `fetch_backlog_candidates` (top 12).  
- [x] `app/nodes/recommend.py` + backlog LLM reader-state block / rank signals.  
- [x] `tests/test_backlog_rank.py`.

**Exit:** Automated rank tests green; manual demo user replay still recommended before Phase 3 sign-off.

### Phase 3 — Backlog copy quality

- [x] Pinned intro honesty (`backlog_postprocess.pinned_backlog_intro`).  
- [x] Per-pick preferred fit anchors in backlog prompt (`fit_anchor_titles_for_book`).  
- [x] Duplicate-anchor post-check + enforce picks ⊆ ranked pool (`constrain_backlog_pick_*`).  
- [x] Footer / stream follow-up pick-count aware.  
- **M1.8.5** multi-source want notes unchanged but ranked higher when present.

**Exit:** Stabilization What next? playbook; `test_what_next_routing` + `tests/test_backlog_postprocess.py`.

### Phase 4 — Sessions (parallel after Phase 1)

- [x] `app/reading_sessions.py` — `started_reading` events, `fetch_currently_reading`.  
- [x] **M1.8.6** exclude in-progress from `fetch_backlog_candidates`.  
- [x] Trajectory: `currently_reading`, `in_progress_heavy_doorstop` in reader state + backlog prompt block.  

**Exit:** Currently reading want never in top‑k (`tests/test_reading_sessions.py`).  

**M1.71.2 (Phase 4 exit):** chat `I started reading [title]` (`app/reading_start.py`); card **Change status** (Started · Finished · DNF · Back to TBR); caption **Currently reading** chip (`resolve_card_list_status`).  

**Still M1.71 (after Phase 5):** **M1.71.3** ingest/session dates + playtest; **M1.71.1** finish reflection prompt.

**Checkpoint:** Do not treat recency/decay as “done” until [READING_SESSIONS.md](./READING_SESSIONS.md) step 2 (**M1.71.3**). Exclude-in-progress (M1.8.6) is safe without dates.

### Phase 5 — Will I like consumes state ← **ACTIVE**

**Milestone:** **M1.74.8** golden fit + honest non-fit.

- [x] `build_decision_profile` + `format_decision_profile_for_justify` (`app/reader_state.py`)  
- [x] Inject into `build_read_context_section_for_discuss` for `justify_prior` (card + chat)  
- [x] Recency-weighted Preferred fit anchors; `assess_justify_fit_warnings` for honest non-fit  
- [ ] Golden *Master and Margarita* regression transcript (**M1.74.8** exit)  
- [ ] Demo-user QA + TW-REG row

**Exit:** **M1.74.8** golden + non-fit; no duplicate “finished read” logic in prompts — cite this doc.

### Phase 6 — Catalog alignment

- `build_read_taste_context` / `decompose_rec_query` read cached snapshot when available.  
- Same persona story as backlog.

**Exit:** One regression catalog rec cites same persona line as What next?.

### Phase 7 — Evidence & ops

- `docs/QUALITY_EVALUATION.md` links state hash + rank reasons.  
- `scripts/inspect_reader_state.py <phone>`.

---

## What we are **not** doing here

- Full Markov chain / trained ranker / new embedding service.  
- Life-stage or taste “pillars” without capture evidence (PP19).  
- Replacing M1.6 hybrid retrieve for **catalog** in Phase 2 (Phase 6 only).  
- Blocking Phase 2–3 on **M1.71** (use `finished_at` v0; sessions refine in Phase 4).

---

## Quick reference — roadmap dedup

| Old scattered idea | Now lives here |
|--------------------|----------------|
| M1.8 “sequence / mood constraints” | `DecisionProfile` + Phase 3 (**M1.8.3**) |
| M1.8 “first N wants” behavior | Phase 2 ranker (**M1.8.0**) |
| M1.74.8 “cite finished-read traits” | Phase 5 + contrast helpers |
| `build_read_taste_context` for backlog | Persona blob in **ReaderState** (catalog path: Phase 6) |
| M1.71 `finished_at` / started | Recency + trajectory layers; **M1.71** owns UX/schema |

---

## Handoff — start implementation

**Next code step:** **M1.74.8** golden playtest (*Master and Margarita*) + demo-user QA.  
**Then:** [READING_SESSIONS.md](./READING_SESSIONS.md) step 2 (**M1.71.3** ingest dates + playtest).
