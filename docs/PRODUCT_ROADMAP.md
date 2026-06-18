# TomeWhisperer Product Roadmap (v0.4 beta)

Living plan for post–300k-catalog work. **English.** No Redis in beta; SQLite only; Ollama `qwen2.5:14b` for planner and recommend/discuss.

**Last updated:** 2026-06-18 — **M1.6 steps 1–4 shipped**; **M1.6 validation in progress** (audience gate v0 shipped). **Next:** finish **M1.6 validation + M1.75f + M1.6f** → **M1.65** catalog miss. Handoff block at § end.

---

## Locked decisions (from product discussion)

| # | Topic | Decision |
|---|--------|----------|
| D1 | **Taste pillars (likes/dislikes)** | **Auto-apply on first signal** — no confirmation prompt. Extract tropes/genres/themes/authors from the first mention; persist silently; never block chat. |
| D2 | **Multi-book log** | **All in one reply** — single bot message: “All X books were added to your read list.” User can `list` read books separately. No per-book confirmation. |
| D3 | **Catalog backfill** | **Auto-ingest when Goodreads row is complete**; if any required field missing → **manual approval queue** (human reviews before embed). |
| D4 | **Models** | **`qwen2.5:14b`** for planner (intent) and recommend/discuss — no 7b split in beta. |
| D5 | **Storage / queue** | **SQLite** for beta. **No Redis Streams** — use Python **async background tasks** until ~100 users forces external queue. |
| D6 | **Acquisition links** | **v0 before M1.7 playtest:** $0 deep links (Libby, Kindle/Amazon, Audible, Spotify audiobooks) appended to recs and on explicit ask — wire `ENABLE_PURCHASE_LINKS=1` + `app/purchase_links.py`. **v2 after playtest (M4):** APIs (eBay, Google Books pricing, AbeBooks), format prefs, Tavily URL resolution. |
| D15 | **Onboarding / first message** | **Dual value prop on first contact** (`/start` or empty profile): (1) find your next read, (2) find where to get a book. Offer optional list import so cold-start users aren't blank-slate. |
| D16 | **List import (POC)** | **Paste / CSV only** — iPhone Notes, comma lists, Goodreads CSV export. Reuse `title_list_parse.py` → batch `log_read` / `add_want`. **No** Goodreads profile scrape or OAuth in POC. |
| D17 | **Why-user-likes capture** | On `log_read`, persist optional **why they liked it** (free text or extracted aspects) per book → feeds retrieval (M2+) and explainability in rec blurbs. **Not** a survey — capture from natural chat (“I loved X because…”). |
| D7 | **Tavily** | Tier 2 after local Goodreads lookup; discuss enrichment after routing stable. **No** immediate auto-add everything to catalog from web. |
| D8 | **Rec retrieval** | Filter **before** top-k; one row per **work** in candidate pool; read/want excluded early; titles **not** in search query text. |
| D9 | **Edition vs work** | Recommendations surface **works**; edition/translation choice only after user commits to a title. |
| D10 | **Retrieval-first matching** | **Search stack does matching; LLM explains.** Filters → hybrid dense+sparse → rerank → Qwen gets only top 3 short pitches. No Neo4j in beta; SQLite + in-process indexes. |
| D11 | **Audience vs grade level** | No school **grade_level** field. Use **`target_audience`** (MG / YA / Adult), **`structural_complexity`**, and **`content_intensity`** (clean → gritty) for tone/complexity gates. |
| D12 | **Catalog metadata source** | Batch enrichment from **OL description + cleaned subjects** (legal). Optional LLM synthesis when text is thin; **no** Goodreads scrape. Gutenberg full-text trope mining deferred post-beta. |
| D13 | **POC friend beta (20–50)** | **$0 paid APIs** until concept proven. **15k catalog** for build/test; **100k** after POC (M1.75d). Enrichment = **local Ollama batch** (Lane A); Tavily/search/Hardcover = post-POC tiers in M2b contract §8. Tags are **retrieval hooks**, not ground truth, in POC copy. |
| D14 | **Zero-result catalog miss** | Never show raw “book not found.” **Try local title match first** → on miss, **local Qwen** decomposes missing book into tropes/audience/pacing (canonical trope list) → **M1.6 hybrid search** on DNA, not title → transparent transition copy. **Log** misses for ingest priority. **No** runtime web ingest or Tavily on miss in POC. **Discuss** deep-dive on missing titles deferred. |
| D18 | **Structured rec query (prototype “oh shit”)** | On every **recommend** turn, decompose the user message into **anchor book** (optional), **emphasized tropes/themes** (canonical M1.75c list), **constraints** (pacing, audience, setting/region as BM25 tokens), and **avoid**. Anchor **in catalog** → load enrichment → **intersect** with user-emphasized facets (e.g. “psychological depth *as seen in* C&P”). Anchor **missing** → same decomposer as catalog-miss (shared with M1.65). **No anchor** → read-list trope/theme profile blob. Feeds BM25 + dense + reranker — not a single free-text `rec_want` paragraph alone. |
| D19 | **Reader modes (bidirectional affinity)** | Retrieval gates are **mode-aware**, not global blocklists. Infer **`reader_mode`** from read list + user message (+ optional profile). **Adult literary:** block juvenile; downrank licensed-IP tie-ins when profile is standalone literary. **Franchise entry:** uprank + lock to franchise canon / entry volumes when user asks “where do I start with LOTR/Star Wars” or read list clusters in that IP. **Genre cluster:** fantasy-heavy reads → fantasy uprank. **MG / parent shopping:** promote juvenile/MG; do **not** apply adult literary filters. **No** Lexile/grade fields (D11). |

### Prototype path (survey-informed, 2026-06)

```
✅ M1.75a ingest → ✅ M1.75b audit → ✅ M1.75c enrichment → ✅ init_db_ol --append (~15k enriched rows)
→ ✅ M1.6 steps 1–4  (enrichment in DB, query decompose, BM25+RRF, rerank + locked explain)
→ ⏳ M1.6 validation  (golden queries, anchor parse, CLI playtest — TW-REG)
→ ⏳ M1.75f catalog audience/IP tags + juvenile hygiene (data layer for D19)
→ ⏳ M1.6f reader mode engine (bidirectional audience + franchise + genre affinity)
→ M1.65  catalog miss fallback     (missing titles — Ben, Omar; powers vibe on custom reads)
→ M1.68  onboarding + list import  (turn-1 holy shit — Elisa, Omar, Alex)
→ M1.69  acquisition links v0      (second beat after good pick — Brandon, Melissa, Elisa, Benny)
→ M1.7   friend playtest           (full prototype — 20–50 users)
→ M1.75d catalog growth → M2 taste pillars → M2b franchise series graph → M4 acquisition v2
```

### Survey-informed value (`problem_discovery_questions.xlsx`, n≈11)

**Holy-shit hierarchy (what users actually said):**

| Priority | Job | Survey signal | Milestone |
|----------|-----|---------------|-----------|
| **1** | Recs that match **vibe**, not tag neighbors | Elisa: “can’t find anything actually similar vibe-wise”; DNF = wrong tone/weight | **M1.6 + M1.6f** |
| **2** | Bot **remembers** what I read (even if not in catalog) | Scattered tracking (Notes, Libby, Goodreads); custom `Unknown` reads break taste | **M1.65** → **M1.68** |
| **3** | **Where to get it** after I pick | Brandon, Gina, Omar, Elisa — friction is post-decision | **M1.69** |
| **4** | **Where to start** in huge worlds | Fabio — research on fantasy/Russian canon entry points | **M1.6f-lite** → **M2b** |
| **5** | Trusted network effect | Benny asks Brandon; bot must feel like friend who knows you | **M2** (`read_why`, pillars) |

