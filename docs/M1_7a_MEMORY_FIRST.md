# M1.7a — Reading Memory First — implementation plan

**Last updated:** 2026-07-14 — Phases 1–4 ✅ · Phase **5.1 A+B+C ✅** (Telegram C smoke signed off; C+ recommend blurb polish in) → shelf enrich → **M1.7 playtest** → A.5. Details: [M1_7a_DISCUSS_SYNTHESIS.md](./M1_7a_DISCUSS_SYNTHESIS.md).

**Status:** Phase **4 ✅** via M1.696. Phase **5.1** discuss synthesis: **A ✅ B ✅ C ✅** → commit/push → shelf ingest → **M1.7 video playtest** → A.5 post-playtest → M1.696 Phase 5 polish optional.

**Related:** [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) § M1.7a; builds on **M1.68** (import + notes); Phase 4 in **M1.696**; Phase 5.1 = conversation quality; reframes **M1.7** playtest hypothesis.

**Prerequisite milestones:** M1.68 ✅ · **M1.696 Whisper** ← active (local Telegram polling) · **M1.67** (24/7 Telegram — optional, pre-playtest).

---

## Executive summary

After user interviews (n≈11), the strongest signal is **not** “help me discover new books in a 15k catalog.” Users already have books — they struggle to **remember**, **organize**, and **choose** from their own reading life.

**New positioning:**

> TomeWhisperer is a **personal reading memory** that helps you decide what to read next.

The default product job is **not** “recommend a book you’ve never heard of” (catalog discovery). It is **decision support**: *out of the books you already want to read, which fits you **today** — and why?*

Recommendations are an **output** of accumulated memory — not the product itself. The database is the source of truth; the LLM is the interface (ranking, explanation, conversation — **not** search or hallucinated history).

**What we are NOT doing in M1.7a:**

- Ripping out M1.6 hybrid retrieve (it becomes **fallback** when backlog is thin or user asks for something new)
- Big-bang schema rewrite (incremental migration from `read_list` / `want_list` + notes)
- New LangGraph nodes or multi-agent workflows
- Catalog expansion (M1.75d), M1.65 miss fallback polish, M1.6 golden-query backlog

---

## Locked product decisions (Phase 0)

| # | Decision |
|---|----------|
| **D21.1** | **Default “what should I read next?”** → choose from **user backlog** (want list + friend recs + notes) when backlog ≥ 3 titles. Catalog retrieve (M1.6) only when backlog is thin or user explicitly asks for something **new** / **from the catalog**. |
| **D21.2** | **Memory retrieval is SQL-first.** Never dump full read/want history into prompts. Pass ≤10–15 relevant rows to the LLM. |
| **D21.3** | **`reading_events` append-only log** is the long-term memory layer. M1.7a adds the table and writes events on import, log, whisper — without removing existing list tables. |
| **D21.4** | **Discuss operates on memory**, not only `book_ids_recommended`. Support: “Why did I save X?”, “Compare these from my want list”, “What did Fabio recommend?” |
| **D21.5** | **Whisper = memory event** — store sender, receiver, book, message, timestamp. Recipient can query friend recommendations later. |
| **D21.6** | **`find_book` frozen** — no new engineering beyond bugfixes (M1.69 sufficient). |
| **D21.7** | **M1.6 retrieve frozen** — no new embedding/rerank/decomposer investment until playtest shows retention. Existing path remains as Tier-4 discovery fallback. |
| **D21.8** | **Playtest hypothesis (M1.7)** shifts from rec quality → **“Would you be upset if your reading history disappeared?”** |
| **D21.9** | **Two-layer architecture:** (1) **Retrieval layer** — deterministic SQL + light scoring narrows backlog (~40–150 titles) to ≤15 candidates; (2) **Reasoning layer** — LLM ranks 1–3 and explains using **evidence**, not catalog search. |
| **D21.10** | **Retrieve evidence, not just titles.** Each candidate ships with structured evidence: `want_note`, friend whisper, similar loved read, DNF signals, catalog blurb when `book_id` known. LLM **organizes** evidence — does not invent reasons. |
| **D21.11** | **User relationship** is a **view** over list rows + notes + events (`BacklogCandidate` dataclass) — **no** new `user_books` table in M1.7a. |
| **D21.12** | **Best book for today** — current message mood/context (“mentally exhausted”, “want something light”) filters reasoning; not “best book ever” from backlog. |

