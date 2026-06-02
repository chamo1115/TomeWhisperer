# TomeWhisperer Product Roadmap (v0.3 beta)

Living plan for post–300k-catalog work. **English.** No Redis in beta; SQLite only; Ollama `qwen2.5:14b` for planner and recommend/discuss.

**Last updated:** Added **M1.75 catalog freshness** and **M2b experiential** sequencing; added dedicated **latency-only** track after quality milestones.

---

## Locked decisions (from product discussion)

| # | Topic | Decision |
|---|--------|----------|
| D1 | **Taste pillars (likes/dislikes)** | **Auto-apply on first signal** — no confirmation prompt. Extract tropes/genres/themes/authors from the first mention; persist silently; never block chat. |
| D2 | **Multi-book log** | **All in one reply** — single bot message: “All X books were added to your read list.” User can `list` read books separately. No per-book confirmation. |
| D3 | **Catalog backfill** | **Auto-ingest when Goodreads row is complete**; if any required field missing → **manual approval queue** (human reviews before embed). |
| D4 | **Models** | **`qwen2.5:14b`** for planner (intent) and recommend/discuss — no 7b split in beta. |
| D5 | **Storage / queue** | **SQLite** for beta. **No Redis Streams** — use Python **async background tasks** until ~100 users forces external queue. |
| D6 | **Buy links** | Rough v1 after core UX (Amazon first); non-blocking append. |
| D7 | **Tavily** | Tier 2 after local Goodreads lookup; discuss enrichment after routing stable. **No** immediate auto-add everything to catalog from web. |
| D8 | **Rec retrieval** | Filter **before** top-k; one row per **work** in candidate pool; read/want excluded early; titles **not** in search query text. |
| D9 | **Edition vs work** | Recommendations surface **works**; edition/translation choice only after user commits to a title. |

---

## Shipped (Phase 0 + rec guardrails)

Items **done in repo** with pytest/regression coverage. See `tests/REGRESSION_CASES.md` for case ids.

| ID | Item | Notes |
|----|------|-------|
| ✅ P0.1 | Multi-book `log_read` + batch `add_want` | Comma/oxford parsing, compound titles |
| ✅ P0.2 | “More options” → `recommend` | Excludes last `book_ids_recommended` |
| ✅ P0.3 | `list` vs `discuss` / `recommend` routing | why→discuss, want-list vs rec |
| ✅ P0.4 | `remove_want` + batch remove | By title, ordinal, case-insensitive |
| ✅ P0.5 | Discuss guardrails | Off-list named book → recommend |
| ✅ | Read ↔ want sync **by title** | Log read removes want rows (any edition) |
| ✅ | Rec **title dedupe** (post-LLM) | Same work not twice in one reply |
| ✅ | `rec_avoid` downranking | Dune, Bible-fiction, etc. (session turn) |
| ✅ | Genre hard filter | Non-fiction-only when user asks **this turn** |
| ✅ | Weak-match disclaimer skip | Generic “from my reads” recs |
| ✅ | Vector pool cap | Top 25k by `avg_rating` before similarity |
| ✅ | Shared title parsing | `title_list_parse.py` for batch ops |
| ✅ | Author-aware book match | `book_match.py` |

**Test baseline:** 98 pytest tests passing (last run after rec dedupe + list sync).

---

## Known gaps / partial (do not treat as done)

| Issue | Status after M1.5 |
|-------|-------------------|
| Ambient taste pillars (`profile_json.taste`) | **Open** → M2 |
| Read ratings unused in taste blend | **Open** → M2/M2b |
| Catalog `works` vs `editions` schema | **Open** → M2b |
| Experiential “oooomph” facets | **Open** → M2b |
| Description-only catalog re-embed | **Open** (optional ingest improvement) |

**Fixed in M1.5:** empty open-ended recs, duplicate editions in pool, read books in recommendations, read titles in search query.

---

## Architecture constraints (beta)

```
Telegram → run_agent (LangGraph) → reply to user
                ↓
         asyncio background tasks (same process)
                ↓
    taste extract | catalog backfill | (future) experiential inference
```

- **User-facing path:** intake → retrieve → recommend → update → reply.
- **Non-paramount work** after reply: taste extraction, backfill, embed pipeline (P3).
- **Scale note:** 300k brute-force vector scan OK for &lt;20 users; ANN + Redis post-beta (P4).

---

## Phase 0 — Trust & conversation ✅ (complete)

