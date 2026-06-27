# M1.7a — Reading Memory First — implementation plan

**Last updated:** 2026-06-25 — Post–interview synthesis; pivot before **M1.7** friend playtest.

**Related:** [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) § M1.7a (D21); builds on **M1.68** (import + notes); informs **M1.696** Whisper; reframes **M1.7** playtest hypothesis.

**Prerequisite milestones:** M1.68 ✅ · **M1.67** (24/7 Telegram — in progress) · M1.696 Whisper (can overlap Phase 4).

---

## Executive summary

After user interviews (n≈11), the strongest signal is **not** “help me discover new books in a 15k catalog.” Users already have books — they struggle to **remember**, **organize**, and **choose** from their own reading life.

**New positioning:**

> TomeWhisperer is a **personal reading memory** that helps you decide what to read next.

Recommendations are an **output** of accumulated memory — not the product itself. The database is the source of truth; the LLM is the interface (conversation, summarization, extraction, explanation).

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

### Old default path (still exists as fallback)

```
User → intake → retrieve (BM25 + dense + rerank) → recommend → explain
```

### New default path (M1.7a)

```
User → intake → memory_retrieve (SQL) → small candidate set → LLM rank/explain → reply
                      ↓ (if backlog < 3 OR explicit "something new")
                 catalog retrieve (M1.6) — unchanged
```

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

### Phase 1 — Backlog-first recommend (core pivot)

**Purpose:** Invert default rec path without deleting M1.6.

| Step | Task | File(s) |
|------|------|---------|
| 1.1 | `fetch_backlog_candidates(user, limit=15)` — want list + custom want, join `want_note`, order by `added_at` DESC | `app/memory_retrieve.py` (new), `app/store.py` |
| 1.2 | `infer_recommend_mode(msg, profile)` → `backlog` \| `catalog` \| `read_history` | `app/memory_retrieve.py` |
| 1.3 | Heuristics: default `backlog` when want count ≥ 3 and msg is vague “what next”; `catalog` when “something new”, genre/trope ask, or backlog < 3 | `app/nodes/intake.py` |
| 1.4 | `recommend_from_backlog_node` or branch in `recommend_node`: pass ≤10 candidates + notes to LLM; **no** `retrieve_node` | `app/nodes/recommend.py`, `app/prompts.py` |
| 1.5 | Copy: “You have N unread books — here’s what I’d pick based on your notes and recent reads” | `app/formatting.py` |
| 1.6 | Preserve M1.6 path for `recommend something vibe-wise like my reads`, query-led asks, cold start (empty backlog) | existing `retrieve_pipeline` |
| 1.7 | Tests: backlog ≥3 → no retrieve call; explicit “new book” → retrieve | `tests/test_memory_recommend.py` |

**Routing matrix:**

| User message | Mode | Pipeline |
|--------------|------|----------|
| `What should I read next?` (want ≥ 3) | backlog | SQL → LLM rank |
| `What should I read from my backlog?` | backlog | SQL → LLM rank |
| `Recommend something new in sci-fi` | catalog | M1.6 retrieve |
| `Use my list of read books to recommend new ones` | read_history | M1.6 (existing TW-REG-004) |
| Cold start, want < 3, no reads | catalog | M1.6 |

**Exit criteria:**

- [ ] User with 10+ want titles gets picks **from want list**, not catalog strangers
- [ ] Explicit “something new” still hits M1.6
- [ ] TW-REG-107 manual gate passes on CLI

---

### Phase 2 — `reading_events` table + writers

| Step | Task | File(s) |
|------|------|---------|
| 2.1 | Migration `reading_events` | `app/store.py` |
| 2.2 | `append_reading_event(...)` store API | `app/store.py` |
| 2.3 | Write events on: `import_reads`, `import_wants`, `import_both`, `log_read`, `add_want` | `action_runner.py`, `multi_book_log.py`, `want_list_log.py` |
| 2.4 | Import rows: `imported` + optional `note` from `read_note`/`want_note` | `app/onboarding.py` |
| 2.5 | Optional backfill from existing notes | `scripts/backfill_reading_events.py` |
| 2.6 | Tests | `tests/test_reading_events.py` |

**Exit criteria:**

- [ ] Import 5 books → 5+ events in DB
- [ ] Events queryable by user + book

---

### Phase 3 — Memory-aware discuss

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

- [ ] Discuss answers from DB notes without new catalog rec
- [ ] Ordinal discuss on last rec still works (TW-REG-070–072 regression)

---

### Phase 4 — Whisper as memory (align M1.696)