Roadmap locked decision: **D21** in [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md).

---

## Problem

| Pain (interviews) | Today | Gap |
|-------------------|-------|-----|
| Remember what I read / wanted | `read_list`, `want_list`, custom rows | No unified event history; no “who recommended” |
| Remember **why** I saved or finished a book | `read_note`, `want_note` on import | Notes not used in decisions or discuss |
| Choose from backlog | Default rec → **catalog** M1.6 pipeline | Backlog ignored unless user phrases ask carefully |
| Friend recommendations | M1.696 planned as social share | Not stored as queryable memory |
| Abandoned / DNF books | `rating=2` possible on import | No `abandoned` shelf or event type |

---

## Goal

1. **Backlog-first decisions** — “What should I read next?” ranks books the user **already knows about**.
2. **Memory-aware discuss** — answer from SQL-backed context, not only last rec session.
3. **`reading_events` table** — capture imports, notes, friend recs, finishes, abandons.
4. **Whisper as memory input** — friend + reason persisted and retrievable.
5. **Reframe M1.7 playtest** — validate reading-life system of record, not catalog discovery.
6. **Metrics** — books imported, events created, backlog rec queries, 7-day return.

---

## Survey alignment (post-interview synthesis)

| Interview signal | M1.7a deliverable | Phase |
|------------------|-------------------|-------|
| Scattered lists (Notes, Goodreads, Libby) | Import already M1.68; **use imported data in decisions** | 1–2 |
| “Why I wanted this” context | Surface `want_note` / `read_note` in backlog rec + discuss | 2–3 |
| Choosing from backlog vs discovering | **Backlog-first recommend** | 1 |
| Who recommended a book | `friend_recommendations` + whisper events | 4 |
| Trusted network (Benny → Brandon) | Whisper stores reason; “what did X recommend?” | 4 |
| Where to get it (Brandon) | **No new work** — M1.69 frozen | — |
| Vibe match / catalog discovery | **Fallback only** when backlog insufficient | 1 |

**Deprioritized until retention signal:** catalog expansion (M1.75d), M1.65 DNA miss path, M1.6 validation golden polish, acquisition v2 (M4).

---

## Architecture philosophy

### Product framing: decision support, not discovery engine

| Old hero | New hero |
|----------|----------|
| All books → rank → recommend | User’s want list → **prioritize** → explain why |
| Competing with Goodreads / Amazon discovery | Competing with **backlog paralysis** and forgotten context |

M1.6 catalog retrieve remains **Tier 4 fallback** for “something new” — not deleted.

### Old default path (still exists as fallback)

```
User → intake → retrieve (BM25 + dense + rerank) → recommend → explain
```

### New default path (M1.7a) — two layers

```
User message (+ mood/context)
        │
        ▼
┌───────────────────────────────┐
│  Layer 1: memory_retrieve     │  SQL — deterministic
│  • want_list + want_note      │
│  • friend_recommendations     │
│  • read history + read_note   │
│  • optional light pre-score     │
└───────────────┬───────────────┘
                │ ≤15 BacklogCandidate (+ evidence each)
                ▼
┌───────────────────────────────┐
│  Layer 2: LLM decision engine │  rank 1–3 FOR TODAY
│  • cite evidence in reply     │  no catalog search
└───────────────┬───────────────┘
                │
     (if want < 3 OR "something new")
                ▼
        catalog retrieve (M1.6)
```