| ID | Item | Status |
|----|------|--------|
| P0.1 | Multi-book log | ✅ |
| P0.2 | More options → recommend | ✅ |
| P0.3 | List vs discuss | ✅ |
| P0.4 | Remove want (+ read remove) | ✅ |
| P0.5 | Discuss guardrails | ✅ |

**Exit criteria met:** No help-text dead ends on golden paths; batch list ops work.

---

## Phase 1 — Personal librarian

### P1.4 Recommendation retrieval pipeline ⚡ **NEXT — frontloaded**

**Problem:** Vector search ranks catalog **rows** (editions), not **works**. Filters on read list / dedupe often run **after** top-k=10 → duplicate picks, read books rec’d, or **empty** candidate list.

**Target pipeline (retrieve):**

1. Pool: top N by rating (25k).
2. Exclude exact read + want `book_id`s (SQL).
3. **Work-level dedupe** — one canonical row per work in pool.
4. **Exclude read works by title** — any edition of a read book.
5. Avoid-term downrank / hard drop (session `rec_avoid`).
6. Genre hard filters (session `rec_want` / user message **this turn only**).
7. Vector similarity on filtered pool → **top 10 with diversity** (MMR / max one per work / author).
8. Recommend: **top 3 deterministic** from top 10 **or** LLM constrained to those 10 ids; LLM may still write intro/blurbs only.

**Query / taste (near-term):**

- **Remove** read titles from embedding query text.
- **Blend** toward mean embedding of read books (description-weighted vectors).
- **Authors:** optional weak channel only.
- **Exclude** read/want before ranking, not after.

**Sub-deliverables:**

| Sub | Item | Effort |
|-----|------|--------|
| P1.4a | Work dedupe + filter-before-top-k + early read/want exclusion | M |
| P1.4b | Query text cleanup (no read titles); description-weighted blend | S |
| P1.4c | Top-10 diversity (MMR or author cap) | S |
| P1.4d | Recommend pick: deterministic top 3 **or** LLM locked to top 10 | S–M |
| P1.4e | Regression cases + CLI golden path for open-ended rec | S |

**Acceptance:**

- “Next read from my history” never returns a read book (any edition).
- Top 10 has ≤1 row per work; reply has ≤1 row per work.
- Open-ended rec never returns empty when catalog has adjacent matches.
- Latency same or better (fewer wasted LLM picks).

**Effort:** Medium (1–2 focused sessions).

---

### P1.1 Ambient taste extraction (D1)

**Goal:** Persist likes/dislikes from first mention; session constraints stay per-turn only.

**Current state:** `profile_json` = `pending_log_read` only. Genre/avoid filters = **this message**, not stored.

**Target `profile_json.taste`:** likes/dislikes (genres, authors, themes, tropes) + `taste_footer`.

**Integration:** `build_read_taste_context()` + retrieve/rec prompts read pillars; `downrank_candidates()` applies stored dislikes every turn.

**Depends on:** P1.4 (stable retrieve) so pillar filters apply **before** top-k, not on 10 leftovers.

**Effort:** Medium–large.

---

### P1.2 Missed-search feedback → auto backfill (D3)

Log rec candidates/scores; local Goodreads lookup; auto-embed complete rows; manual queue for incomplete.

**Effort:** S (logging) → M (pipeline).

---

### P1.3 Discuss enrichment (local)

Longer blurbs from catalog / JSONL. Tavily deferred.

**Effort:** S.

---

### P1.5 Experiential taste (“oooomph”) — north star

**Goal:** Match what the reader *experienced* (e.g. Dostoevsky’s introspective dialogue vs Marquez’s long descriptive passages), not title/genre overlap.

**Layers:**

| Layer | Source |
|-------|--------|
| Book experiential profile | Batch facet tags/embeddings from description |
| User taste vector | Weighted blend from read list + sentiment + pillars; **inferred**, no per-book survey |
| Session ask | `rec_want` / `rec_avoid` this turn |

**Catalog (later):** `works` + `editions`; `work_experience_profile`; searchable facet vector.

**Near-term proxy (P1.5a):** After P1.4 — optional async “experience tags” per logged read in background → `profile_json`.

**Depends on:** P1.4 + P1.1.

**M2b input contract (from M1.75b):**

- M2b implementation only consumes fields that pass M1.75b quality thresholds.
- Any missing required signal is tracked as catalog backfill dependency (Hardcover/Google Books) before production rollout.
- Contract is versioned in roadmap/task docs as sources evolve.