**Not validated in this cohort (still roadmap):** parent/MG shopping, household sub-profiles — build in **D19** but do not prioritize ahead of Elisa/Brandon jobs until playtest expands.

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
| ✅ P0.6 | **Playtest quick wins (2026-06)** | Stricter title match + custom log on weak hit; `llm_pitch_snippet` from JSONL in rec prompt; blurb sanitization; intro count fix; list/rec incremental CLI streaming; no “scored well” fallback copy |
| ✅ M1.6.1 | **Enrichment in `books_ol`** | `books_ol_enrichment.py`, `init_db_ol --append` → tropes/themes/`search_text_blob`/pitches in SQLite (**14,991** rows) |
| ✅ M1.6.2 | **Structured query decompose (P1.7d)** | `rec_query_decompose.py` → `retrieve_query_blob`; rules + optional Ollama (`REC_QUERY_DECOMPOSE_LLM`) |
| ✅ M1.6.3 | **Hybrid retrieve (P1.7a)** | `bm25_retrieve.py` — BM25 + dense + RRF; `HYBRID_RETRIEVE=1` on OL catalog |
| ✅ M1.6.4 | **Cross-encoder rerank (P1.7b)** | `reranker.py` — recall ~30 → rerank top 3; **`BAAI/bge-reranker-v2-m3`** via ModelScope (local cache); locked explain path |
| ✅ | **Reranker + embedding warmup** | `warmup_models.py`, `chat_cli.py` / server load models at startup (not mid-turn) |
| ✅ | **Locked-rec streaming (CLI)** | `rerank_locked` path uses `explain_recommendations_stream` — tokens during “Writing your picks…” (not blocking JSON) |

| ✅ M1.6.5 | **Audience gate v0** | `audience_filter.py` — adult read list blocks juvenile rows in retrieve (refactor to D19 reader modes in M1.6f) |
| ✅ M1.75e | **Catalog hygiene (partial)** | `catalog_hygiene_ol.py`, picture-book prune, dupes, canonical seeds |

**Test baseline:** **222** pytest tests passing (last run 2026-06-18). See `tests/REGRESSION_CASES.md` (TW-REG-062–067).

---

## Known gaps / partial (do not treat as done)

| Issue | Status after M1.5 |
|-------|-------------------|
| Ambient taste pillars (`profile_json.taste`) | **Open** → M2 |
| Read ratings unused in taste blend | **Open** → M2/M2b |
| Catalog `works` vs `editions` schema | **Open** → M2b |
| Experiential “oooomph” facets | **Open** → M2b |
| Enriched `embed_text` loaded into SQLite | ✅ **Done** (`init_db_ol --append`) |
| Tropes/themes/`search_text_blob` in runtime retrieve | ✅ **Done** (M1.6 step 1 + pool columns) |
| Hybrid BM25 + vector + RRF | ✅ **Done** (M1.6 step 3) |
| Cross-encoder rerank (top ~30 → top 3) | ✅ **Done** (M1.6 step 4; `BAAI/bge-reranker-v2-m3`) |
| Structured query decompose / `retrieve_query_blob` | ✅ **Done** (M1.6 step 2) |
| Recommend LLM picks from full pool (OL path) | ✅ **Fixed** — rerank locks top 3; LLM **explains only** |
| `llm_pitch_snippet` / tropes in SQLite | ✅ **Done** — `catalog_pitches.py` DB-first |
| Vibe/trope retrieval quality (golden queries) | **Partial** — pipeline shipped; **M1.6 validation + M1.6f** open |
| Reader modes (bidirectional audience/franchise) | **Partial** — adult-literary juvenile block shipped; franchise uprank + parent/MG modes → **M1.6f** |
| Catalog audience/IP mis-tags (juvenile as Adult) | **Partial** — retrieve gate mitigates; full re-tag → **M1.75f** |
| Anchor parse (`like The Martian` → catalog hit) | **Partial** — greedy regex; **Da Vinci Code** works; **C&P not in 15k** |
| Enrichment trope noise (`fish-out-of-water` ~38%) | **Known** — M1.75c POC; demote or re-enrich post-playtest |
| Tier C rows (empty tropes, high `avg_rating`) | **Known** — skews dense top-k; dedupe prefers enriched on tie |
| User profile as retrieval query (“next read”) | **Partial** — read-list profile blob (P1.7c); full pillars → M2 |
| Zero-result / missing-title graceful fallback | **Open** → **M1.65** (next milestone) |
| `missing_books` observability log | **Open** → M1.65 |
| First-message welcome + dual value prop | **Open** → **M1.68** |
| List import (paste / Goodreads CSV) | **Open** → **M1.68** |
| Acquisition / where-to-get links on recs | **Open** → **M1.69** |
| **Why user liked a book** (per-read reasons → retrieval) | **Open** → **M2** (D17) + **M2.5** |

**Fixed in playtest quick wins (2026-06):** Dune→Road to Dune wrong log; “scored well” blurbs; intro count mismatch; redundant title in blurb; list/rec no CLI streaming.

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

### Retrieval-first pipeline (target runtime — D10)

Matching happens **before** the 14B model; Qwen only writes friendly copy for a tiny, pre-ranked set.

```
[User message / profile blob]
     → decompose_rec_query (P1.7d): anchor?, emphasize_tropes[], constraints, avoid
     → hard filters (read/want, avoid, audience, pacing when available)
     → hybrid search: dense(embed_text) + BM25(search_text_blob / tropes / themes)
     → reciprocal rank fusion (RRF)
     → cross-encoder rerank (~30 candidates → top 3–5)
     → Qwen: llm_pitch_snippet + rationale only
```

**Principle:** Cross-encoder + BM25 are milliseconds–~1s on M3; they replace asking Qwen to “pick from the catalog.” Intake/planner latency is a separate track (M5).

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

**Superseded for matching quality by:** **M1.6 / P1.7** (hybrid + rerank). P1.4 guardrails remain; do not regress read/want exclusion or work dedupe.

---

### P1.7 Hybrid retrieval (M1.6)

See **§ M1.6 — Hybrid retrieval** for full spec (P1.7a–d: BM25 + dense + RRF, cross-encoder rerank, **structured query decompose**, profile-blob open rec).

**Effort:** Medium–large (3–4 focused sessions after M1.75c).

---

### P1.8 Catalog miss fallback (M1.65)

See **§ M1.65 — Zero-result catalog fallback**. Implement **after M1.6**; detailed workflow and API design when starting this milestone.

**Effort:** Medium (1–2 sessions after M1.6).

---

### P1.9 Onboarding & list import (M1.68)

**Problem:** Playtest users arrive with existing read queues (Libby holds, Notes app lists, Goodreads history) but the bot starts cold unless they manually log book-by-book.

**Goal (D15, D16):** First contact sets expectations; optional bulk import seeds read/want lists for immediate recommendations.

**Includes:**

- Welcome on `/start` or first message when profile has no reads and no prior turns.
- Dual-mode copy: **discover next read** vs **find where to get a book** (links ship in M1.69).
- **Import v0:** paste plain text / comma-separated titles → batch `log_read` or `add_want` via `title_list_parse.py`.
- **Import v0b:** Goodreads library export CSV (`Title`, `Author`, `Exclusive Shelf` → read vs want).
- Single confirmation reply: “Added N books to your read list” (D2 batch style).

**Out of scope (POC):** Goodreads OAuth, profile URL scrape, automatic Libby hold placement.

**Depends on:** Existing batch log/want ops (P0.1). Independent of M1.6 but best validated after retrieval quality is live.

**Effort:** Small–medium (1–2 sessions).

---

### P1.10 Acquisition links v0 (M1.69)

**Problem:** Survey participants (Brandon, Melissa, Elisa, Ben, Martin, Benny) hit friction **after** choosing a title — Kindle vs Libby wait times, physical hunt, audiobook path. Recommendations without a “where to get it” step feel incomplete.