**Debug rule:** If a pick is wrong, ask: did **retrieval** pick bad candidates, or did **reasoning** rank poorly?

### `BacklogCandidate` (in-memory view — not a DB table)

Built by `fetch_backlog_candidates()` in `app/memory_retrieve.py`:

| Field | Source |
|-------|--------|
| `title`, `author`, `book_id` | `want_list` / `want_list_custom` |
| `status` | `want_to_read` |
| `added_at` | list row timestamp |
| `want_note` | `want_note` column |
| `friend_evidence` | `friend_recommendations` / whisper message (Phase 4) |
| `catalog_blurb` | `llm_pitch_snippet` / genres when `book_id` known |
| `read_memory_hooks` | loved/DNF titles + notes that match themes (SQL join, ≤5) |
| `evidence_lines` | flattened bullets for prompt (D21.10) |

This is the **user relationship** object — book + how the user relates to it — without a schema migration.

### Organic catalog growth (long-term — not M1.7a)

**Vision:** catalog grows from books users actually mention (read + want + whisper), not blind 5M ingest.

**M1.7a v1:** use existing `books_ol` when matched; **custom title rows** when not; pass notes + title/author to LLM.

**Deferred → M1.7c:** lazy enrichment queue — unknown title → fetch OL/metadata → store semantic profile. See § M1.7c below.

### Engineering rule

Before adding any feature, ask:

1. Does this help **capture** reading memory?
2. Does this help **retrieve** reading memory?
3. Does this help users **decide** from reading memory?

If no → defer.

### What we explicitly do NOT add

- New vector DB
- New recommendation agents or LangGraph nodes
- Catalog atom expansion
- Affiliate / marketplace integrations
- Embedding or reranker optimization work

---

## Current state vs target

| Layer | Shipped (M1.68) | M1.7a target |
|-------|-----------------|--------------|
| Read shelf | `read_list`, `read_list_custom` + `read_note` | Same + `reading_events` mirror |
| Want shelf | `want_list`, `want_list_custom` + `want_note` | Same + events |
| Friend rec | — | `friend_recommendations` |
| Abandoned | — | `status` or event `abandoned` (Phase 5 optional) |
| Recommend default | M1.6 catalog | Backlog-first |
| Discuss | Last `book_ids_recommended` | Memory queries |
| Whisper | Planned M1.696 | Memory event writer |

---

## Data model

### Phase 1 — `reading_events` (append-only)

```sql
CREATE TABLE reading_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_phone TEXT NOT NULL,
    book_id INTEGER,           -- catalog id when known
    custom_title TEXT,         -- when not in catalog
    custom_author TEXT,
    event_type TEXT NOT NULL,  -- see enum below
    event_text TEXT,           -- free-text reason / note / whisper message
    metadata_json TEXT,        -- optional: friend_phone, import_batch_id, rating
    created_at TEXT NOT NULL
);
```

**`event_type` enum (v1):**

| Type | When written |
|------|----------------|
| `imported` | Bulk paste (messy Notes, comma, checklist) |
| `added_to_tbr` | Want list add (import or chat) |
| `finished` | `log_read` |
| `abandoned` | DNF signal (import note or chat) |
| `note` | Standalone note update |
| `recommended_by_friend` | Whisper received |
| `discussion` | Optional: high-value discuss turn logged |

**Migration strategy:** Do **not** drop `read_list` / `want_list`. On each import/log/whisper, write list row **and** event. Backfill script: one `imported` / `note` event per existing `read_note` / `want_note` (optional Phase 0).

### Phase 4 — `friend_recommendations`

```sql
CREATE TABLE friend_recommendations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sender_phone TEXT NOT NULL,
    receiver_phone TEXT NOT NULL,
    book_id INTEGER,
    custom_title TEXT,
    custom_author TEXT,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL
);
```

Whisper handler writes here **and** `reading_events` on receiver.

### Future (post–M1.7a, only if validated)