**Effort:** Large.

---

## Phase 2 — Buy & external search

| ID | Item |
|----|------|
| P2.1 | Buy links (Amazon, on request) |
| P2.2 | Tavily tier 2 (catalog miss) |
| P2.3 | Tavily discuss enrichment |

---

## Phase 3 — Background jobs (in-process)

`asyncio.create_task` after reply: `extract_taste_from_turn`, `catalog_backfill`, `infer_experiential_tags`, embed approved rows.

**Wiring priority:** After P1.1 and P1.4 stable.

---

## Phase 4 — Scale (post-beta)

ANN index, Redis/SQS, Postgres, multi-worker. Target ~100 concurrent users.

---

## Milestones (execution order)

| Milestone | Status | Includes | User sees | Exit criteria |
|-----------|--------|----------|-----------|---------------|
| **M1 — Trust** | ✅ **Done** | P0.*, list sync, rec dedupe guards, routing fixes | Reliable log/list/want/remove; no help walls | REGRESSION_CASES P0; 105 tests green |
| **M1.5 — Rec engine** | ✅ **Done** | **P1.4** (full pipeline) | Open-ended rec returns new diverse books; no edition spam; no read-list repeats | TW-REG-037–039c; `test_retrieve_pipeline.py` |
| **M1.75 — Catalog freshness** | Planned (**Next**) | **M1.75a** ingest foundation (Open Library first, provenance + extensible schema), **M1.75b** field-quality audit for M2b signals, named-title lookup path, on-demand backfill queue, publish date/source fields | Famous recent books are found; “latest <author>” no longer dead-ends | Top explicit-title hit rate target met; recent-title misses go to backfill instead of hard fail |
| **M2 — Taste pillars** | Planned | **P1.1** + P3 taste job wiring | “I hate horror” remembered across sessions | Pillar dislikes filter before top-k |
| **M2b — Experiential librarian** | Planned | **P1.5** (+ P1.5a proxy tags) | Recs match *feel* (oooomph); explanations cite experience not title overlap | Dostoevsky-style user gets introspective picks |
| **M3 — Catalog loop** | Planned | P1.2 + D3 approval queue (extends M1.75 pipeline) | Missing titles auto-added when source row complete | Backfill script + pending queue |
| **M4 — Complete beta** | Planned | P2.1 buy + P1.3 discuss blurbs | Find → want → buy flow | Buy links on request |
| **M5 — Latency hardening** | Planned (after quality milestones) | Latency-only fixes across intake/retrieve/recommend, caching, prompt/runtime trimming, asyncization | Same quality output, much faster responses | p95 latency target met with no recommendation quality regression |
| **M6 — Scale** | Post-beta | P4 | 20–100 users | ANN + external queue |

---

## Priority order (what to run next)

| Order | Deliverable | Milestone |
|-------|-------------|-----------|
| 1 | M1.75a Open Library ingest foundation (provenance + extensible schema) | M1.75 |
| 2 | M1.75b Experiential-signal field-quality audit (coverage/nulls/consistency) | M1.75 |
| 3 | P1.1 Ambient taste pillars | M2 |
| 4 | P3 Background taste extraction job | M2 |
| 5 | P1.5a Experience tags (proxy) | M2b |
| 6 | P1.5 Full experiential retrieve + works schema | M2b |
| 7 | P1.2 Missed-search log + backfill hardening | M3 |
| 8 | P2.1 Buy links | M4 |
| 9 | P2.2–2.3 Tavily | M4+ |
| 10 | M5 Latency-only fixes | M5 |
| 11 | P4 Scale | M6 |

---

## M1.75 implementation structure (M2b-aware)

### M1.75a — Open Library ingest foundation (build once, extend later)

**Goal:** Improve catalog freshness now without creating rework for experiential matching later.

**Requirements:**

- Open Library as initial source of truth for catalog expansion.
- Extensible schema to avoid destructive re-import later.
- Source provenance on every row (`source`, `source_id`, `source_priority`, `ingested_at`, `updated_at`).
- Recency fields available for “latest” queries (`publish_date`, `first_publish_year`).
- Named-title lookup path for explicit user asks (title + author).

**Data strategy:**

- Keep normalized core columns for retrieval/runtime.
- Preserve additional source fields in an extensible payload (`raw_source_json` or equivalent feature payload).
- Keep identifiers needed for later joins/backfills (ISBN10/13, OL work/edition ids, normalized title/author keys).