**Goal (D6 v0):** Close the loop on every recommendation; $0 deep links only (D13).

**Includes:**

- Enable `ENABLE_PURCHASE_LINKS=1`; extend `app/purchase_links.py` + `app/utils.py`.
- **Auto-append** link block under top 3 recs (not only on explicit ask).
- Per-title deep links (URL-encoded title + ISBN when available):
  - **Libby:** `https://libbyapp.com/search/library/all?query={title}`
  - **Kindle / Amazon:** affiliate-tagged search or `/dp/{isbn13}` (`AMAZON_AFFILIATE_TAG`)
  - **Audible** + **Spotify Audiobooks:** search URLs
  - **Apple Books:** search URL (optional)
  - **Public domain:** Gutenberg / Standard Ebooks search when `first_publish_year` heuristic matches
- On `discuss` / ordinal pick: links for referenced title.
- On `add_want` success: optional “want links for this one?”
- Update `prompts.py` capabilities when links enabled (stop blocking buy-link mentions).

**Out of scope (v0 → M4 v2):** Live Libby availability, eBay Browse API, Google Books pricing, AbeBooks API, Tavily URL fetch, persisted format preference (“I only read audiobooks”).

**Depends on:** Catalog rows with `title`, `author`, `isbn13` in `books_ol`. Ship after M1.65 so missing-title flows still get DNA-rec + links on alternatives.

**Effort:** Small (1 focused session; scaffolding exists).

---

### P1.1 Ambient taste extraction (D1)

**Goal:** Persist likes/dislikes from first mention; session constraints stay per-turn only.

**Current state:** `profile_json` = `pending_log_read` only. Genre/avoid filters = **this message**, not stored.

**Target `profile_json.taste`:** likes/dislikes (genres, authors, themes, tropes) + `taste_footer` + **structured profile** (see **§ M2 — Structured user profile**): `preferred_tropes`, `avoid_tropes_or_triggers`, `preferred_elements`, `disliked_elements`, `pacing_preference`, `profile_query_blob`.

**Integration:** `build_read_taste_context()` + retrieve/rec prompts read pillars; `downrank_candidates()` / M1.6 pre-filters apply stored dislikes **before** hybrid search.

**Depends on:** P1.4 + **M1.6** (pillars feed BM25 tokens and reranker query text).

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

**M2b input contract (from M1.75b + M1.75c):**

- M2b consumes **M1.75c** fields where present: `tropes`, `themes`, `pacing`, `target_audience`, `structural_complexity`, `content_intensity`, experiential tags derived from same batch.
- M2b implementation only consumes fields that pass M1.75b quality thresholds.
- Any missing required signal is tracked as catalog backfill dependency (Hardcover/Google Books) before production rollout.
- Contract is versioned in roadmap/task docs as sources evolve.

**Effort:** Large.

---

## Phase 2 — Acquisition & external search

| ID | Item | When |
|----|------|------|
| P2.1a | Acquisition links **v0** (deep links: Libby, Amazon/Kindle, Audible, Spotify) | **M1.69** — before playtest |
| P2.1b | Acquisition links **v2** (eBay used, Google Books pricing, AbeBooks, format prefs, Tavily URLs) | **M4** — after playtest feedback |
| P2.2 | Tavily tier 2 (catalog miss) | M4+ |
| P2.3 | Tavily discuss enrichment | M4+ |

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
| **M1 — Trust** | ✅ **Done** | P0.*, list sync, rec dedupe guards, routing fixes | Reliable log/list/want/remove; no help walls | REGRESSION_CASES P0; **198** tests green |
| **M1.5 — Rec engine** | ✅ **Done** | **P1.4** (full pipeline) | Open-ended rec returns new diverse books; no edition spam; no read-list repeats | TW-REG-037–039c; `test_retrieve_pipeline.py` |
| **M1.75 — Catalog freshness** | ✅ **Done** (re-embed) | **M1.75a** ✅, **M1.75b** ✅, **M1.75c-POC** ✅ (14,980/15,000), **`init_db_ol --append`** ✅, **M1.75d** 50k–100k (post-playtest) | Famous titles findable; POC-ready metadata for hybrid search | 15k enriched in JSONL + `books_ol`; ready for M1.6 |
| **M1.6 — Hybrid retrieval** | **✅ Shipped** (validate) | **P1.7a–d** in repo; reranker `BAAI/bge-reranker-v2-m3` | CLI rec with `CATALOG_SOURCE=openlibrary` | Golden queries + friend-style playtest; p95 retrieve+rerank acceptable on M3 |
| **M1.75f — Catalog audience & IP tags** | **⏳ In progress** | Rules re-enrich: `target_audience`, `structural_complexity`, `content_intensity`; `work_origin` / `franchise_key`; juvenile series blocklist; reload DB | Fewer mis-tagged juvenile rows; franchise rows discoverable | Hygiene script run; TW-REG adult-literary batch → no MG in top 3 |
| **M1.6f — Reader mode engine (D19)** | **⏳ Next** | `infer_reader_mode()`; bidirectional audience; franchise up/down-rank; genre-cluster affinity; complexity floor from read list | Literary list → no *Star Wars* tie-in; “start LOTR” → entry volume; parent ask → MG promoted | TW-REG franchise-entry + parent/MG cases; refactor `audience_filter.py` |
| **M1.65 — Catalog miss fallback** | Planned (**after M1.6f**) | **P1.8** zero-result pipeline: title match → Qwen destructure → trope hybrid search + transition UX | Custom/missing reads power vibe recs (Elisa job) | Named missing title → recs + `missing_books` log |
| **M1.68 — Onboarding & import** | Planned (**prototype gate**) | **P1.9** welcome message (D15), paste/CSV list import (D16), cold-start batch log | New user knows two modes; can paste 5–20 books in one message | `/start` or first msg → welcome; paste list → N books on read/want list |
| **M1.69 — Acquisition links v0** | Planned (**prototype gate**) | **P2.1a** Libby + Kindle/Amazon + Audible + Spotify deep links on every rec | Every pick shows where to get it; “where can I get #2?” works | Links on top-3 recs; `ENABLE_PURCHASE_LINKS=1`; no raw “can't buy yet” on playtest path |
| **M1.7 — Friend playtest** | Planned (**after M1.69**) | Laptop-hosted CLI/Telegram, 20–50 users, live logs, `missing_books` → ingest backlog | **Full prototype loop:** import → recommend → acquire | Demo script (§ M1.7) passes; majority “would use again” |
| **M2 — Taste pillars** | Planned (after M1.7 or parallel late playtest) | **P1.1** + P3 taste job wiring + **structured user profile** for retrieve (preferred/avoid tropes & elements, pacing, profile query blob for open-ended rec) | “I hate horror” remembered; “next read” works without a crisp query | Pillar dislikes filter before top-k; profile blob drives M1.6 when user has history |
| **M2.5 — Taste follow-up UX** | Planned (after M2) | **P1.6** taste-reply routing + discuss/justify last picks | “Why I enjoyed X” connects to last recs, not auto–new search | User answers taste follow-up → discuss on prior picks; optional “search again” |
| **M2b — Experiential librarian** | Planned | **P1.5** (+ P1.5a proxy tags); **franchise series graph** (`series_id`, reading order) | Recs match *feel*; “start here in Middle-earth” with canon sequence | Fabio entry-point golden cases; Dostoevsky-style user gets introspective picks |
| **M3 — Catalog loop** | Planned | P1.2 + D3 approval queue (extends M1.75 pipeline) | Missing titles auto-added when source row complete | Backfill script + pending queue |
| **M4 — Complete beta** | Planned | **P2.1b** acquisition v2 + P1.3 discuss blurbs | Smarter buy/used links; format-aware channel picks | eBay/Google Books or playtest-driven channel priority |
| **M5 — Latency hardening** | Planned (after M1.6 + M2) | Intake/planner fast paths, smaller prompts, caching, pool/scan tuning, streaming — **not** a substitute for M1.6 hybrid retrieve | Same quality, faster **whole turn** (intake + rec) | p95 targets met; no quality regression vs M1.6 baseline |
| **M6 — Scale** | Post-beta | P4 | 20–100 users | ANN + external queue |