Unified `user_books` with `status` (`read` | `reading` | `want_to_read` | `abandoned`) — migrate when event log proves stable. **Not in M1.7a scope.**

---

## Implementation phases

### Phase 0 — Docs + metrics scaffolding (½ session)

| Step | Task | File(s) |
|------|------|---------|
| 0.1 | Add D21 to roadmap; link this doc | `docs/PRODUCT_ROADMAP.md` |
| 0.2 | Log counters: `books_imported`, `events_created`, `backlog_rec_queries` | `app/observability.py` or interaction metadata |
| 0.3 | TW-REG stubs for backlog rec + memory discuss | `tests/REGRESSION_CASES.md` |

**Exit:** Roadmap + metrics hooks; no behavior change.

---

### Phase 1 — Backlog-first recommend (core pivot) ✅

> **Status:** ✅ **Complete** (2026-07-02) — backlog rec, evidence bundles, mood-aware ranking shipped; Telegram playtest validated.

**Purpose:** Invert default rec path without deleting M1.6. Implement **decision support** (D21.9–D21.12).

**Research gates 🔬** ([research/RESEARCH_GATES.md](../research/RESEARCH_GATES.md)):

- **Before step 1.1:** Run **G1** — `python research/scripts/run_e1_routing_eval.py --label baseline_pre_m17a` (saves `.json` + `.md`)
- **Before Phase 2:** **G2** ✅ — `post_phase1` E1 run (`research/results/e1_post_phase1.md`, 100% on n=10)
- **Before Phase 3:** **G3** ⬜ — E2 ablation TBD; waived for ship with documented thesis note

| Step | Task | File(s) |
|------|------|---------|
| 1.1 | `BacklogCandidate` dataclass + `fetch_backlog_candidates(user, limit=15)` — want + custom want, `want_note`, `added_at`, optional catalog blurb | `app/memory_retrieve.py` (new), `app/store.py` |
| 1.2 | `build_evidence_bundle(candidate, user)` — flatten `want_note`, friend rec, loved/DNF hooks into `evidence_lines` | `app/memory_retrieve.py` |
| 1.3 | `fetch_read_memory_context(user, limit=10)` — recent reads + notes + ratings for LLM contrast | `app/memory_retrieve.py` |
| 1.4 | `infer_recommend_mode(msg, profile)` → `backlog` \| `catalog` \| `read_history` | `app/memory_retrieve.py` |
| 1.5 | Heuristics: default `backlog` when want count ≥ 3 and vague “what next”; `catalog` when “something new”, genre/trope ask, or backlog < 3 | `app/nodes/intake.py` |
| 1.6 | Branch in `recommend_node`: backlog path passes candidates + evidence + read memory + **current user message** to LLM; **no** `retrieve_node` | `app/nodes/recommend.py`, `app/prompts.py` |
| 1.7 | Prompt: “Pick 1–3 for **today**; cite evidence bullets; say if note missing” | `app/prompts.py` |
| 1.8 | Copy: “You have N unread — here’s what fits based on your notes and recent reads” | `app/formatting.py` |
| 1.9 | Preserve M1.6 path for discovery / read-history / cold start | existing `retrieve_pipeline` |
| 1.10 | Tests: backlog ≥3 → no retrieve; evidence in prompt; explicit “new book” → retrieve | `tests/test_memory_recommend.py` |

**Routing matrix:**

| User message | Mode | Pipeline |
|--------------|------|----------|
| `What should I read next?` (want ≥ 3) | backlog | SQL → LLM rank |
| `What should I read from my backlog?` | backlog | SQL → LLM rank |
| `Recommend something new in sci-fi` | catalog | M1.6 retrieve |
| `Use my list of read books to recommend new ones` | read_history | M1.6 (existing TW-REG-004) |
| Cold start, want < 3, no reads | catalog | M1.6 |

**Exit criteria:**