| Step | Task | File(s) |
|------|------|---------|
| 4.1 | On whisper redeem: insert `friend_recommendations` + `reading_events` (`recommended_by_friend`) | `app/whisper.py` (M1.696) |
| 4.2 | Want list add on “Add to TBR” from whisper | existing M1.696 plan |
| 4.3 | `want_note` or event_text = whisper message | store |
| 4.4 | Discuss query “what did [name] recommend” | Phase 3 fetcher |
| 4.5 | Tests + TW-REG | `tests/test_whisper_memory.py` |

**Depends on:** M1.696 Whisper implementation; can ship Phase 1–3 before Whisper if M1.696 slips.

---

### Phase 5 — Abandoned shelf + mood-from-backlog (P1 stretch)

| Step | Task | File(s) |
|------|------|---------|
| 5.1 | `abandoned` event on DNF import/chat (Q8 rating=2) | import + `log_read` |
| 5.2 | Query: “What books did I abandon?” | memory discuss |
| 5.3 | “Which unread books fit my mood for something light?” — filter backlog by note keywords + LLM | backlog rec refinement |

**Exit:** Optional for M1.7 playtest v1; include if time permits.

---

### Phase 6 — Playtest gate + regression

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

1. **Existing backlog** (want list + notes)
2. **Friend recommendations** (whisper / friend_recommendations)
3. **Previous reading patterns** (read list tropes — light SQL, not full M1.6 unless thin)
4. **Catalog discovery** (M1.6 hybrid retrieve)

**LLM responsibilities:**

- Rank and explain ≤10 backlog candidates
- Compare tradeoffs (“lighter read after heavy nonfiction”)
- Summarize why user saved each book

**LLM must NOT:**

- Be source of truth for what user read
- Receive full 200-book history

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

**Context assembly:**

```text
Candidate 1: East of Eden — added 2026-06-18
Reason: Fabio recommended after you finished Dune

Candidate 2: Brothers Karamazov — added 2026-06-10
Reason: You wanted a heavier classic
```

Pass to LLM: “Help user decide.”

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

**Keep using M1.6 as fallback** — do not delete code.

---

## Dependencies & execution order

```
M1.68 ✅ (Phases 1–9 + polish)     ─┐
M1.67 deploy (Oracle)              ─┼─► M1.7a Phases 1–3 ─► M1.696 (Phase 4) ─► M1.7 playtest
M1.68b Goodreads CSV                   ─── optional, post-M1.7 or on user request
```

| Order | Milestone | Notes |
|-------|-----------|-------|
| 1 | **M1.68** ✅ (Phases 1–9) | Memory **capture** (messy paste + chat notes + welcome) |
| 2 | **M1.67** Oracle deploy | 24/7 Telegram — [M1_67_ORACLE_DEPLOY.md](./M1_67_ORACLE_DEPLOY.md) |
| 3 | **M1.7a** Phases 1–3 | Memory **retrieval** + backlog rec + discuss |
| 4 | **M1.696** Whisper | Memory **input** from friends |
| 5 | **M1.7** playtest | Memory hypothesis |
| 6 | M1.65, M1.75d, M2 | Only after retention signal |

**Effort estimate:** M1.7a Phases 1–3 ≈ **2–4 focused sessions**. Phase 4 ties to M1.696 (1–2 sessions). Phase 5 optional.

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

- [ ] Default “what next” with ≥3 want books → backlog picks, no catalog retrieve
- [ ] `reading_events` populated on import and log
- [ ] “Why did I save X?” answered from stored notes
- [ ] M1.6 path still works for explicit discovery asks
- [ ] M1.7 demo script (revised) passes on CLI + Telegram
- [ ] `pytest -q` green
- [ ] Roadmap + REGRESSION_CASES updated

---

## Open questions (resolve during implementation)

| # | Question | Default |
|---|----------|---------|
| Q1 | Show notes in list output? | **No** for v1 (store only); revisit if playtest asks |
| Q2 | Merge `read_note` into `reading_events` only, or dual-write indefinitely? | **Dual-write** through M1.7 |
| Q3 | Backlog rec uses catalog blurbs for want-list catalog matches? | **Yes** — fetch `llm_pitch_snippet` when `book_id` known |
| Q4 | Phase 5 abandoned shelf in v1? | **Nice-to-have** — events only if time |

---

## Related documents

- [M1_68_ONBOARDING.md](./M1_68_ONBOARDING.md) — import + notes (capture layer)
- [M1_696_WHISPER.md](./M1_696_WHISPER.md) — whisper UX (memory input)
- [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) — execution sequence
- [tests/REGRESSION_CASES.md](../tests/REGRESSION_CASES.md) — manual + automated guards