---

## Priority order (what to run next)

**Value order (survey-backed):** vibe match → catalog miss → import → links → playtest → taste → series graph.

| Order | Deliverable | Milestone |
|-------|-------------|-----------|
| 1 | ~~M1.6 steps 1–4~~ ✅ Shipped | M1.6 |
| 2 | **M1.6 validation** — golden queries, `verify_m16_step3.py`, CLI playtest (TW-REG) | M1.6 |
| 3 | **M1.75f** — catalog audience/IP tags + juvenile hygiene + DB reload | M1.75f |
| 4 | **M1.6f** — reader mode engine (D19): bidirectional audience, franchise, genre, complexity floor | M1.6f |
| 5 | **M1.65** — catalog miss fallback (P1.8) | M1.65 |
| 6 | **M1.68** — onboarding welcome + list import + optional “who is this for?” | M1.68 |
| 7 | **M1.69** — acquisition links v0 (Libby, Kindle/Amazon, Audible, Spotify) | M1.69 |
| 8 | **M1.7** — friend playtest (20–50) — **prototype release** | M1.7 |
| 9 | **M1.75d** — grow catalog 50k–100k from playtest miss list | M1.75d |
| 10 | P1.1 ambient taste pillars + `read_why` (D17) | M2 |
| 11 | P3 background taste extraction job | M2 |
| 12 | P1.6 taste follow-up routing | M2.5 |
| 13 | Franchise **series graph** + reading order (Hardcover/Google optional) | M2b |
| 14 | P1.5 full experiential retrieve + works schema | M2b |
| 15 | P1.2 missed-search log + backfill hardening | M3 |
| 16 | P2.1b acquisition v2 + Tavily | M4 |
| 17 | M5 latency-only fixes (after quality baseline locked) | M5 |
| 18 | P4 scale (ANN, external queue) | M6 |

<details>
<summary>Completed / deferred items (reference)</summary>

| Order | Deliverable | Milestone |
|-------|-------------|-----------|
| — | ~~M1.75a–c, init_db_ol~~ ✅ | M1.75 |
| — | M1.6 hardening (anchor parse) — largely done; keep golden cases current | M1.6 |
| — | Household sub-profiles (`profile_id`) — only if playtest shows shared accounts | M3+ |

</details>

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

- Written **M2b input contract:** [docs/M2B_INPUT_CONTRACT.md](./M2B_INPUT_CONTRACT.md) (reviewer sign-off in §11).
- Backfill plan identified (if required) before adding new sources.

### M1.75c-POC — Offline catalog enrichment ($0, 15k, friend beta)

**Goal:** Good-enough structured fields to prove **retrieval + taste UX** with 20–50 users — not maximum metadata accuracy.

**POC lane (locked — D13):** **Lane A** only: local Ollama batch on title + author + description + cleaned subjects. No Tavily, no paid search, no Goodreads scrape. See [M2B_INPUT_CONTRACT.md](./M2B_INPUT_CONTRACT.md) §0, §4, §8 for paid upgrade options after POC.

**Batch pipeline (run once per 15k catalog version):**

- Prerequisite: `clean_books_catalog_ol.py` → `init_db_ol.py` (baseline embed).
- Script: `scripts/enrich_catalog_ol.py` (to implement) — JSONL or DB columns + `enrichment_source: ollama_poc_v1`.
- Re-embed after enrichment (`init_db_ol.py --append` or embed-only pass).

**Output schema** (on `books_ol` or sidecar JSONL merged on load):

| Field | Use |
|-------|-----|
| `target_audience` | Hard filter (MG / YA / Adult) — replaces grade level (D11) |
| `structural_complexity` | Light / Moderate / Dense |
| `content_intensity` | Clean / Moderate / Gritty |
| `pacing` | fast-paced / moderate / slow-burn |
| `tropes` | Standardized tags → BM25 + graph-free trope overlap |
| `themes` | Broader motifs → BM25 |
| `llm_pitch_snippet` | 2–3 sentences → **LLM context only** at recommend |
| `search_text_blob` | title + author + tropes + themes + subjects → **BM25 index** |
| `embed_text` (synthetic) | `"A {pacing} {audience} … tropes … Summary: {pitch}"` → dense vector |

**Rules:**

- Classify **from OL text provided**; constrained trope vocabulary (~100 tags).
- Treat tropes/pacing/audience as **soft retrieval hooks** in bot copy for POC.
- Track `enrichment_source` + `enrichment_version` per contract.

**POC exit criteria:**

- 200-row spot sample: ≥85% valid JSON; 20 famous titles directionally OK.
- Full 15k batch completes on M3 (time acceptable).
- Trope-style test queries beat dense-only baseline (manual OK for POC).

**Post-POC (M1.75c-full):** Optional Lane C gold-slice search enrichment; ≥90% Tier A coverage — see contract §8.

### M1.75d — Catalog growth 50k–100k (after M1.7 playtest, $0 ingest)

**Goal:** Broader coverage for post-POC users — **not required** for first 20–50 friend send.

**When:** After **M1.7 playtest** validates core loop and **`missing_books` log** shows which titles hurt most. Finish **M1.6 → M1.65 → M1.68 → M1.69** on **15k** first; expand catalog from prioritized miss list, not blind scale.

**How (free):**

```bash
python scripts/ingest_openlibrary.py --max-works 100000 --resume
python scripts/clean_books_catalog_ol.py
python scripts/init_db_ol.py --append
# Re-run M1.75c-POC (or full) on expanded JSONL
```

**Ops at 100k:** Re-embed ~6–7× 15k CPU time; brute-force vector OK for &lt;20 users; tune `VECTOR_CANDIDATE_POOL` or plan ANN (M6) if recommend latency slips.

**Goal (quality):** Avoid “first N search results” bias when growing toward 100k.

**Approaches (legal, pick one or combine):**

- **API gates:** `edition_count` ≥ threshold, minimum subject count, English fiction genre include/exclude on ingest.
- **OL bulk dumps:** language + edition density + subject richness filters (80/20 quality catalog).
- **Second pass:** classics / pre-1990 ingest without blocking recent-fiction slice.

**Exit criteria:** Holdout read-list benchmark improves vs 15k slice; fewer “famous missing title” reports.

### Catalog cutover checklist (do not forget)

- [x] `python scripts/ingest_openlibrary.py` → `data/books_catalog_ol.jsonl` (~15k rows)
- [x] **`python scripts/init_db_ol.py --append`** — 14,991 rows with `search_text_blob`
- [x] M1.6 step 1 — enrichment columns in `books_ol` (`books_ol_enrichment.py`)
- [x] M1.6 step 2 — `decompose_rec_query` → `retrieve_query_blob` (`rec_query_decompose.py`)
- [x] M1.6 step 3 — BM25 + dense + RRF (`bm25_retrieve.py`, `retrieve_pipeline.py`)
- [x] M1.6 step 4 — cross-encoder rerank + locked explain (`reranker.py`, `explain_recommendations`)
- [x] Reranker local cache — `BAAI/bge-reranker-v2-m3` via ModelScope; `scripts/warmup_models.py`
- [ ] M1.6 **validation** — golden queries on CLI; `python scripts/verify_m16_step3.py --known-anchors`
- [ ] **M1.75f** — audience/IP re-tag + juvenile blocklist; `hygiene_catalog_ol.py` + `init_db_ol --append`
- [ ] **M1.6f** — reader mode engine (`app/reader_mode.py` or extend `audience_filter.py`); TW-REG franchise + parent cases
- [ ] M1.65 catalog miss fallback (P1.8) — **after M1.6f**
- [ ] **M1.68** onboarding welcome + list import (paste / Goodreads CSV)
- [ ] **M1.69** acquisition links v0 (`ENABLE_PURCHASE_LINKS=1`, Libby/Kindle/Audible/Spotify)
- [ ] M1.7 friend playtest — **only after M1.68 + M1.69** (full prototype loop)
- [ ] M1.75d 100k ingest prioritized from playtest misses
- [x] `python scripts/catalog_field_audit.py` → `data/m1_75b_field_audit.json`
- [ ] Review and sign off [docs/M2B_INPUT_CONTRACT.md](./M2B_INPUT_CONTRACT.md) §11
- [ ] Validate with `CATALOG_SOURCE=openlibrary` on a test phone (re-log reads against OL ids)
- [ ] Holdout benchmark via `scripts/eval_holdout_recs.py` + your read-list JSON
- [ ] **Remove `CATALOG_SOURCE` flag and dual-table routing** after cutover; retire `books` Goodreads slice
- [ ] Document final source policy in README