- [x] User with 10+ want titles gets picks **from want list**, not catalog strangers
- [x] Reply **cites evidence** from `want_note` / friend rec when present (not invented prose)
- [x] Mood in message (“exhausted”, “something light”) influences pick
- [x] Explicit “something new” still hits M1.6
- [x] TW-REG-107 manual gate passes on CLI
- [ ] **G2:** `research/results/e1_post_phase1.json` — memory-source accuracy ≥ 85% — **✅ passed** (100% on n=10; expand `routing_gold.json` before thesis defense)

---

### Phase 2 — `reading_events` table + writers ✅

> **Status:** ✅ **Complete** (2026-07-02) — events written on import, log, add_want.

| Step | Task | File(s) |
|------|------|---------|
| 2.1 | Migration `reading_events` | `app/store.py` |
| 2.2 | `append_reading_event(...)` store API | `app/store.py` |
| 2.3 | Write events on: `import_reads`, `import_wants`, `import_both`, `log_read`, `add_want` | `action_runner.py`, `multi_book_log.py`, `want_list_log.py` |
| 2.4 | Import rows: `imported` + optional `note` from `read_note`/`want_note` | `app/onboarding.py` |
| 2.5 | Optional backfill from existing notes | `scripts/backfill_reading_events.py` |
| 2.6 | Tests | `tests/test_reading_events.py` |

**Exit criteria:**

- [x] Import 5 books → 5+ events in DB
- [x] Events queryable by user + book

---

### Phase 3 — Memory-aware discuss ✅

> **Status:** ✅ **Complete** (2026-07-02) — why-saved, compare backlog, DNF discuss, ordinal discuss; Suite 9E validated on Telegram.

| Step | Task | File(s) |
|------|------|---------|
| 3.1 | `classify_discuss_intent` → `last_rec` \| `memory_query` \| `compare_backlog` | `app/discuss_utils.py` |
| 3.2 | SQL fetchers: `get_want_note(title)`, `list_friend_recs(from_friend)`, `get_events_for_book` | `app/memory_retrieve.py` |
| 3.3 | Prompt: small memory context block (≤1500 tokens) | `app/prompts.py` |
| 3.4 | Intake heuristics: “why did I save”, “what did Fabio recommend”, “compare X Y Z from my want list” → discuss without retrieve | `app/nodes/intake.py` |
| 3.5 | Tests | `tests/test_memory_discuss.py` |

**Example queries (manual Suite 6):**

| Input | Expected |
|-------|----------|
| `Why did I add Chip War?` | Answer from `want_note` / event |
| `Compare East of Eden and Brothers Karamazov from my want list` | Compare using notes + catalog blurbs if available |
| `What books has Fabio recommended?` | List from `friend_recommendations` (after Phase 4) |

**Exit criteria:**

- [x] Discuss answers from DB notes without new catalog rec
- [x] Ordinal discuss on last rec still works (TW-REG-070–072 regression)

---

### Phase 4 — Whisper as memory (align M1.696) ✅

> **Status:** **4.2 ✅** (2026-07-13) — `friend_recommendations` + friend-rec discuss + list footers. See [M1_696_WHISPER.md](./M1_696_WHISPER.md) Phase 4.2.

| Step | Task | M1.696 phase | Status |
|------|------|--------------|--------|
| 4.1 | Want list add on “Add to TBR” from whisper | **4.1** | ✅ |
| 4.2 | On redeem: insert `friend_recommendations` + `reading_events` (`recommended_by_friend`) | **4.2** | ✅ |
| 4.3 | `want_note` or event_text = whisper message | **4.2** | ✅ (via 4.1 want_note) |
| 4.4 | Discuss query “what did [name] recommend” — `list_friend_recs()` | **4.2** | ✅ |
| 4.5 | Tests + TW-REG (140–151, Suite 10) | **4.2** | ✅ |
| 4.6 | Read/want list footers (Actions / Browse Memory) | **4.2.6** | ✅ |