**Exit criteria:**

- Open Library import is running and merged into catalog without breaking current recommendation flow.
- Recent famous-title miss rate is measurably reduced.
- New rows have provenance + recency fields populated where available.

### M1.75b — Experiential-signal field quality audit (feeds M2b)

**Goal:** Use real imported data to decide which source fields can support “oooomph” matching.

**Audit outputs:**

- Field coverage report: present %, null %, and consistency for candidate experiential signals.
- Candidate mapping from source fields -> future M2b features.
- Gaps list requiring Hardcover/Google Books backfill.

**Candidate signals to evaluate:**

- Rich description/blurb quality
- Subject/theme granularity
- Series and character metadata
- Audience/reading-level hints
- Language/translation metadata
- Popularity/engagement proxies

**Exit criteria:**

- Written “M2b input contract” with selected upstream fields and expected quality bars.
- Backfill plan identified (if required) before adding new sources.

---

## M5 — Latency-only fixes (quality-first track)

**Principle:** We prioritize recommendation quality and trust first (M1.75 → M2 → M2b), then optimize speed **without degrading answer quality**.

**Scope (latency only):**

- Intake/planner fast path for common intents (`recommend`, `discuss`, `list`, `log_read`) with smaller prompts.
- Retrieve path optimization: reduce SQL scans, precomputed work-level candidate sets, tighter vector pool defaults.
- Recommend path optimization: lower token budget, shorter mandatory sections, avoid extra LLM hops.
- Response streaming + partial assembly so user sees progress earlier.
- Cache layers: per-user recent context cache, candidate pool cache, discuss context cache.
- Async/non-blocking post-reply tasks only (taste extraction/backfill stays off critical path).

**Guardrails:**

- No regression on diversity, read-list exclusion, or justification quality.
- Any latency change ships with regression tests + side-by-side quality checks.

**Suggested latency targets (to confirm):**

- p50 end-to-end recommendation: < 25s
- p95 end-to-end recommendation: < 45s
- discuss follow-up (no retrieve): < 12s p50

---

## Conflicts & resolutions (read before implementing)

| Conflict | Detail | Resolution |
|----------|--------|------------|
| **Post-top-k filters vs P1.4** | Current `filter_out_read_books` after top-k **causes empty recs** | **Replace** with pre-rank filtering in retrieve; remove or simplify post-LLM read filter to safety-net only |
| **Title dedupe vs work dedupe** | `dedupe_recommendation_ids` runs after LLM on 10 candidates | Move work dedupe to **retrieve**; keep post-LLM dedupe as backup only |
| **LLM picks vs deterministic top 3** | Full LLM id selection adds latency + edition mistakes | **P1.4d:** LLM writes copy for fixed ids OR picks only from top 10 |
| **P1.1 pillars vs session genre filter** | Both filter candidates | **Pillars** = every turn from `profile_json`; **genre hard filter** = only when user asks this turn; pillars applied at same pre-rank stage as avoid terms |
| **Runtime work dedupe vs P1.5 schema** | Two ways to collapse editions | P1.4 = runtime normalize-title dedupe; P1.5 = proper `works` table; no blocker |
| **Blend read embeddings include title** | Catalog embed text = title + author + 200 char desc | P1.4b: consider description-only blend or longer desc at embed time (optional follow-up ingest) |
| **M2 before M1.5** | Old roadmap had taste pillars before retrieval fix | **Reordered:** M1.5 first — broken retrieve makes pillars useless |

---

## Catalog ops (parallel track)

- [ ] Finish `init_db.py` for 300k `books_catalog.jsonl`.
- [ ] Verify `SELECT COUNT(*) FROM books` ≈ 300000.
- [ ] Add catalog provenance fields (`source`, `source_id`, `ingested_at`) for legal/audit clarity.
- [ ] Add recency fields (`publish_date`, `first_publish_year`) to support “latest” queries.
- [ ] (Post P1.4) Optional: re-embed with description-heavy text or work-canonical rows only.

---

## What we are not doing in beta

- Redis Streams / Postgres (until M5)
- 7b planner model
- Per-book log confirmation or taste survey
- User confirmation for taste pillars
- Full Tavily auto-add without approval
- Edition/translation choice during recommendation (D9 — only after user picks work)

---

## Handoff for new chat

> **M1.5 is done.** Implement **M1.75 (catalog freshness)** before M2/M2b per this doc.

Speak **English** in all user-facing docs and bot copy.