---

## M2.5 — Taste follow-up UX (after M2)

**Problem:** Recommend `follow_up` may ask “why you enjoyed…” but the next user reply is routed to **new recommend**, not a deeper tie to the picks already shown.

**Goal:** When the user explains taste (e.g. why they loved *The Martian*), **discuss/justify the last recommendations** against that taste — do not auto-run a fresh catalog search unless they ask.

**Includes (P1.6):**

- Detect taste-reply turns (after bot invited enjoyment / why-you-liked follow-up).
- Route to **discuss** (or justify-prior-pick) using last `book_ids_recommended` + read-list context.
- Feed explanation into **M2 pillars** when present (not only one-turn `rec_query`).
- Constrain recommend `follow_up` prompts to actions the router can fulfill (e.g. “tell me more about #2”, not open-ended taste asks unless M2.5 is live).
- Optional explicit “search again with this taste” only on user request.

**Depends on:** M2 (persistent taste pillars).

**Before:** M2b (experiential matching builds on stable taste + conversation UX).

**Exit criteria:** User answers “why I enjoyed X” → bot explains fit of last 2–3 picks; no surprise full re-rec unless requested.

---

## M1.6 — Hybrid retrieval (P1.7)

**Problem:** Dense embeddings alone miss exact trope keywords (“enemies-to-lovers”, “found family”) and force the 14B model to compensate. Free-text `rec_want` alone cannot express **which facet** of an anchor book matters (“psychological depth *as seen in* Crime and Punishment”, not “anything like C&P”).

**Goal:** Implement D10 + **D18** on SQLite catalog — retrieval-first matching with **structured query decomposition** so the prototype delivers the “oh shit, it gets what I mean” moment.

### P1.7a — Hybrid search (dense + sparse) ✅ Shipped

| Step | Detail |
|------|--------|
| Sparse | BM25 over `search_text_blob` + standardized `tropes` / `themes` |
| Dense | Existing MiniLM vectors on **synthetic `embed_text`** (M1.75c) |
| Merge | **Reciprocal Rank Fusion (RRF)** on top ~50 from each channel |
| Pre-filter | Same as today: read/want exclusion, `rec_avoid`, audience/pacing when fields exist (D11) |
| Query input | **`retrieve_query_blob`** from P1.7d (not raw `rec_want` alone) |

### P1.7b — Cross-encoder rerank ✅ Shipped

- Stage 1: hybrid → top **~30** candidates (`RETRIEVE_RECALL_TOP_K=30`).
- Stage 2: **`BAAI/bge-reranker-v2-m3`** (ModelScope, cached under `~/.cache/modelscope/`) scores **`retrieve_query_blob`** vs pitch + `search_text_blob` → top **3**.
- Recommend node: LLM **explains fixed ids** (`explain_recommendations` / stream); no id selection from pool when `rerank_locked`.
- **Env:** `RERANKER_ENABLED=1`, `RERANKER_DOWNLOAD_SOURCE=modelscope`, `MODELSCOPE_RERANKER_MODEL=BAAI/bge-reranker-v2-m3`. Warmup at CLI/server start via `warmup_models.py`.

### P1.7c — Open-ended / “surprise me” without a query ✅ Shipped (read-list fallback)

When the user names **no anchor book** and **no emphasized trope/facet**, build **`retrieve_query_blob`** from read-list enrichment:

- Aggregate **tropes / themes / pacing / audience** from catalog read books (weight `loved` &gt; `liked` when ratings present).
- Optional weak channel: mean read-list embedding blend (existing `taste.py`).
- When **M2** ships: merge `preferred_tropes`, `avoid_tropes`, `profile_query_blob` — same pipeline shape.

### P1.7d — Structured rec query decompose (prototype gate) ✅ Shipped

**Separate JSON LLM step on recommend turns** (`decompose_rec_query`) — not folded into intake planner. Output (tropes ⊆ M1.75c canonical list):

| Field | Purpose |
|-------|---------|
| `anchor` | `{ title, author? }` — reference book user named |
| `emphasize_tropes` | User-requested facets mapped to canonical tags |
| `emphasize_themes` | Broader motifs user asked for |
| `constraints` | `pacing`, `target_audience`, `setting_regions[]` (BM25 tokens on subjects/description until M2b `setting_region`) |
| `avoid_tropes` / `free_text` | Session avoid + unmappable nuance |

**Three branches:**

```
User message
  → decompose_rec_query()
  → if anchor in catalog: load books_ol enrichment → INTERSECT with emphasize_* (facet emphasis, not full clone)
  → elif anchor named but missing: same decomposer as M1.65 (shared module) → trope DNA search
  → else: read-list trope/theme aggregate (P1.7c)
  → retrieve_query_blob → P1.7a + P1.7b
```

**Example golden paths (must pass before M1.7):**

- “Psychological depth as seen in Crime and Punishment” → picks strong on `moral-ambiguity` / psychological tags; not random literary neighbors.
- “Historically inclined and suspenseful like Da Vinci Code but set in Latin America, Africa, or Asia” → thriller/historical DNA + region tokens in BM25/rerank.
- “Recommend from my reads” (no anchor) → read-list profile blob drives search.
- Adult literary read list (e.g. *Animal Farm*, *Demon Copperhead*) → **no** juvenile / early-reader picks (TW-REG-067).
- “Where do I start with Lord of the Rings / Star Wars?” → franchise entry uprank (M1.6f); full reading order → M2b.
- “Books for my 8-year-old” → MG promoted, adult literary blocked (M1.6f).

**Does not include (v1):** UI trope picker; `setting_region` as structured DB column (BM25 free-text OK); want-list as positive taste signal; full series reading-order graph (M2b).

**Depends on:** M1.75c enriched catalog in SQLite; M2 improves blind rec and persistent avoid pillars but **P1.7d + P1.7c read fallback ship in M1.6**.

**Does not include:** Neo4j / Graph RAG (trope graph = tag overlap + BM25 for beta); Gutenberg pipelines.

**Exit criteria:**

- [x] Code shipped: `decompose_rec_query`, BM25+RRF, rerank, locked explain + stream path.
- [ ] Trope-explicit and **anchor-facet** test queries beat M1.5 dense-only on holdout slice (golden playtest).
- [x] `decompose_rec_query` golden JSON cases covered in pytest.
- [x] Recommend prompt ≤3 books × short pitch; no LLM id selection from full pool when `rerank_locked`.
- [ ] p95 retrieve+rerank stage acceptable on M3 at 15k rows (brute force OK until M6 ANN).

---

---

## M1.75f — Catalog audience & IP tags (data layer for D19)

**Problem:** Open Library rows often mis-tag juvenile / licensed-IP books as generic `Adult`. Retrieve-only heuristics (`audience_filter.py`) mitigate but cannot fix bad catalog DNA at scale.

**Goal:** Enrich and hygiene the **catalog**, not just runtime filters.

**Includes:**

| Field | Values | Source |
|-------|--------|--------|
| `target_audience` | Middle Grade / Young Adult / Adult | Rules + `catalog_rules_enrich.py` (expand juvenile signals) |
| `structural_complexity` | Light / Moderate / Dense | Rules from description/subjects |
| `content_intensity` | Clean / Moderate / Gritty | Rules |
| `work_origin` | `standalone` / `series` / `licensed_ip` | Title/subjects heuristics (`Star Wars`, `media tie-in`, etc.) |
| `franchise_key` | optional slug (`middle_earth`, `star_wars`, …) | Rules + manual seed list |

**Hygiene:**

- Extend `is_picture_board_book` / juvenile series blocklist (*My Weird School*, *Royal Diaries*, *What Grandmas Do Best*, …).
- Re-run `scripts/hygiene_catalog_ol.py` → `init_db_ol.py --append`.

**Exit criteria:**

- Spot-check: mis-tagged juvenile rows reduced in JSONL + DB.
- TW-REG adult-literary batch → no MG in top 3 after M1.6f modes wired.

**Effort:** Small (1 session + batch runtime). **Does not** require paid APIs.

---

## M1.6f — Reader mode engine (D19)

**Problem:** One-size filters fail real users: literary adults need juvenile **blocked**; franchise newcomers need IP **promoted**; parents need MG **promoted**. Survey #1 job is vibe match (Elisa); Fabio’s franchise-entry pain is narrower but acute.

**Goal:** **`infer_reader_mode(read_list, user_msg, profile?)`** drives bidirectional retrieve affinity — not global blocklists.

### Reader modes

| Mode | Triggers | Retrieve behavior |
|------|----------|-------------------|
| `adult_literary` | Dystopian/literary reads; dense/gritty profile; explicit “adult” | Block juvenile; downrank `licensed_ip` when not franchise-entry intent |
| `adult_genre` | Sci-fi/fantasy cluster without franchise ask | Genre/trope uprank; moderate IP tolerance |
| `franchise_entry` | “Where do I start with…”, named universe, one franchise book logged | Uprank `franchise_key`; prefer `series` position 1 / entry volumes; copy: “start here” |
| `mg_reader` | “Middle grade”, child age in message, child profile | Promote MG; block adult literary grit |
| `parent_shopping` | “For my kid”, books-for-child phrasing | Promote MG/juvenile; M2 adds `interaction_context` |
| `neutral` | Empty list, vague ask | Light adult default; clarify in follow-up |

### Implementation (POC)

- Refactor `app/audience_filter.py` → mode-aware gates in `retrieve_pipeline.py`.
- Extend `decompose_rec_query` / rules for franchise-entry + explicit audience constraints.
- Complexity/intensity **floor** from read-list enrichment (Gurnah-class literary weight).
- Golden cases in `tests/REGRESSION_CASES.md` + `test_audience_filter.py`.

**Franchise reading order (full):** deferred to **M2b** (`series_id`, `series_position`, canonical order — optional Hardcover/Google per M2B contract §8).

**Exit criteria:**

- Literary 6-book CLI batch → Bradbury/Gurnah-class picks; no *Star Wars* unless franchise mode.
- “Start Lord of the Rings” → entry volume in top 3 (best available catalog row).
- Parent/MG ask → juvenile promoted (when tested).

**Depends on:** M1.75f catalog tags (recommended); M1.6 validation baseline.

---

## M1.65 — Zero-result catalog fallback (P1.8) — after M1.6f

**Problem:** With a 15k slice, users will name books **not in `books_ol`** (e.g. *A Court of Thorns and Roses*). Today: custom read or weak rec — feels like a dead end, not “understands the vibe.”

**Goal (D14):** Turn catalog misses into **conceptual matching** — pivot from title lookup to trope/audience/pacing search over the local library.

**Scope for POC ($0):**

| In scope | Out of scope (later) |
|----------|----------------------|
| **recommend** when anchor book missing | **discuss** deep-dive on missing catalog title |
| **log_read** when title missing (note + optional DNA-rec) | Runtime Tavily / web ingest on miss |
| Single module: `resolve_catalog_miss(title, author?, user_msg)` | Auto-add hallucinated rows to `books_ol` |

### P1.8a — Catalog miss resolver (engineering — design in implementation pass)

**Flow:**

```
User names book B
  → store.search_books_by_title_author (existing)
  → if confident hit: standard retrieve + rec / log
  → else: call local Qwen via **shared `decompose_rec_query`** (same module as M1.6 P1.7d)
        { transition_text, extracted_tropes[], target_audience, pacing, emphasize_themes[], constraints }
        tropes ⊆ M1.75c canonical list
  → M1.6 hybrid_search(retrieve_query_blob)  # not title
  → reply = transition_text + top 3 pitches from catalog
  → append to missing_books log (SQLite table or data/missing_books.jsonl)
```

**Log read path:** Acknowledge miss; **custom read** (quick-win default when title match not confident). **M1.65 adds:** optional DNA-based rec in same reply + `missing_books` log entry.

**Want list path (M1.65):** Same resolver — weak/missing title → honest “not in catalog” + optional similar picks; never silently log wrong edition.

**UX rules:**

- Transparent: “Not in my catalog yet” — never fake a catalog hit.
- Still useful: always surface **3 in-library** alternatives when user wanted recs.
- Tone: “I know what makes it great” = grounded in extracted tropes, not over-claiming plot facts.

### P1.8b — Observability

- Log every miss: `title`, `author`, `extracted_tropes`, `timestamp`, `phone` (hashed if needed).
- Playtest deliverable: sorted miss list → **M1.75d** ingest priorities.

**Depends on:** **M1.6** (hybrid search + **`decompose_rec_query`** shared module); **M1.75c** on enough rows for BM25 to matter.

**Implementation note:** Full workflow and engineering decisions are documented **when M1.6 is complete** (this milestone is queued, not specced line-by-line yet).

**Exit criteria:**

- User: “I loved [missing title], what’s next?” → transition + 3 relevant in-catalog picks.
- User: “I finished [missing title]” → custom read or confident catalog hit — never wrong edition (e.g. Dune → Road to Dune).
- User: “add [missing title] to want list” → honest miss + optional alternatives (M1.65).
- `missing_books` log populated during playtest; zero “Book not found” dead ends.

---

## M1.6 — follow-ups deferred from playtest quick wins

Items surfaced in CLI playtest that **M1.6** (or adjacent work) should complete:

| Item | Milestone | Notes |
|------|-----------|-------|
| Persist `llm_pitch_snippet`, `tropes`, `themes`, `search_text_blob` in `books_ol` | **M1.6** | Replace JSONL sidecar (`catalog_pitches.py`) |
| BM25 + hybrid retrieval for vibe asks (“psychologically deep”, trope keywords) | **M1.6** | Fixes weak dense-only picks (e.g. In Memoriam for C&P) |
| **`decompose_rec_query`** — anchor + emphasized facet + constraints | **M1.6 P1.7d** | Prototype “oh shit”; shared with M1.65 miss path |
| Cross-encoder rerank with `retrieve_query_blob` | **M1.6** | Better candidate set before LLM blurbs |
| Recommend node uses **only** `llm_pitch_snippet` in LLM context (D10) | **M1.6** | Shorter prompt; LLM explains don’t re-write from scratch |
| Blurbs cite **read-list tropes overlap** (structured, not prompt-only) | **M1.6 + M2** | Use enrichment tags in reranker + prompt |

---

## M5 — streaming & latency deferrals

| Item | Milestone | Notes |
|------|-----------|-------|
| Stream recommend **LLM tokens** to stdout (discuss parity) | ✅ Shipped — `RECOMMEND_STREAM_SYSTEM` + `recommend_books_stream` |
| Stream **log_read** / **add_want** batch confirmations line-by-line | **M5** | List streaming shipped; log/want batch TBD |
| Telegram streaming for rec/list (not only CLI) | **M5** | `telegram_handlers` incremental send |
| Intake fast path; `keep_alive`; pool tuning | **M5** | After M1.6 quality baseline locked |

## M1.68 — Onboarding & list import (P1.9) — prototype gate

**Problem:** Survey users (Melissa, Elisa, Alex, Benny) already maintain read/want queues elsewhere (Libby holds, Notes app, shelf piles). A cold bot with no history produces weak first recommendations and hides the product's value.

**Goal (D15, D16):** Set expectations on first contact; let users seed history in one message.

### Welcome message (copy target)

On `/start` or first message when the user has **no reads and no prior turns**, send:

> Hi — I'm **TomeWhisperer**. I can help you two ways:
> 1. **Find your next read** — based on what you've read and what you like
> 2. **Find where to get a book** — Kindle, Libby, audiobook, and buy links
>
> **Get started:** paste books you've read (one per line or comma-separated), or tell me *"I finished The Martian"* or *"recommend something like Dune"*.
>
> **Optional:** tell me if you're finding books for yourself or for a child (helps me match reading level).

You can also paste a want-to-read list — I'll save them for later.

### Import v0

| Input | Parser | Action |
|-------|--------|--------|
| Plain paste / Notes export | `title_list_parse.py` | Batch `log_read` or `add_want` (detect intent from keywords: "read", "want", "TBR") |
| Comma / oxford list in chat | Existing multi-book paths | Same as P0.1 |
| Goodreads library CSV | Map `Title`, `Author`, `Exclusive Shelf` | `read` shelf → `log_read`; `to-read` → `add_want` |

**Reply pattern (D2):** Single confirmation — e.g. “Added 8 books to your read list.” No per-book prompts.

### Out of scope (POC)

- Goodreads OAuth or profile URL scrape
- Ratings on import (optional v1 post-playtest; Elisa's notes-app pattern → feeds M2)
- Libby hold placement

**Depends on:** P0.1 batch ops. Can build in parallel with late M1.6 but **must ship before M1.7**.

**Exit criteria:**

- New Telegram user → welcome within first reply (not generic help wall).
- Paste 5+ titles → all matched or custom-logged + count confirmation.
- User can immediately ask “recommend from my reads” on turn 2.

**Effort:** Small–medium (1–2 sessions).

---

## M1.69 — Acquisition links v0 (P2.1a) — prototype gate

**Problem:** Survey participants name **acquisition** as a top friction point after choosing a title — Kindle vs Libby wait (Brandon, Melissa, Elisa), physical hunt (Ben, Omar), audiobook path (Benny, Mariaelena). Recommendations without “where to get it” fail the end-to-end job.

**Goal (D6 v0):** Bridge discovery → reading channel with **$0 deep links** (D13). Code scaffold: `app/purchase_links.py`, `app/utils.py` (`amazon_link`), `ENABLE_PURCHASE_LINKS`.

### Link channels (v0)

| Channel | URL pattern | UX note |
|---------|-------------|---------|
| **Libby** | `https://libbyapp.com/search/library/all?query={title}` | Opens Libby search; user picks library |
| **Kindle / Amazon** | `/dp/{isbn13}` or `amazon.com/s?k={title+author}` + `AMAZON_AFFILIATE_TAG` | No live price in POC |
| **Audible** | Search URL with title | Audiobook cohort |
| **Spotify Audiobooks** | Search URL with title | Audiobook cohort |
| **Apple Books** | Search URL (optional) | — |
| **Free / public domain** | Gutenberg or Standard Ebooks search | Heuristic on `first_publish_year` |

### When to attach links

- **Every recommend reply** — block under each of top 3 picks (survey: friction is post-decision, not “ask me for links”).
- **Discuss / ordinal** — “links for #2”, “where can I get the second one?”
- **Want-list add** — optional follow-up links after `add_want`.
- **Explicit title lookup** — “where can I get *The Martian*?” → title search + link block.

### Prompt / capability updates

- Set `ENABLE_PURCHASE_LINKS=1` in playtest `.env`.
- Flip `prompts.py` / `HELP_TEXT` — remove “can't provide buy links yet” when enabled.
- Honest copy: deep links open **search** pages; we do not verify Libby availability or hold queues.

### Out of scope (v0 → M4 P2.1b)

- Live Libby availability API (no public API)
- eBay Browse API (used physical)
- Google Books API (pricing)
- AbeBooks affiliate API
- Tavily URL resolution (P2.2)
- Persisted format preference (“I only read audiobooks”) — collect in playtest; build in M4 or M2

**Depends on:** `books_ol` rows with `title`, `author`, `isbn13`. Ship after **M1.65** so catalog-miss DNA-recs also get links.

**Exit criteria:**

- Recommend reply includes Libby + Amazon + Audible links for each pick.
- “Where can I get #1?” returns links without a new catalog search.
- No `links_unavailable_reply` on the playtest golden path.

**Effort:** Small (1 focused session).

---

## M1.7 — Friend playtest (prototype release)

**Goal:** 20–50 users, ~1 hour session, validate the **full loop** — import → discover → acquire — before spend on APIs or catalog scale.

**Prerequisite milestones (all required):** M1.6 + M1.65 + **M1.68** + **M1.69**.

**Setup:**

- Run bot locally (`chat_cli` or Telegram); watch terminal logs live.
- `CATALOG_SOURCE=openlibrary`; enriched 15k + hybrid retrieve + catalog miss + onboarding + links live.
- `ENABLE_PURCHASE_LINKS=1` for playtest cohort.
- Collect: misfires, latency feel, missing titles from log, which link channels get clicked (manual ask in debrief).

### Prototype demo script (gate before inviting friends)

| Step | User action | Expected bot behavior |
|------|-------------|----------------------|
| 1 | New user `/start` | **M1.68** welcome — dual value prop + import hint |
| 2 | Paste 5 read books | Batch log + confirmation count |
| 3 | “Recommend something vibe-wise like my reads” | **M1.6** — 3 picks with pitches |
| 4 | (passive) | **M1.69** — Libby + Kindle + Audible links under each pick |
| 5 | “I loved [missing title], what's next?” | **M1.65** — honest miss + 3 DNA alternatives + links |
| 6 | “add second to want list” | Saved; optional links on request |

**Exit criteria:**

- Qualitative “would use again” from majority of testers.
- `missing_books` log reviewed; top N titles scheduled for **M1.75d** ingest.
- Acquisition links validated qualitatively (users report they could find the book); channel priority informs **M4 v2**.

**Survey alignment (11 participants):** Vibe matching (Elisa) → **M1.6 + M1.6f**; catalog miss (Ben, Omar) → **M1.65**; cold start (Elisa, Omar, Alex) → **M1.68**; where-to-get (Brandon, Melissa, Elisa, Benny) → **M1.69**; franchise entry (Fabio) → **M1.6f** → **M2b** series graph.

**Not a pure code milestone** — operational; gates wider beta, M1.75d scale, and paid enrichment (contract §8).

---

## M2 — Structured user profile (extends P1.1)

**Persisted fields (session + `profile_json.taste`):**

| Group | Fields |
|-------|--------|
| History | `read_and_liked`, `read_and_disliked`, `abandoned_midway` (book ids) |
| Why / aspects | `preferred_tropes`, `avoid_tropes_or_triggers`, `preferred_elements`, `disliked_elements` |
| **Per-read why (D17)** | `read_why` map: `book_id` or custom title → user’s stated reason they liked/disliked it (e.g. “introspective guilt”, “fast plot”) — extracted on `log_read` or follow-up |
| Constraints | `target_audience` preference, `pacing_preference` |
| Retrieval | **`profile_query_blob`** — concatenation used as dense+BM25 query when user says “next read” / vague ask |

**Extraction:** First mention + background job (P3); aspect parsing from “why I loved X because …” (no survey). Feeds M1.6 reranker and pre-filters once M2 ships.

**How “why liked” reaches recommendations:**

| Phase | Behavior |
|-------|----------|
| **Now (pre-M2)** | Prompt-only: blurbs reference read-list **titles**; sentiment on log (`loved`/`liked`) sets rating only |
| **M2** | Persist `read_why` / aspect tags; blend into `profile_query_blob` + BM25 tokens for retrieve |
| **M2.5** | User answers “why you enjoyed…” → discuss on last picks + merge into pillars (not a new catalog search) |
| **M2b** | Experiential overlap uses why-aspects + book experiential tags |

**Anti-preferences:** `disliked_elements` / `avoid_tropes` applied **before** vector/BM25 (Gemini “safenet” for reading slumps).

---

## M5 — Latency-only fixes (quality-first track)

**Principle:** Quality stack first (**M1.75 → M1.6 → M1.65 → M1.68 → M1.69 → M1.7 playtest → M1.75d → M2 → M2.5 → M2b**), then whole-turn speed **without degrading match quality**.

**Scope (latency only — do not duplicate M1.6):**

- Intake/planner fast path for common intents (`recommend`, `discuss`, `list`, `log_read`) with smaller prompts.
- Retrieve **ops** tuning only: pool size defaults, SQL scan reduction, candidate cache — **not** replacing BM25/rerank (that is M1.6).
- Recommend path: lower token budget; **only** `llm_pitch_snippet` in context (D10).
- Response streaming + partial assembly so user sees progress earlier.
- Cache layers: per-user recent context cache, candidate pool cache, discuss context cache.
- **Ollama hygiene (low effort):** `keep_alive` on chat requests; stable system prompt strings (enables server-side prefix cache where supported).
- Async/non-blocking post-reply tasks only (taste extraction/backfill stays off critical path).

**KV / prompt-cache note (not a substitute for M1.6):** User-facing latency is dominated by **two sequential 14B calls** per recommend turn (intake + recommend) and large variable recommend prompts — not missing an app-level KV toggle. Ollama already caches KV within a single generation; cross-request reuse only helps **identical prefixes** (mostly static system prompts). **Higher ROI than KV tuning:** intake fast path (skip planner on obvious intents), M1.6 locked top-3 with short `llm_pitch_snippet` only, `keep_alive`. Do **not** block M1.6/M1.65 on KV work.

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
| **Graph DB vs hybrid search** | Gemini suggests Neo4j for trope edges | **Defer** Graph RAG; M1.6 BM25 + tags + SQLite filters cover beta; revisit if trope graph queries dominate |
| **LLM picks books vs retrieve** | 14B choosing from large pool | **M1.6:** fixed top 3 after rerank; LLM explains only |
| **Grade level vs audience** | OL has no grade; general fiction | **D11:** `target_audience` + complexity + content intensity, not grade labels |
| **Custom read vs catalog miss** | `add_custom_read` on no match | **Keep** custom read; **add** M1.65 DNA-rec + logging when user wanted similarity |
| **Missing book → Tavily** | Richer metadata | **Defer** to post-POC §8; M1.65 uses local Qwen only |
| **Acquisition vs discovery priority** | Survey shows both matter; temptation to ship links before vibe matching | **M1.6 + M1.75f + M1.6f first** (Elisa vibe gap); **M1.65** custom reads; **M1.68 + M1.69** before M1.7 — links are second beat after wow rec |
| **Global juvenile block vs parent use case** | Adult filter broke MG for parents | **D19:** bidirectional modes — block only in `adult_literary`; promote in `parent_shopping` / `mg_reader` |
| **Franchise downrank only** | Star Wars wrong for literary list; Fabio wants entry guidance | **D19:** downrank in `adult_literary`; **uprank+lock** in `franchise_entry`; full order in M2b |
| **Lexile / grade / age_min fields** | Gemini suggests school metrics | **Reject** — D11 `target_audience` + complexity/intensity; no Lexile in POC |
| **Links on request vs auto-append** | Old D6 said non-blocking append | **M1.69:** auto-append on recs; explicit ask still works for discuss/want |
| **Goodreads import** | Users want history from Goodreads | **D16:** CSV export only in POC; no scrape/OAuth |

---

## Catalog ops (parallel track)

- [ ] Finish `init_db.py` for 300k `books_catalog.jsonl`.
- [ ] Verify `SELECT COUNT(*) FROM books` ≈ 300000.
- [ ] Add catalog provenance fields (`source`, `source_id`, `ingested_at`) for legal/audit clarity.
- [ ] Add recency fields (`publish_date`, `first_publish_year`) to support “latest” queries.
- [ ] (Post P1.4) Optional: re-embed with description-heavy text or work-canonical rows only.

---

## What we are not doing in beta

- Redis Streams / Postgres (until M6 scale track)
- Neo4j / Graph RAG as primary recommendation store
- 7b planner model (unless M5 experiments prove safe)
- Per-book log confirmation or taste survey
- User confirmation for taste pillars
- Full Tavily auto-add without approval
- Edition/translation choice during recommendation (D9 — only after user picks work)
- Goodreads scrape or copyrighted trope DB import
- Gutenberg full-text LLM trope extraction pipeline
- Runtime per-book LLM metadata (all enrichment is **offline** batch)
- Runtime web ingest on catalog miss (log only in M1.65 POC)
- Goodreads profile scrape or OAuth (CSV import only per D16)
- Live Libby hold placement or availability checks (deep link only in M1.69)
- Promising exact edition/format during recommendation (D9 — channel links are search pages, not edition picks)

---

## Next step (start here)

**Immediate:** Finish **M1.6 validation**, then **M1.75f** + **M1.6f**, then **M1.65**.

1. **Regression:** `pytest -q` (222+ tests); review TW-REG-062–067 in `tests/REGRESSION_CASES.md`.
2. **Anchor smoke:** `python scripts/verify_m16_step3.py --known-anchors`.
3. **CLI holy-shit check:** fresh phone + compound log (literary batch) → recs should be adult-appropriate (Bradbury/Gurnah class, not juvenile).
4. **M1.75f:** expand rules in `catalog_rules_enrich.py`; run `hygiene_catalog_ol.py` + `init_db_ol --append`.
5. **M1.6f:** implement `infer_reader_mode()`; refactor `audience_filter` to modes; add franchise-entry + complexity floor; TW-REG cases.
6. **Then M1.65** — `resolve_catalog_miss()` shared with decomposer; `missing_books` log.

---

## Handoff for new chat

> **Where we are (2026-06-18):** M1 + M1.5 + M1.75 + **M1.6 steps 1–4** ✅. **Audience gate v0** ✅ (`audience_filter.py`). **222** pytest tests green. Playtest validated literary adult recs (Bradbury/Gurnah); juvenile bleed fixed.
>
> **You are here:** **M1.6 validation** → **M1.75f** (catalog tags) → **M1.6f** (D19 reader modes) → **M1.65** → **M1.68** → **M1.69** → **M1.7** playtest.
>
> **Key files:** `app/rec_query_decompose.py`, `app/retrieve_pipeline.py`, `app/audience_filter.py`, `app/reranker.py`, `app/catalog_rules_enrich.py`, `scripts/verify_m16_step3.py`, `scripts/hygiene_catalog_ol.py`.
>
> **Survey priority (`problem_discovery_questions.xlsx`):** (1) vibe match Elisa, (2) catalog miss/custom reads, (3) acquisition links Brandon, (4) franchise entry Fabio → M2b for full order.
>
> **Prototype gates (unchanged):** **M1.68** welcome + import; **M1.69** acquisition links. Do **not** invite friends until those ship.

Speak **English** in all user-facing docs and bot copy.