**Depends on:** M1.696 Phase 4.1 ✅ — redeem callback live.

---

### Phase 5.1 — Discuss synthesis (conversation quality) ← **ACTIVE (playtest next)**

> **Status (2026-07-14):** Phase **A ✅** + **B ✅** + **C ✅** (code). Telegram C smoke → playtest → A.5. Checkpoint: [M1_7a_DISCUSS_SYNTHESIS.md](./M1_7a_DISCUSS_SYNTHESIS.md).

| Phase | Deliverable | Effort / status |
|-------|-------------|-----------------|
| **A** ✅ | Rich read context in discuss payload; backlog note+catalog merge; justify routing + TBR guards | done (`1c6b2df`) |
| **B** ✅ | Prompt rebalance — sub-modes, friend-rec list, unlogged-read guard; playtest signed off | done (`afae5ec`) |
| **C** ✅ | Cross-book contrast picker + Preferred fit anchors + goldens | done 2026-07-14 |
| **Playtest** | M1.7 — validate memory-first UX **before** ranking investment | — |
| **A.5** | **Tiered read evidence ranking** (post-playtest) — A/B/C tiers, catalog in scoring | ~0.5–1 session |

**Playtest gate:** Ship **A + B + C**. A.5 waits for playtest feedback — do not block getting eyes on the product.

**Exit (playtest):** Discuss synthesizes notes + catalog + read history well enough to validate direction. **Exit (A.5):** Whole finished library represented in read-fit ranking.

---

### Phase 5 — Mood filters + abandoned shelf (P1 stretch) ⏸

> **Status:** ⏸ **Paused** — optional stretch; resume after M1.696 if time before playtest.

| Step | Task | File(s) |
|------|------|---------|
| 5.1 | `abandoned` event on DNF import/chat (Q8 rating=2) | import + `log_read` |
| 5.2 | Query: “What books did I abandon?” | memory discuss |
| 5.3 | **Structured pre-filter** before LLM: length, fiction/nonfiction, “no horror”, vacation/commute keywords in message | `memory_retrieve.py` |
| 5.4 | “Which unread books fit my mood for something light?” — filter + evidence-aware rank | backlog rec |

**Exit:** Optional for M1.7 playtest v1; Phase 1 passes mood via LLM only; Phase 5 adds deterministic filters.

---

### Phase 6 — Playtest gate + regression ⏸

> **Status:** ⏸ **Paused** — finalize after M1.696 Whisper lands (demo steps 6–7).

| Step | Task |
|------|------|
| 6.1 | Update M1.7 demo script (roadmap § M1.7) — memory-first steps |
| 6.2 | Suite 6 in `tests/REGRESSION_CASES.md` |
| 6.3 | Welcome copy reorder: Import → Decide from backlog → Discuss → Whisper → Find |
| 6.4 | Full `pytest -q` + manual CLI on `+15559999xxx` |

**M1.7 demo script (revised):**

| Step | User action | Expected |
|------|-------------|----------|
| 1 | `/start` | Welcome — memory-first framing |
| 2 | Paste read + want lists (annotated) | Import confirmation + notes saved |
| 3 | `What should I read next?` | Picks from **want list**, cites notes |
| 4 | `Why did I save [title]?` | Discuss from memory |
| 5 | `Recommend something completely new in [genre]` | M1.6 catalog path (fallback demo) |
| 6 | Whisper to friend with reason | Friend sees TBR + reason stored |
| 7 | Friend: `What did [name] recommend?` | Memory query |
| 8 | `help me find #1` | M1.69 find_book (unchanged) |

---

## Recommendation strategy (detailed)

**Priority order (D21.1):**

1. **Existing backlog** (want list + notes + evidence bundle)
2. **Friend recommendations** (whisper / `friend_recommendations`)
3. **Previous reading patterns** (read list + `read_note` + ratings — contrast, not full dump)
4. **Catalog discovery** (M1.6 hybrid retrieve)

**Layer 1 (retrieval) responsibilities:**

- SQL fetch want list (≤15 candidates)
- Attach evidence per candidate (D21.10)
- Optional lightweight pre-score (recency, has note, friend flag)
- Never pass full 200-book history

**Layer 2 (LLM) responsibilities:**

- Rank 1–3 candidates **for the current turn** (D21.12)
- Explain using **evidence lines** — organize, don’t invent
- Compare tradeoffs (“lighter after dense nonfiction”)
- Admit missing notes honestly

**LLM must NOT:**

- Be source of truth for what user read
- Search the catalog on backlog path
- Receive full read/want history

---

## Discuss architecture (detailed)

**GOOD (memory discuss):**

- “Compare these three books from my want list.”
- “Why did I add this book?”
- “What books has Fabio recommended?”
- “What did I abandon because it was too dense?”

**BAD (avoid):**

- Running full recommend pipeline before every discuss turn
- Discuss only anchored to last catalog rec when user asks about their backlog

**Context assembly (evidence bundle example):**

```text
Candidate: River of Doubt — want list, added 2026-06-18
Evidence:
  ✓ want_note: Fabio said it would scratch the same itch as Endurance
  ✓ similar loved: Endurance (read, rating 5)
  ✓ catalog: adventure nonfiction, Amazon expedition
Current turn: "I'm mentally exhausted — something engaging but not dense"
```

Pass to LLM: “Pick 1–3 for **today**; cite evidence.”

---

## Success metrics (M1.7 playtest)

| Metric | How measured |
|--------|----------------|
| Books imported | Count per user session |
| Books tracked (read + want) | List row counts |
| Memory events captured | `reading_events` count |
| Backlog rec queries | `recommend_mode=backlog` in interactions |
| Discuss on memory | `discuss_intent=memory_query` |
| Whispers sent | M1.696 counter |
| 7-day return | User sends any message D+7 |

**Do NOT optimize (pre-retention):**

- Recommendation accuracy vs golden catalog queries
- Catalog coverage %
- Atom/trope enrichment quality

---

## Playtest interview questions (revised hypothesis)

**Validate:**

- Did you import your reading history?
- Did you add books to your backlog?
- Did you save friend recommendations (whisper)?
- Did TomeWhisperer help you choose from books you **already knew about**?
- Would you be annoyed if your reading history disappeared?

**Do NOT center:**

- “Were the three catalog picks good?”

---

## Frozen / deferred work

| Item | Action |
|------|--------|
| M1.6 validation backlog | **Freeze** |
| M1.75d catalog 100k | **Freeze** |
| M1.65 catalog miss DNA path | **Lower priority** — post-playtest |
| M1.69 find_book | **Freeze** (maintain only) |
| M4 acquisition v2 | **Defer** |
| M2 taste pillars in retrieve | **Defer** until memory retention proven |
| Embedding / reranker tuning | **No new investment** |
| **M1.7c lazy book enrichment** | **Defer** — post-playtest; see below |
| Replace `books_ol` with user-only catalog | **No** — keep OL for discovery fallback + metadata |

**Keep using M1.6 as fallback** — do not delete code.

---

## M1.7c — Lazy book enrichment (deferred, post–M1.7a)

**Problem:** Custom / unknown titles on want list lack catalog blurbs and genres; backlog LLM relies on notes + title only.

**Vision (aligned with organic catalog growth):**

```
User mentions unknown title
  → saved to want_list (custom) or matched to books_ol
  → if no catalog match / thin metadata:
        enqueue enrichment (OL search, metadata, optional embed)
  → store profile on book row for future evidence bundles
```

**Not in M1.7a** — playtest validates memory UX first. Trigger: retention signal or backlog rec quality blocked by missing metadata.

**Effort:** Medium (1–2 sessions post-playtest).

---

## Dependencies & execution order

```
M1.68 ✅ (Phases 1–9 + polish)     ─┐
M1.7a Phases 1–3 ✅                ─┼─► M1.696 (active) ─► M1.67 (optional) ─► M1.7 playtest
M1.68b Goodreads CSV                   ─── optional, post-M1.7 or on user request
```

| Order | Milestone | Notes |
|-------|-----------|-------|
| 1 | **M1.68** ✅ (Phases 1–9) | Memory **capture** |
| 2 | **M1.7a** Phases 1–3 ✅ | Backlog rec + events + memory discuss — **paused** |
| 3 | **M1.696** Whisper | **4.2 ✅** — friend memory complete; **5.1** A+B done → **C next** |
| 4 | **M1.67** Oracle deploy *(optional)* | 24/7 Telegram — [M1_67_ORACLE_DEPLOY.md](./M1_67_ORACLE_DEPLOY.md) |
| 5 | **M1.7** playtest | Memory hypothesis |
| 6 | **M1.7c** lazy enrichment | **Active** → [POST_PLAYTEST_ROADMAP.md](./POST_PLAYTEST_ROADMAP.md) |
| 7 | M1.65, M1.75d, M2 | Parking / frozen until capture compounds |

**Effort estimate:** M1.7a Phases 1–4 ✅ done. **Phase 5.1** A+B ✅; **~1 session left for C**, then playtest. Legacy Phase 5 (mood filters) remains optional stretch.

---

## Regression guards

| ID | Scenario |
|----|----------|
| TW-REG-107 | Post-import `Use my list of read books…` → M1.6 read-history path |
| TW-REG-106 | Post-import `What should I read next?` → **backlog** after M1.7a |
| TW-REG-070–072 | Ordinal discuss + find_book unchanged |
| TW-REG-079–108 | M1.68 import suite unchanged |
| New Suite 6 | Memory-first playtest script (Phase 6) |

---

## Exit criteria (M1.7a done)

- [x] Default “what next” with ≥3 want books → backlog picks, no catalog retrieve
- [x] `reading_events` populated on import and log
- [x] “Why did I save X?” answered from stored notes
- [x] M1.6 path still works for explicit discovery asks
- [ ] M1.7 demo script (revised) passes on CLI + Telegram *(after M1.696)*
- [x] `pytest -q` green
- [x] Roadmap + REGRESSION_CASES updated
- [x] Whisper friend-rec memory (`friend_recommendations`) — **M1.696 Phase 4.2 ✅**
- [x] Discuss synthesis (notes + catalog + read history) — **M1.7a Phase 5.1** A+B+C ✅ (Telegram C smoke / playtest remaining)

---

## Open questions (resolve during implementation)

| # | Question | Default |
|---|----------|---------|
| Q1 | Show notes in list output? | **No** for v1 (store only); revisit if playtest asks |
| Q2 | Merge `read_note` into `reading_events` only, or dual-write indefinitely? | **Dual-write** through M1.7 |
| Q3 | Backlog rec uses catalog blurbs for want-list catalog matches? | **Yes** — fetch `llm_pitch_snippet` when `book_id` known; custom titles use notes only until M1.7c |
| Q4 | Phase 5 abandoned shelf in v1? | **Nice-to-have** — events only if time |
| Q5 | Separate global “all users’ books” catalog? | **No for M1.7a** — per-user lists + shared `books_ol`; cross-user dedupe → M1.7c+ |

---

## Related documents

- [M1_68_ONBOARDING.md](./M1_68_ONBOARDING.md) — import + notes (capture layer)
- [M1_696_WHISPER.md](./M1_696_WHISPER.md) — whisper UX (memory input)
- [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) — pre-playtest archive
- [POST_PLAYTEST_ROADMAP.md](./POST_PLAYTEST_ROADMAP.md) — **active** capture / distribution milestones (incl. M1.7c)
- [tests/REGRESSION_CASES.md](../tests/REGRESSION_CASES.md) — manual + automated guards
