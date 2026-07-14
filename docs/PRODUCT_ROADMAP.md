# TomeWhisperer Product Roadmap (v0.4 beta)

Living plan for post–300k-catalog work. **English.** No Redis in beta; SQLite only; Ollama `qwen2.5:14b` for planner and recommend/discuss.

**Last updated:** 2026-07-14 — **M1.696 Phase 4.2 ✅**. **M1.7a Phase 5.1:** A+B+C ✅ (C smoke signed off; C+ recommend blurb polish) → commit/push → shelf enrich → M1.696 Phase 5 polish *(optional)* → M1.67 *(optional)* → **M1.7** video playtest. Checkpoint: [M1_7a_DISCUSS_SYNTHESIS.md](./M1_7a_DISCUSS_SYNTHESIS.md).

---

## Product wedge & MVP (locked 2026-06)

**One-line wedge (not “AI book recommendations”):**

> **TomeWhisperer is a personal reading memory that helps active readers choose what to read next from the books they already know about.**

**MVP promise (next playtest — everything else deferred):**

> Import your reading memory → ask what to read next → ask why something is on your list → save friend recs → get links when you've chosen.

**Say this**

- “Personal reading memory that helps you decide what to read next.”
- “TomeWhisperer remembers your books, your notes, and your friends' recommendations — then helps you choose what fits today.”
- “Stop losing book recommendations in Notes, Libby, Goodreads, and group chats.”

**Do not say**

- “AI-powered book recommendations” (generic, crowded)
- “Goodreads but with chatbot” (invites feature-by-feature comparison you lose)
- “Choosing books is awful / backlog paralysis” (interviews: many readers enjoy browsing; pain is **forgotten context**, not universal paralysis)

**Differentiated moment (demo this, not generic rec lists):**

> “You saved *The Covenant of Water* because Gina recommended it, but you also said you're tired this week — I'd start with the shorter title on your list and save the heavier family saga for later.”

**Competitive frame (adjacent problems, not our slot):**

| Product | They own | TomeWhisperer owns |
|---------|----------|-------------------|
| Goodreads | Community, reviews, large catalog discovery | — |
| StoryGraph | Tracking, mood-based recommendations | — |
| Fable | Social clubs, streaks, book-club UX | — |
| Libby | Library borrowing workflow | — |
| **TomeWhisperer** | — | **Personal context → today's decision** from *your* backlog |

### Product validation phases

| Phase | Goal | Ship when |
|-------|------|-----------|
| **1 — Prove memory retention** | Users entrust memory; backlog decisions work | **Now:** M1.68 ✅ → M1.7a Phases 1–3 ✅ → **M1.696** → M1.67 *(optional)* → M1.7 playtest |
| **2 — Easier memory input** | Lower friction to build memory | **After retention signal:** M1.68b CSV, M1.9 photo, M1.7c lazy enrichment |
| **3 — Smarter decisions + UI** | Richer ranking and surfaces | **After Phase 2:** M2 taste, M2b franchise, M1.7b cards/Mini App, M4 acquisition v2 |

### Do not build before M1.7 retention signal

Hard stop until playtest shows users would be upset if memory disappeared:

| Defer | Milestone | Why |
|-------|-----------|-----|
| Goodreads CSV | M1.68b | Paste validates behavior first |
| Bookshelf photo import | M1.9 | Onboarding polish, not retention proof |
| Catalog miss fallback | M1.65 | Not core memory hypothesis |
| Catalog 100k growth | M1.75d | Discovery quality not the wedge |
| M1.6 golden-query polish | M1.6 validation backlog | Catalog is fallback tier |
| Taste pillars | M2 | Rabbit hole before stored value |
| Franchise / series graph | M2b | Niche; post-retention |
| Backlog cards / Mini App | M1.7b | Build only if users ask for visual backlog |
| Acquisition v2 / Tavily | M4 | find_book v0 sufficient |
| Latency hardening only | M5 | After quality baseline locked |

**Rule:** If import → backlog decision → memory discuss is not trustworthy on CLI, do not invite the 20–50 friend cohort.

---

## Locked decisions (from product discussion)

| # | Topic | Decision |
|---|--------|----------|
| D1 | **Taste pillars (likes/dislikes)** | **Auto-apply on first signal** — no confirmation prompt. Extract tropes/genres/themes/authors from the first mention; persist silently; never block chat. |
| D2 | **Multi-book log** | **All in one reply** — single bot message: “All X books were added to your read list.” User can `list` read books separately. No per-book confirmation. |
| D3 | **Catalog backfill** | **Auto-ingest when Goodreads row is complete**; if any required field missing → **manual approval queue** (human reviews before embed). |
| D4 | **Models** | **`qwen2.5:14b`** for planner (intent) and recommend/discuss — no 7b split in beta. |
| D5 | **Storage / queue** | **SQLite** for beta. **No Redis Streams** — use Python **async background tasks** until ~100 users forces external queue. |
| D6 | **Acquisition / find book** | **v0 (M1.69):** Independent **`find_book`** agent route — user invokes on demand (“help me find *X*”, “where can I get #2?”). **No links auto-appended on recommend replies** (latency). $0 deep-link templates (Libby, Amazon/Kindle, Audible, Spotify, public-domain) assembled at find time from catalog `title`/`author`/`isbn13`. Scaffold: `app/purchase_links.py`. **v2 (M4):** APIs (eBay, Google Books pricing, AbeBooks), format prefs, Tavily URL resolution, optional precomputed link rows in DB. |
| D15 | **Onboarding / first message** | **Capability menu on first contact** (`/start` or empty profile): import read list · recommend from reads · cold-start rec by genre/tropes · discuss a book · **find where to get a book**. Offer optional list import so cold-start users aren't blank-slate. |
| D16 | **List import (POC)** | **Paste-first** — iPhone Notes (messy multiline, checklists, annotated lines), comma lists. Reuse `onboarding.py` → batch `log_read` / `add_want` + `read_note` / `want_note`. **Goodreads CSV export → [M1.68b](./M1_68b_GOODREADS_IMPORT.md)** (deferred post-retention). **No** Goodreads OAuth/scrape, Notion, StoryGraph in POC. |
| D17 | **Why-user-likes capture** | On `log_read`, persist optional **why they liked it** (free text or extracted aspects) per book → feeds retrieval (M2+) and explainability in rec blurbs. **Not** a survey — capture from natural chat (“I loved X because…”). |
| D7 | **Tavily** | Tier 2 after local Goodreads lookup; discuss enrichment after routing stable. **No** immediate auto-add everything to catalog from web. |
| D8 | **Rec retrieval** | Filter **before** top-k; one row per **work** in candidate pool; read/want excluded early; titles **not** in search query text. |
| D9 | **Edition vs work** | Recommendations surface **works**; edition/translation choice only after user commits to a title. |
| D10 | **Retrieval-first matching** | **Search stack does matching; LLM explains.** Filters → hybrid dense+sparse → rerank → Qwen gets only top 3 short pitches. No Neo4j in beta; SQLite + in-process indexes. |
| D11 | **Audience vs grade level** | No school **grade_level** field. Use **`target_audience`** (MG / YA / Adult), **`structural_complexity`**, and **`content_intensity`** (clean → gritty) for tone/complexity gates. |
| D12 | **Catalog metadata source** | Batch enrichment from **OL description + cleaned subjects** (legal). Optional LLM synthesis when text is thin; **no** Goodreads scrape. Gutenberg full-text trope mining deferred post-beta. |
| D13 | **POC friend beta (20–50)** | **$0 paid APIs** until concept proven. **15k catalog** for build/test; **100k** after POC (M1.75d). Enrichment = **local Ollama batch** (Lane A); Tavily/search/Hardcover = post-POC tiers in M2b contract §8. Tags are **retrieval hooks**, not ground truth, in POC copy. |
| D14 | **Zero-result catalog miss** | Never show raw “book not found.” **Try local title match first** → on miss, **local Qwen** decomposes missing book into tropes/audience/pacing (canonical trope list) → **M1.6 hybrid search** on DNA, not title → transparent transition copy. **Log** misses for ingest priority. **No** runtime web ingest or Tavily on miss in POC. **Discuss** deep-dive on missing titles deferred. **Deferred to post–M1.7 playtest** — playtest uses in-catalog anchors + custom read logging until then. |
| D18 | **Structured rec query (prototype “oh shit”)** | On every **recommend** turn, decompose the user message into **anchor book** (optional), **emphasized tropes/themes** (canonical M1.75c list), **constraints** (pacing, audience, setting/region as BM25 tokens), and **avoid**. Anchor **in catalog** → load enrichment → **intersect** with user-emphasized facets (e.g. “psychological depth *as seen in* C&P”). Anchor **missing** → same decomposer as catalog-miss (shared with M1.65). **No anchor** → read-list trope/theme profile blob. Feeds BM25 + dense + reranker — not a single free-text `rec_want` paragraph alone. |
| D19 | **Reader modes (bidirectional affinity)** | Retrieval gates are **mode-aware**, not global blocklists. Infer **`reader_mode`** from read list + user message (+ optional profile). **Adult literary:** block juvenile; downrank licensed-IP tie-ins when profile is standalone literary. **Franchise entry:** uprank + lock to franchise canon / entry volumes when user asks “where do I start with LOTR/Star Wars” or read list clusters in that IP. **Genre cluster:** fantasy-heavy reads → fantasy uprank. **MG / parent shopping:** promote juvenile/MG; do **not** apply adult literary filters. **No** Lexile/grade fields (D11). |
| D20 | **`find_book` route (closure loop)** | Separate planner action (like `discuss` / `recommend`), **not** bundled into recommend output. Resolves title from message, ordinal (#1–#3 from last rec), want-list entry, or named book. Returns multi-channel deep links only when user asks — zero extra latency on recommend path. Welcome/capabilities text advertises this mode (D15). |
| D21 | **Reading memory first (post-interview, 2026-06)** | **Positioning:** “Personal reading memory that helps you decide what to read next” — a **decision support engine**, not a catalog discovery engine. **Two layers:** (1) **Retrieval** — deterministic SQL narrows backlog to ≤15 `BacklogCandidate` rows with **evidence bundles** (`want_note`, friend whisper, loved/DNF hooks, catalog blurb); (2) **Reasoning** — LLM ranks 1–3 **for today** using evidence, no catalog search on backlog path. **Default rec** = choose from **backlog** when ≥3 unread; **M1.6 catalog retrieve** = fallback for “something new” or thin backlog. **User relationship** = in-memory view over list rows + notes — **no** new `user_books` table in M1.7a. **SQL-first** — never dump full history into prompts. **`reading_events`** append-only log; whisper = memory event. **Discuss** operates on stored memory. **Deferred post–M1.7a:** M1.7c lazy book enrichment (organic catalog growth). **Frozen:** find_book expansion, M1.6 optimization, M1.75d catalog scale until playtest retention. See [M1_7a_MEMORY_FIRST.md](./M1_7a_MEMORY_FIRST.md). |
| D22 | **Problem framing (post–GPT product review, 2026-06)** | **Do not overclaim** universal “decision paralysis” or “choosing is painful.” Interviews: many active readers enjoy browsing and always have something queued. **Accurate pain:** fragmented memory (Notes, Libby, Goodreads, chats) and **forgotten context** (why saved, who recommended). **Copy pattern:** “You already collect books everywhere — TomeWhisperer remembers the context and helps you act on it.” Applies to welcome, landing, and playtest facilitator script. |

### Prototype path (survey-informed, 2026-06 — updated post-interview)

```
✅ M1.75a ingest → ✅ M1.75b audit → ✅ M1.75c enrichment → ✅ init_db_ol --append (~15k enriched rows)
→ ✅ M1.6 steps 1–4  (enrichment in DB, query decompose, BM25+RRF, rerank + locked explain)
→ ✅ M1.75f catalog audience/IP tags + text hygiene (data layer for D19) — validate + DB hygiene batch
→ ✅ M1.6f reader mode engine (core) — franchise-entry + parent/MG golden cases open
→ ✅ M1.68  reading memory ingestion  (Phases 1–9 ✅ — capture + notes + welcome)
→ M1.68b Goodreads CSV import      (**deferred** — post-retention convenience)
→ M1.69  find_book route + acquisition links v0  ✅ **frozen** — sufficient for beta
→ M1.7a  reading memory first       (**Phases 1–3 ✅** · M1.696 **4.1 ✅** — Phase 4 memory via **4.2**)
→ M1.696 Whisper (Telegram social share + memory events)  ← **active** (4.2 next; local polling OK)
→ M1.67  Oracle Cloud deploy        (**optional** — 24/7 hosting before playtest if desired)
→ M1.7   friend playtest           (validate **reading memory** hypothesis — 20–50 users)
→ M1.7b  backlog decision surface  (**post-playtest** — Telegram cards/buttons; Mini App later)
→ M1.7d  reading memory timeline   (**post-playtest** — browse/search life story; GPT synthesis)
→ M1.696 v0.2 whisper sender outbox (**post-playtest** — “what did I tell X?”)
→ M2.6   proactive memory nudges   (**post-retention** — weekly/contextual reminders; GPT synthesis)
→ M1.7c  lazy book enrichment       (**post–M1.7a** — organic catalog growth from user titles)
→ M1.65  catalog miss fallback     (**post-playtest** — lower priority than memory retention)
→ M1.6 validation backlog + M1.75d catalog growth  (**frozen** until retention signal)
→ M1.9   bookshelf photo import   (**P2 onboarding** — post-retention; ranks above M1.68b)
→ M2 taste pillars → M2b franchise series graph → M4 acquisition v2
→ M1.695 share_book snippet (copy-paste SMS/iMessage links — deferred, low priority)
```

### Survey-informed value (`problem_discovery_questions.xlsx`, n≈11)

**Holy-shit hierarchy (post-interview synthesis, 2026-06):**

| Priority | Job | Survey / interview signal | Milestone |
|----------|-----|---------------------------|-----------|
| **1** | **Reading memory** — remember what I read, wanted, why, who recommended | Scattered Notes/Libby/Goodreads; “I already have books”; forget why saved | **M1.68** (capture) → **M1.7a** (retrieve + backlog decisions) |
| **2** | **Choose from backlog** — what should I read next from books I already know | Forgotten context + mood; not always “paralysis” (D22) | **M1.7a** backlog-first recommend |
| **3** | **Discuss to decide** — compare, recall why saved, friend recs | Not “explain catalog pick” alone | **M1.7a** memory-aware discuss |
| **4** | Trusted network → **memory events** | Benny → Brandon; “who recommended this?” | **M1.696** Whisper + `friend_recommendations` |
| **5** | Recs that match **vibe** (discovery fallback) | Elisa vibe ask when backlog thin or user wants new | **M1.6** — **fallback tier**, not default hero |
| **6** | **Where to get it** after I pick | Brandon, Gina — post-decision friction | **M1.69** ✅ **frozen** |
| **7** | **Where to start** in huge worlds | Fabio franchise entry | **M2b** (post-retention) |
| **8** | Catalog miss / missing titles | Ben, Omar | **M1.65** post-playtest — **deprioritized** |

**Playtest hypothesis (M1.7):** “Can TomeWhisperer become the **system of record** for someone's reading life?” — not “are catalog recs accurate?”

**MVP magical moments (demo pass/fail — [M1_7_DEMO_SCRIPT.md](./M1_7_DEMO_SCRIPT.md)):**

| # | Moment | Pass criteria |
|---|--------|---------------|
| 1 | **Paste → decide** | Messy import → “what should I read next?” uses *their* notes, mood, and want list — not catalog strangers |
| 2 | **Why saved** | “Why did I save this?” / compare two on list → answer from memory, not invented catalog pitch |
| 3 | **Friend memory** | Whisper in → later “what did [friend] recommend?” (**M1.696** — any-time route from read/want/rec) |

**Ideal customer profile (M1.7 playtest recruitment):**

| Recruit ✅ | Avoid ❌ |
|-----------|----------|
| 10+ unread saved titles | Casual 1–2 books/year |
| Notes / Libby / Goodreads / iPhone Notes lists | Series-only readers (“just read book 2”) |
| Recs arrive faster than they read | Browse-only, anti-tracking |
| Friend-rec-heavy readers | “Just recommend me something” generic-AI users |
| Reads across formats (print, Libby, Kindle, audio) | — |

**Playtest success metrics (draft targets — revise after first cohort):**

| Metric | Draft target | Bad signal |
|--------|--------------|------------|
| Import activation (≥10 books or ≥5 with notes) | ≥60% | Most skip import |
| Ask “what next?” in session 1 | ≥50% | Only list or catalog discovery |
| Memory discuss (why-saved / compare) | ≥30% | Never asks about saved context |
| Manual add (book or friend rec) after onboarding | ≥30% | One-and-done |
| 7-day return unprompted | ≥25–35% | Zero return |
| “Annoyed if history deleted?” | Majority yes | “Wouldn't care” |
| Catalog discovery as primary usage | Low | Most turns are generic “rec me sci-fi” |

**Onboarding method priority (post-interview — when to build convenience imports):**

| Rank | Method | Milestone | When |
|------|--------|-----------|------|
| 1 | Paste anything (messy Notes, lists) | **M1.68** | **Now** (P0) |
| 2 | Bookshelf photo (vertical spines) | **M1.9** | Post–M1.7 retention signal |
| 3 | Goodreads CSV export | **M1.68b** | Post–M1.7 or on user request |
| 4 | Kindle / integrations | — | M3+ |
| 5 | Manual one-by-one | chat `log_read` | **M1.68** Phase 7 |

**Not validated in this cohort (still roadmap):** parent/MG shopping, household sub-profiles — build in **D19** but do not prioritize until playtest expands.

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

| ✅ M1.6.5 | **Audience gate v0** | `audience_filter.py` — adult read list blocks juvenile rows in retrieve |
| ✅ M1.75e | **Catalog hygiene (partial)** | `catalog_hygiene_ol.py`, picture-book prune, dupes, canonical seeds |
| ✅ M1.75f | **Catalog audience & IP tags** | `catalog_ip_tags.py`, `catalog_rules_enrich.py` (`m1.75f-rules-1`), `work_origin` / `franchise_key`; juvenile title signals; DB sync via `books_ol_enrichment.py` |
| ✅ M1.75f | **Catalog text hygiene** | `catalog_text_hygiene.py` — strip `nyt:*`, NYT boilerplate; `description_coherent_with_title()`; corrupt-row block at retrieve |
| ✅ M1.6f | **Reader mode engine (core)** | `reader_mode.py` — `infer_reader_mode()`, literary downrank (licensed IP, cozy romance, mass-market romance, xianxia, Dan Brown when *Inferno* on list); wired in `retrieve_pipeline.py` |
| ✅ | **Similarity-first retrieve pool** | `store.fetch_similarity_pool()` / `fetch_retrieve_pool()` — full-catalog embedding scan; OL default pool 800 (`catalog_config.py`) |
| ✅ | **Read-list catalog resolve** | `read_list_catalog.py` + `taste.py` title hints for famous missing-in-DB reads |
| ✅ | **Author dedup in catalog** | `author_normalize.py` — ingest, hygiene, runtime display |
| ✅ | **Prior-rec exclusion fix** | Only when `exclude_prior_recommendations` (e.g. “more options”) — `nodes/retrieve.py` |
| ✅ M1.69 | **`find_book` route + acquisition links v0** | `acquisition_links.py`, `find_book_utils.py`, intake fast-path; 3×3 US deep links on demand; TW-REG-069 |

**Test baseline:** **272** pytest tests passing (last run 2026-06-18). See `tests/REGRESSION_CASES.md` (TW-REG-062–069).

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
| Vibe/trope retrieval quality (golden queries) | **Partial** — pipeline shipped; golden playtest + cold-start polish → **M1.6 validation backlog** |
| Reader modes (bidirectional audience/franchise) | **Partial** — `adult_literary` + downranks shipped; **franchise-entry** + **parent/MG** golden cases → M1.6f validation |
| Catalog audience/IP mis-tags (juvenile as Adult) | **Partial** — rules + retrieve gate; ongoing hygiene batch → M1.75f validation |
| Anchor parse (`like The Martian` → catalog hit) | **Partial** — greedy regex; **Da Vinci Code** works; **C&P not in 15k** |
| Enrichment trope noise (`fish-out-of-water` ~38%) | **Known** — M1.75c POC; demote or re-enrich post-playtest |
| Tier C rows (empty tropes, high `avg_rating`) | **Known** — skews dense top-k; dedupe prefers enriched on tie |
| User profile as retrieval query (“next read”) | **Partial** — read-list profile blob (P1.7c); full pillars → M2 |
| Zero-result / missing-title graceful fallback | **Open** → **M1.65** (post–M1.7 playtest) |
| `missing_books` observability log | **Open** → M1.65 (post-playtest; manual notes during M1.7) |
| First-message welcome + capability menu | **✅ Shipped** (M1.68) — memory-first copy; import · decide · discuss · whisper · find |
| List import (messy paste) | **✅ Shipped** (M1.68 Phases 4–6) |
| Chat log_read notes | **✅ Shipped** (M1.68 Phase 7) |
| Goodreads CSV import | **Deferred** → **M1.68b** |
| **24/7 Telegram hosting** | **Optional** → **M1.67** ([M1_67_ORACLE_DEPLOY.md](./M1_67_ORACLE_DEPLOY.md)) — only if playtest needs always-on bot; **local polling + coordinated sessions OK for M1.696 build** |
| **`find_book` route + acquisition links** | **✅ Shipped** (M1.69) — on-demand only; `ENABLE_FIND_BOOK=0` to disable |
| **Why user liked a book** (per-read reasons → retrieval) | **Open** → **M2** (D17) + **M2.5** |
| **Cold-start retrieval polish** (blank-slate ≤3 seeds) | **Open** → **M1.6 validation backlog** — see § M1.6 validation backlog |
| **Canonical title gaps** (*Fahrenheit 451*, *Animal Farm* in `books_ol`) | **Open** → **M1.75d** / targeted seed ingest |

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

See **§ M1.65 — Zero-result catalog fallback**. Implement **after M1.7 playtest**; miss list from playtest drives priority. Detailed workflow and API design when starting this milestone.

**Effort:** Medium (1–2 sessions after M1.6).

---

### P1.9 Reading memory ingestion (M1.68)

**Problem:** Users have **fragmented, messy** reading memory (Notes, mental lists, Kindle backlog) — not maintained Goodreads exports. Cold bot hides value until memory is captured.

**Goal (D15, D16, D21):** Fastest path from **chaos → structured memory** in one message.

**Includes (shipped Phases 1–9):**

- Welcome capability menu — memory-first copy (D15, D21)
- Messy paste: multiline, comma, prose, Q8 ratings, friend provenance, uncertain titles (Phases 4–6)
- Annotated lines → `read_note` / `want_note`; custom titles on catalog miss
- Chat `log_read` note capture — because / em-dash / comma / DNF (Phase 7)
- Whisper + after_import `render_welcome()` API for M1.696 (Phase 8)

**Deferred:** Goodreads CSV → **[M1.68b](./M1_68b_GOODREADS_IMPORT.md)**

**Out of scope (POC):** Goodreads OAuth, Notion/StoryGraph APIs, screenshot OCR, Libby placement.

**Depends on:** P0.1 batch ops. **Must ship before M1.7a + M1.7.**

**Full spec:** [M1_68_ONBOARDING.md](./M1_68_ONBOARDING.md).

**Effort:** ✅ Complete. **Full spec:** [M1_68_ONBOARDING.md](./M1_68_ONBOARDING.md). **Playtest script:** [M1_7_DEMO_SCRIPT.md](./M1_7_DEMO_SCRIPT.md).

---

### P1.11 Reading memory first (M1.7a)

**Problem:** Interviews show users already have books; pain is remembering, organizing, and choosing — not catalog discovery. Default recommend still runs M1.6 hybrid retrieve.

**Goal (D21):** **Decision support engine** — two-layer architecture: SQL retrieval with **evidence bundles** → LLM ranks 1–3 for **today’s mood/context**; catalog retrieve as fallback. `reading_events` log; memory-aware discuss; whisper as friend-recommendation memory.

**Includes:**

- `memory_retrieve.py` — `BacklogCandidate` dataclass; `fetch_backlog_candidates()`; `build_evidence_bundle()`; read-memory context fetchers
- **Layer 1:** SQL narrows want list (≤15) + attach evidence (`want_note`, friend rec, loved/DNF hooks, catalog blurb when `book_id` known)
- **Layer 2:** Backlog branch in `recommend_node` — LLM cites evidence, respects current message mood; **no** `retrieve_node` when backlog ≥ 3
- `infer_recommend_mode()` — backlog vs catalog vs read-history heuristics
- `reading_events` + `friend_recommendations` tables
- Discuss intents: why saved, compare backlog, friend rec queries
- M1.696 whisper writes memory events

**Out of scope:** `user_books` table; lazy enrichment queue (**→ M1.7c**); schema rip-and-replace; new agents; M1.6 / catalog optimization.

**Depends on:** **M1.68** import + notes. **Phases 1–3 ✅ shipped** (Telegram + CLI). **Paused** — Phase 4 resumes via **M1.696**. **Blocks M1.7** playtest (with M1.696).

**Full spec:** [M1_7a_MEMORY_FIRST.md](./M1_7a_MEMORY_FIRST.md).

**Effort:** Medium (2–4 sessions).

---

### P1.10 `find_book` route + acquisition links v0 (M1.69)

**Problem:** Survey participants (Brandon, Melissa, Elisa, Ben, Martin, Benny) hit friction **after** choosing a title — Kindle vs Libby wait times, physical hunt, audiobook path. Bundling links on **every** recommend reply adds latency and clutters the wow moment.

**Goal (D6 v0, D20):** Close the loop via an **independent agent route** — same class as `discuss` / `recommend` — invoked only when the user asks.

**Includes:**

- New planner action: **`find_book`** (alias heuristics: “help me find”, “where can I get”, “where to buy”, ordinal + link intent).
- Title resolution: named book · ordinal from `book_ids_recommended` · want-list entry · last discussed pick.
- **On-demand** multi-channel deep links ($0 templates — no live availability APIs).
- **Not** auto-appended on recommend replies (zero retrieve/link latency on rec path).
- Enable `ENABLE_PURCHASE_LINKS=1`; extend `app/purchase_links.py` + planner routing + `action_runner` node.
- Update `prompts.py` capabilities + M1.68 welcome to advertise `find_book`.

**Out of scope (v0 → M4 v2):** Live Libby availability, eBay Browse API, Google Books pricing, AbeBooks API, Tavily URL fetch, persisted format preference (“I only read audiobooks”), precomputed link cache in DB (optional v0.5 — see § M1.69 design notes).

**Depends on:** `books_ol` rows with `title`, `author`, `isbn13`. Can ship in parallel with M1.65; demo script uses find route after rec.

**Effort:** Small–medium (1–2 sessions; scaffold exists).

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
| P2.1a | **`find_book` route** + acquisition links **v0** (on-demand deep links: Libby, Amazon/Kindle, Audible, Spotify, public domain) | **M1.69** — before playtest |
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
| **M1.6 — Hybrid retrieval** | **✅ Shipped** (validate) | **P1.7a–d** in repo; reranker `BAAI/bge-reranker-v2-m3`; why-blurbs (TW-REG-068) | CLI rec with `CATALOG_SOURCE=openlibrary` | Golden queries + friend-style playtest; p95 retrieve+rerank acceptable on M3 |
| **M1.75f — Catalog audience & IP tags** | **✅ Shipped** (validate) | `catalog_ip_tags.py`, rules re-enrich, text hygiene, juvenile signals; DB ~14.5k+ rows | Fewer mis-tagged juvenile rows; no `nyt:` junk in pitches | Hygiene script run; spot-check JSONL + DB |
| **M1.6f — Reader mode engine (D19)** | **✅ Shipped** (validate) | `reader_mode.py`; literary downranks; juvenile hard-filter fix | Literary list → no juvenile bleed; no pulp/xianxia on literary seeds | TW-REG-067 ✅; franchise-entry + parent/MG cases open |
| **M1.65 — Catalog miss fallback** | **Deferred (post–M1.7)** | **P1.8** zero-result pipeline: title match → Qwen destructure → trope hybrid search + transition UX | Custom/missing reads power vibe recs (Elisa job) | Named missing title → recs + `missing_books` log |
| **M1.68 — Reading memory ingestion** | **✅ Complete** | **P1.9** Phases 1–9: welcome, messy paste, chat notes, whisper API | Paste messy lists; notes in DB | [M1_68_ONBOARDING.md](./M1_68_ONBOARDING.md) |
| **M1.68b — Goodreads CSV** | **Deferred** | Convenience import for minority cohort | CSV export → read/want + reviews | [M1_68b_GOODREADS_IMPORT.md](./M1_68b_GOODREADS_IMPORT.md); post-M1.7 or on demand |
| **M1.67 — Oracle Cloud deploy** | **Optional (pre-playtest)** | Always Free ARM VM: Ollama + polling + systemd; sync `.env` + `tomewhisperer.db` | 24/7 Telegram when dev laptop off — **or** coordinate polling windows on Mac | [M1_67_ORACLE_DEPLOY.md](./M1_67_ORACLE_DEPLOY.md) |
| **M1.7a — Reading memory first** | **Phases 1–4 ✅ · 5.1 A+B+C ✅** | **D21** — backlog-first + friend memory; discuss synthesis complete | Backlog decisions + friend rec + cross-book discuss | [M1_7a_MEMORY_FIRST.md](./M1_7a_MEMORY_FIRST.md) · [M1_7a_DISCUSS_SYNTHESIS.md](./M1_7a_DISCUSS_SYNTHESIS.md) |
| **M1.7c — Lazy book enrichment** | **Deferred (post–M1.7a)** | Unknown/custom titles → OL metadata queue → catalog profile for future evidence | Custom want titles get blurbs over time | Retention signal or metadata gap blocks backlog quality |
| **M1.69 — `find_book` + acquisition v0** | **✅ Shipped (frozen)** | **P2.1a** + **D20** — on-demand deep links only | “Help me find *X*” → Libby + Kindle + … | No new investment unless users request |
| **M1.696 — Whisper (Telegram social share)** | **4.2 ✅ · 5.1 via M1.7a** | Phases **1–4.2 ✅**; discuss quality tracked under 5.1 | Friend rec queryable; Phase C / playtest remaining | [M1_696_WHISPER.md](./M1_696_WHISPER.md) |
| **M1.7 — Friend playtest** | Planned (**after M1.68 + M1.7a 1–3 + M1.696**; M1.67 optional) | Telegram (polling on Mac or VM), 20–50 users; **memory hypothesis** interview script | Import → backlog decision → memory discuss → whisper | “Would you be upset if history disappeared?” majority yes |
| **M1.7b — Backlog decision surface** | **Deferred (post–M1.7)** | Structured backlog UX: Telegram formatted cards + inline buttons; optional Mini App / web board later | “You have N unread — pick one” with tap-to-choose; compare top 3 | Playtest asks for visual backlog; builds on M1.7a engine only |
| **M1.7d — Reading memory timeline & search** | **Deferred (post–M1.7)** | User-facing browse/search over `reading_events` + notes — rich memory cards (date, source, context) | “Show my reading year” · “Why did I love X?” with full context | Retention validates + users ask for history view unprompted; **GPT synthesis 2026-06** |
| **M1.696 v0.2 — Whisper sender outbox** | **Deferred (post–M1.696 4.x)** | Sender-side view: whispers sent, to whom, which book, note snippet | “What did I tell Simon?” · resend / follow-up | Nick survey + playtest whisper usage; depends on **4.1** redeem path |
| **M2.6 — Proactive memory nudges** | **Deferred (post-retention)** | Scheduled/contextual bot messages — backlog stale titles, friend rec reminders, import follow-ups | “You still haven’t read *River of Doubt* — Steve recommended it 3 weeks ago” | **7-day return** signal + exit interview appetite; **GPT synthesis 2026-06** |
| **M1.9 — Bookshelf photo import** | **Deferred (P2 onboarding)** | Photo → vision/OCR → title match → user confirm → same import path as paste | “Scan my bookshelf” → import 40+ books in one flow | Post-retention OR cohort won’t paste; **not** before M1.7 playtest |
| **M2 — Taste pillars** | Planned (after M1.7 or parallel late playtest) | **P1.1** + P3 taste job wiring + **structured user profile** for retrieve (preferred/avoid tropes & elements, pacing, profile query blob for open-ended rec) | “I hate horror” remembered; “next read” works without a crisp query | Pillar dislikes filter before top-k; profile blob drives M1.6 when user has history |
| **M2.5 — Taste follow-up UX** | Planned (after M2) | **P1.6** taste-reply routing + discuss/justify last picks | “Why I enjoyed X” connects to last recs, not auto–new search | User answers taste follow-up → discuss on prior picks; optional “search again” |
| **M2b — Experiential librarian** | Planned | **P1.5** (+ P1.5a proxy tags); **franchise series graph** (`series_id`, reading order) | Recs match *feel*; “start here in Middle-earth” with canon sequence | Fabio entry-point golden cases; Dostoevsky-style user gets introspective picks |
| **M3 — Catalog loop** | Planned | P1.2 + D3 approval queue (extends M1.75 pipeline) | Missing titles auto-added when source row complete | Backfill script + pending queue |
| **M4 — Complete beta** | Planned | **P2.1b** acquisition v2 + P1.3 discuss blurbs | Smarter buy/used links; format-aware channel picks | eBay/Google Books or playtest-driven channel priority |
| **M1.695 — `share_book` snippet** | **Deferred (post-M4 / low priority)** | Copy-paste acquisition snippet for SMS/iMessage — **not** Telegram Whisper | “Share links for The Martian” → compact paste block | Only if cohort asks; superseded for social demo by **M1.696** |
| **M5 — Latency hardening** | Planned (after M1.6 + M2) | Intake/planner fast paths, smaller prompts, caching, pool/scan tuning, streaming — **not** a substitute for M1.6 hybrid retrieve | Same quality, faster **whole turn** (intake + rec) | p95 targets met; no quality regression vs M1.6 baseline |
| **M6 — Scale** | Post-beta | P4 | 20–100 users | ANN + external queue |

---

## Priority order (what to run next)

**Value order (post-interview, D21):** reading memory capture (M1.68) → memory retrieval + backlog decisions (M1.7a) → whisper memory events (M1.696) → playtest retention → catalog/discovery polish only if retained.

| Order | Deliverable | Milestone |
|-------|-------------|-----------|
| 1 | ~~M1.6 steps 1–4~~ ✅ Shipped (fallback tier) | M1.6 |
| 2 | ~~M1.75f + M1.6f core~~ ✅ Shipped | M1.75f / M1.6f |
| 3 | ~~M1.68~~ ✅ Phases 1–9 complete | M1.68 |
| 4 | ~~M1.69~~ — `find_book` ✅ **frozen** | M1.69 |
| 5 | **M1.7a Phase 5.1** — Discuss synthesis **A+B+C ✅** → playtest; then **M1.696** Phase 5 polish | **Active** — commit/push C, then [M1_7a_DISCUSS_SYNTHESIS.md](./M1_7a_DISCUSS_SYNTHESIS.md) |
| 6 | **M1.67** — Oracle Cloud deploy *(optional)* | M1.67 — only if 24/7 needed before/during playtest |
| 7 | **M1.7** — friend playtest (20–50) — **memory hypothesis** | M1.7 |
| 9 | **M1.7b** — backlog decision surface (Telegram UX) — **if playtest retention** | M1.7b |
| 9b | **M1.7d** — reading memory timeline & search — **if playtest retention + history appetite** | M1.7d |
| 9c | **M1.696 v0.2** — whisper sender outbox — **if whisper adoption** | M1.696 v0.2 |
| 10 | **M1.65** — catalog miss fallback — **post-playtest, deprioritized** | M1.65 |
| — | ~~M1.6 validation backlog~~ — **frozen** until retention | M1.6 |
| — | **M1.9** bookshelf photo import — **P2**, post-retention | M1.9 |
| — | **M1.68b** Goodreads CSV — post-retention convenience | M1.68b |
| — | ~~M1.75d~~ catalog 100k — **frozen** until retention | M1.75d |
| 11 | P1.1 ambient taste pillars + `read_why` (D17) | M2 |
| 12 | P3 background taste extraction job | M2 |
| 13 | P1.6 taste follow-up routing | M2.5 |
| 13b | **M2.6** — proactive memory nudges — **if 7-day return + interview appetite** | M2.6 |
| 14 | Franchise **series graph** + reading order (Hardcover/Google optional) | M2b |
| 15 | P1.5 full experiential retrieve + works schema | M2b |
| 16 | P1.2 missed-search log + backfill hardening | M3 |
| 17 | P2.1b acquisition v2 + Tavily | M4 |
| 18 | **M1.695** — `share_book` copy-paste snippet (if still wanted) | M1.695 |
| 19 | M5 latency-only fixes (after quality baseline locked) | M5 |
| 20 | P4 scale (ANN, external queue) | M6 |

<details>
<summary>Completed / deferred items (reference)</summary>

| Order | Deliverable | Milestone |
|-------|-------------|-----------|
| — | ~~M1.75a–c, init_db_ol~~ ✅ | M1.75 |
| — | M1.6 hardening (anchor parse) — largely done; keep golden cases current | M1.6 |
| — | Household sub-profiles (`profile_id`) — only if playtest shows shared accounts | M3+ |
| — | **M1.695** `share_book` SMS/iMessage snippet — low priority; see § M1.695 | M1.695 |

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

**When:** After **M1.7 playtest** validates core loop. **`missing_books` log** (from **M1.65**, post-playtest) shows which titles hurt most. Finish **M1.6 → M1.68 → M1.696 → M1.7** on **15k** first; expand catalog from prioritized miss list, not blind scale.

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
- [x] **M1.75f** — `catalog_ip_tags.py`, text hygiene, rules enrich; hygiene batch on JSONL/DB
- [x] **M1.6f** — `reader_mode.py` wired in retrieve; TW-REG-067 juvenile block
- [x] **Why-blurb enforcement** — TW-REG-068; `recommend_notes.py`
- [ ] M1.6 **validation backlog** — **frozen** until M1.7 retention signal (§ below)
- [x] **M1.68** — Phases 1–9 ✅ (capture, notes, welcome, whisper API)
- [ ] **M1.68b** Goodreads CSV — **deferred** ([M1_68b_GOODREADS_IMPORT.md](./M1_68b_GOODREADS_IMPORT.md))
- [x] **M1.69** `find_book` route + acquisition links v0 (`ENABLE_PURCHASE_LINKS=1`) — **frozen**
- [x] **M1.696** Whisper — Phases **1–4.2 ✅** ([M1_696_WHISPER.md](./M1_696_WHISPER.md))
- [ ] **M1.67** Oracle Cloud deploy — 24/7 Telegram (**optional** — [M1_67_ORACLE_DEPLOY.md](./M1_67_ORACLE_DEPLOY.md))
- [x] **M1.7a** reading memory first Phases 1–4 — backlog + events + friend memory ([M1_7a_MEMORY_FIRST.md](./M1_7a_MEMORY_FIRST.md))
- [x] **M1.7a Phase 5.1** discuss synthesis — **A+B+C ✅** ([M1_7a_DISCUSS_SYNTHESIS.md](./M1_7a_DISCUSS_SYNTHESIS.md) § 2026-07-14)
- [ ] M1.7 friend playtest — **after M1.68 + M1.7a + M1.696** (M1.67 optional; prefer after 5.1C)
- [ ] **M1.7b** backlog decision surface — **post–M1.7**, if retention validates
- [ ] **M1.9** bookshelf photo import — **P2**, post-retention (before or instead of M1.68b per cohort)
- [ ] M1.65 catalog miss fallback (P1.8) — **post-playtest, deprioritized**
- [ ] M1.75d 100k ingest — **frozen** until retention signal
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

## M2.6 — Proactive memory nudges (post-retention)

**Problem:** **M1.7a** is **pull-only** — users must open the bot and ask. GPT suggested **proactive** “I remembered something for you” messages to drive **7-day return** and backlog completion without feeling like marketing spam.

**Goal:** Lightweight, **memory-grounded** nudges — always cite **their** data (note, friend, date), never generic catalog pitches.

**Job:** “Remind me what I already care about” · “Don’t let friend recs go stale.”

**Includes (v1):**

- **Stale backlog nudge:** want-list title untouched ≥ N days + optional `want_note` excerpt
- **Friend rec nudge:** `friend_recommendations` unredeemed/unread ≥ N days — “Steve suggested *X* because …”
- **Post-import follow-up:** 48h after first import — “Want help choosing from your N unread?”
- Delivery: Telegram scheduled message (cron / polling job); **opt-in** or soft default with `/quiet` escape
- Cap: max 1 proactive message / user / week (configurable)

**Includes (v2 — optional):**

- Mood-aware nudge (“something lighter from your backlog” — reuses M1.7a rank on small set)
- Whisper sender follow-up (“Simon hasn’t opened your whisper yet”) — only with privacy care

**Out of scope:**

- Catalog “new releases for you” digests
- Push without user history (cold acquisition)
- Email/SMS (Telegram-only for beta)

**Depends on:** **M1.7** positive retention signal; **M1.7d** optional but helpful for “view timeline” CTA in nudge footer; **M1.696 4.2** for friend rec nudges.

**Trigger to start:** Playtest **7-day return ≥ target** **and** exit interview question: “Would weekly reading reminders from *your* backlog help?” — majority yes.

**Playtest probe (capture appetite, do not build yet):** Add to M1.7 exit interview — “If the bot occasionally reminded you about a book you saved or a friend recommendation, would that feel helpful or annoying?”

**Effort:** v1 ≈ 2 sessions (scheduler + templates + caps); v2 mood ≈ +1 session.

**Exit criteria:**

- [ ] Nudge cites real `want_note` or friend reason — never hallucinated context
- [ ] User `/quiet` suppresses nudges for 30 days
- [ ] No nudge fires without ≥1 reading memory event on account
- [ ] Weekly cap enforced in tests

**Source:** GPT playtest synthesis 2026-06 — proactive weekly nudges; **after** timeline (M1.7d) if both rank high, ship timeline first (pull) then nudges (push).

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

### M1.6 validation backlog (**frozen** until M1.7 retention signal)

**Principle:** Rec pipeline remains **fallback tier** for discovery asks. **Do not block M1.68 → M1.7a → M1.696 → M1.67 (optional) → M1.7** on golden-query polish. Resume only if playtest shows users want more catalog discovery after memory features land.

| Item | Problem | Target |
|------|---------|--------|
| **Cold-start default audience guard** | Blank-slate user (≤3 seeds) → juvenile bleed without read-history anchor | Default adult/YA fiction stream unless seeds are MG/juvenile |
| **Title-token de-weighting** | Surface word in seed title (e.g. “Marriage” in *The Marriage Portrait*) bridges to pulp romance vector space | Penalize single-keyword matches across imprint/trope tiers |
| **Seed-cluster anchoring** | Embeddings flatten literary depth into isolated tokens | Build `retrieve_query_blob` from **set** of seed tropes/themes, not per-title keywords |
| **Imprint / mass-market penalty** | Literary seeds map to hyper-commercial pulp | Downrank mass-market romance / airport thriller when `adult_literary` mode (extend `reader_mode.py`) |
| **Franchise-entry golden cases** | “Where do I start with LOTR / Star Wars?” | TW-REG + `verify_m16_step3.py`; entry volume in top 3 |
| **Parent / MG golden cases** | “Books for my 8-year-old” | Promote MG; do not apply adult literary block |
| **Golden query holdout** | Trope-explicit + anchor-facet beats dense-only | `scripts/eval_holdout_recs.py` + CLI playtest |
| **Canonical title gaps** | *Fahrenheit 451*, *Animal Farm* missing from `books_ol` | Targeted seed ingest → M1.75d |
| **p95 retrieve+rerank benchmark** | Latency feel on M3 | M5 ops tuning if needed |
| **Decomposer region extraction hygiene** | `setting_regions` blob duplicates full query text (e.g. `Asia recommend a book…`) — noisy BM25 | Post–friend-test; prioritize only if playtest shows retrieve drift |
| **Niche catalog coverage gaps** | Thin Asia rom-com / Latin America thriller rows in 15k OL slice — query-first can't fix missing titles | Post–friend-test catalog expansion (M1.75d+) driven by `missing_books` + valued use cases |
| **Compound rec + catalog-miss anchor** | D4 playtest: *Demon Copperhead* not in catalog → unstable genre picks on fresh phone; `finished_book` not wired to anchor | **M1.65 P1.8c**; interim: in-catalog anchors for playtest demos |

**Source:** CLI playtest 2026-06-18; Gemini cold-start diagnosis (isolated blank-slate tests).

---

---

## M1.75f — Catalog audience & IP tags (data layer for D19) — ✅ Shipped (validate)

**Problem:** Open Library rows often mis-tag juvenile / licensed-IP books as generic `Adult`. Retrieve-only heuristics (`audience_filter.py`) mitigate but cannot fix bad catalog DNA at scale.

**Goal:** Enrich and hygiene the **catalog**, not just runtime filters.

**Shipped in repo:**

| Field | Values | Source |
|-------|--------|--------|
| `target_audience` | Middle Grade / Young Adult / Adult | Rules + `catalog_rules_enrich.py` (`m1.75f-rules-1`) |
| `structural_complexity` | Light / Moderate / Dense | Rules from description/subjects |
| `content_intensity` | Clean / Moderate / Gritty | Rules |
| `work_origin` | `standalone` / `series` / `licensed_ip` | `catalog_ip_tags.py` |
| `franchise_key` | optional slug (`middle_earth`, `star_wars`, …) | `catalog_ip_tags.py` + seed list |

**Also shipped:** `catalog_text_hygiene.py` (strip `nyt:*`, corrupt description block); `author_normalize.py`; hygiene via `catalog_hygiene_ol.py` / `scripts/hygiene_catalog_ol.py`.

**Open validation:**

- Spot-check mis-tagged juvenile rows after batch hygiene.
- Re-run hygiene when JSONL source updates.

**Effort:** ✅ Core done; validation ongoing.

---

## M1.6f — Reader mode engine (D19) — ✅ Shipped (validate)

**Problem:** One-size filters fail real users: literary adults need juvenile **blocked**; franchise newcomers need IP **promoted**; parents need MG **promoted**. Survey #1 job is vibe match (Elisa); Fabio’s franchise-entry pain is narrower but acute.

**Goal:** **`infer_reader_mode(read_list, user_msg, profile?)`** drives bidirectional retrieve affinity — not global blocklists.

**Shipped in repo (`app/reader_mode.py`):**

- Modes: `adult_literary`, `adult_genre`, `franchise_entry`, `mg_reader`, `parent_shopping`, `neutral`
- Literary downrank: licensed IP, cozy romance, gothic/vampire, mass-market romance, xianxia, Dan Brown when *Inferno* on list
- Juvenile hard-filter fix for `adult_literary` (empty filter pool bug fixed)
- Wired in `retrieve_pipeline.py` + `nodes/retrieve.py`; MMR lambda tuning per mode

**Open validation (→ M1.6 validation backlog):**

- “Start Lord of the Rings” → entry volume in top 3
- Parent/MG ask → juvenile promoted
- Cold-start ≤3 seeds → default audience guard

**Franchise reading order (full):** deferred to **M2b** (`series_id`, `series_position`, canonical order — optional Hardcover/Google per M2B contract §8).

**Depends on:** M1.75f catalog tags ✅.

---

## M1.65 — Zero-result catalog fallback (P1.8) — **deferred (post–M1.7 playtest)**

**Status:** **Not in scope for pre-playtest build.** Playtesters use in-catalog anchors for rec demos; missing titles log as custom reads with honest “not in catalog” copy (existing behavior). Full DNA-based miss fallback ships **after M1.7** when the miss list prioritizes ingest.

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

### P1.8c — Compound log+rec with catalog-miss anchor (playtest finding, 2026-06-18)

**Problem:** D4-style compound turns (e.g. *I just finished Demon Copperhead — what should I read next?*) when the anchor is **not in `books_ol`** hit `anchor_miss` with **no trope DNA** from a catalog row. On a **fresh phone** with zero prior reads, hybrid recall + rerank leans on LLM decompose (~27s intake), which is **non-deterministic** — the same prompt can yield genre-wrong picks (e.g. SF anthology instead of Kingsolver-adjacent literary fiction) while explain blurbs rationalize the mismatch.

**Root cause (today):**

| Gap | Effect |
|-----|--------|
| `finished_book` not wired to query anchor | Only “like X” / “similar to X” set `anchor_title`; “just finished X” does not |
| `anchor_miss` on high-profile title | Blob names the book but lacks enriched tropes/themes/pacing |
| Custom read on augment (no catalog id) | Retrieve taste profile stays empty on turn 1 |
| LLM decompose variance | Rerank pool reshuffles run-to-run |

**Interim (pre–M1.65):** Custom read + honest “not in catalog yet” copy (existing). Playtest rec demos with **in-catalog anchors** when possible. D4 streaming/format fix is separate (shipped).

**M1.65 additions:**

- Wire compound `finished_book` → `decompose_rec_query` anchor (same path as “like X”).
- On `anchor_miss`, run shared Qwen decompose on anchor title → canonical tropes/audience/pacing before hybrid search (D14 flow).
- Prioritize ingest from `missing_books` log (*Demon Copperhead*, *Unsheltered*, etc.).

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
| Blurbs cite **read-list tropes overlap** (structured, not prompt-only) | **✅ Shipped** | TW-REG-068; `recommend_notes.py` `ensure_why_blurb()` |

---

## M5 — streaming & latency deferrals

| Item | Milestone | Notes |
|------|-----------|-------|
| Stream recommend **LLM tokens** to stdout (discuss parity) | ✅ Shipped — `RECOMMEND_STREAM_SYSTEM` + `recommend_books_stream` |
| Stream **log_read** / **add_want** batch confirmations line-by-line | **M5** | List streaming shipped; log/want batch TBD |
| Telegram streaming for rec/list (not only CLI) | **M5** | `telegram_handlers` incremental send |
| Intake fast path; `keep_alive`; pool tuning | **M5** | After M1.6 quality baseline locked |

## M1.67 — Oracle Cloud deploy (24/7 Telegram) — **optional (pre-playtest)**

**Problem:** Dev laptops cannot run polling 24/7. Friends need the bot only when you're not coordinating sessions — or when corporate networks block `api.telegram.org`.

**Goal:** Run `run_telegram_polling.py` + Ollama on an **Oracle Cloud Always Free** ARM VM (~24 GB RAM) so the bot is up without your Mac.

**Default for now:** Build and test **M1.696** + memory features on **local Telegram polling**; coordinate playtest windows with users. Deploy Oracle only if you want hands-off 24/7 before or during M1.7.

**Implementation plan:** **[M1_67_ORACLE_DEPLOY.md](./M1_67_ORACLE_DEPLOY.md)** (phased checklist — same style as M1.68).

**Scope (v1):**

| Step | Task |
|------|------|
| 0 | User: Oracle account + ARM VM + SSH |
| 1 | Repo: `oracle_setup.sh`, `tomewhisperer.service`, `verify_m167_deploy.py` |
| 2–5 | VM bootstrap, `.env` + DB sync, Ollama, Python warmup |
| 6–7 | `check_telegram.py` on VM; M1.68 gates on real Telegram |
| 8–9 | systemd + reboot survival; deploy playbook |

**Out of scope (v1):** Auto-deploy on push; multi-VM scale; managed LLM API swap.

**Depends on:** M1.68 ✅ complete. **Does not block:** M1.696, M1.7a Phases 1–3.

**Use when:** 24/7 friend cohort without laptop babysitting — **or** dev network cannot reach Telegram API.

**Exit criteria:**

- `check_telegram.py` → OK on VM
- Message @TomeWhispererBot → reply within one turn
- Paste messy read/want → grouped import confirmation (M1.68)
- Bot survives VM reboot
- Quick reference: [DEPLOY_ORACLE.md](./DEPLOY_ORACLE.md)

**Effort:** Medium (1–2 sessions first deploy; ~15 min per code update after).

---

## M1.68 — Reading memory ingestion (P1.9) — ✅ complete

**Problem:** Survey users keep reading memory in **messy, fragmented** form (Notes app, mental lists, friend recs) — not structured Goodreads exports. A cold bot hides value until memory is captured.

**Goal (D15, D16, D21):** Fastest path from **chaos → structured memory**; welcome sets expectations; one-message bulk import with optional notes.

### Welcome message (shipped — memory-first)

On `/start` or first message when the user has **no reads and no prior turns**, send a **capability menu** (D15). Implemented in `app/onboarding.py`. Lead with **messy Notes paste**; **Decide · Discuss · Whisper · Find**.

### Import (Phases 4–7 ✅)

| Input | Parser | Action |
|-------|--------|--------|
| Messy paste / Notes export | `app/paste_import.py` | `import_*` + `read_note` / `want_note` |
| Prose, numbered, Q8 ratings | Phase 6 | + `rating` 5/4/2 |
| Chat single-line log | `app/read_log.py` Phase 7 | `log_read` + `read_note` |

### Deferred — M1.68b Goodreads CSV

See [M1_68b_GOODREADS_IMPORT.md](./M1_68b_GOODREADS_IMPORT.md). **Not** required for M1.68 exit.

**Reply pattern (D2):** Single confirmation + optional notes count + post-import nudge (*what should I read next?*).

**Full spec:** [M1_68_ONBOARDING.md](./M1_68_ONBOARDING.md). **Playtest:** [M1_7_DEMO_SCRIPT.md](./M1_7_DEMO_SCRIPT.md).

**Exit criteria:** ✅ All met (Phases 1–9).

---

## M1.69 — `find_book` route + acquisition links v0 (P2.1a, D20) — prototype gate

**Problem:** Survey participants name **acquisition** as a top friction point after choosing a title — Kindle vs Libby wait (Brandon, Melissa, Elisa), physical hunt (Ben, Omar), audiobook path (Benny, Mariaelena). Auto-appending links on every recommend reply **hurts latency** and dilutes the rec moment.

**Goal (D6 v0, D20):** Bridge discovery → reading channel via an **on-demand `find_book` route** — independent of recommend, like `discuss`. Code scaffold: `app/purchase_links.py`, `app/utils.py` (`amazon_link`), `ENABLE_PURCHASE_LINKS`.

### Architecture (target)

```
User: "help me find The Martian" / "where can I get #2?"
  → intake planner: action find_book (not recommend)
  → resolve title: named · ordinal · want-list · last discuss pick
  → catalog match (local) for isbn13 / metadata
  → assemble deep-link block (sync, no Tavily in v0)
  → reply with channels + honest "search page" copy
```

**Recommend path unchanged** — no link fetch, no extra LLM, no blocking I/O.

### Link channels (v0 — $0 deep-link templates)

| Channel | URL pattern | UX note |
|---------|-------------|---------|
| **Libby** | `https://libbyapp.com/search/library/all?query={title}` | Opens Libby search; user picks library |
| **Kindle / Amazon** | `/dp/{isbn13}` or `amazon.com/s?k={title+author}` + `AMAZON_AFFILIATE_TAG` | No live price in POC; affiliate tag required for compliance |
| **Audible** | Search URL with title | Audiobook cohort |
| **Spotify Audiobooks** | Search URL with title | Audiobook cohort |
| **Apple Books** | Search URL (optional) | iOS cohort |
| **Barnes & Noble** | Search URL with title | Physical / Nook cohort |
| **Public domain** | Project Gutenberg / Standard Ebooks / Internet Archive search | Heuristic on `first_publish_year` + subjects |
| **Open Library** | `https://openlibrary.org/search?q={title}` | Free borrow/read metadata; legal catalog source we already use |

### When `find_book` fires

| Trigger | Resolution |
|---------|------------|
| Explicit: “help me find *X*”, “where can I get *X*” | Title parse → catalog match |
| Ordinal: “links for #2”, “where can I get the second one” | `book_ids_recommended[1]` |
| After discuss: “where can I buy that one?” | Last discussed / referenced title |
| Want list: “how do I get *Title* on my want list?” | Want-list row match |
| **Not** on every `recommend` reply | — |

### v0 vs v0.5 vs M4 (link sourcing)

| Approach | Latency | Legal / POC fit | When |
|----------|---------|-----------------|------|
| **A. Runtime URL templates** (title + isbn13) | ~0ms | ✅ Search/deep links only; no scraping | **M1.69 v0** (recommended) |
| **B. Precomputed `acquisition_links` JSON on `books_ol`** | ~0ms at find time | ✅ Same templates, batch-written at ingest | Optional v0.5 if we want offline audit |
| **C. Tavily / web search per find** | +1–3s | ⚠️ Post-POC; rate limits | M4 P2.1b |
| **D. Retail APIs** (Google Books, eBay, AbeBooks) | varies | ⚠️ Keys + ToS | M4 P2.1b |

**Recommendation for demo:** **A** — pure string templates from catalog fields. No DB preload required; optional **B** later for canonical URLs on top 1k titles.

### Prompt / capability updates

- Set `ENABLE_PURCHASE_LINKS=1` in playtest `.env`.
- Planner + `prompts.py`: `find_book` as first-class action; remove “can't provide buy links yet” when enabled.
- M1.68 welcome lists **find book** as a capability.
- Honest copy: deep links open **search** pages; we do not verify Libby availability, hold queues, or live prices.

### Out of scope (v0 → M4 P2.1b)

- Live Libby availability API (no public API)
- eBay Browse API (used physical)
- Google Books API (pricing)
- AbeBooks affiliate API
- Tavily URL resolution (P2.2)
- Persisted format preference (“I only read audiobooks”) — collect in playtest; build in M4 or M2
- Auto-append links on recommend replies (rejected — D20)

**Depends on:** `books_ol` rows with `title`, `author`, `isbn13`.

**Exit criteria:**

- “Help me find *The Martian*” → multi-channel link block without a new catalog search.
- “Where can I get #2?” after rec → links for that pick only.
- Recommend reply has **no** link block (latency unchanged).
- No `links_unavailable_reply` on playtest golden path when `ENABLE_PURCHASE_LINKS=1`.

**Effort:** Small–medium (1–2 sessions).

---

## M1.696 — Whisper (Telegram social share)

**Implementation plan:** [M1_696_WHISPER.md](./M1_696_WHISPER.md) — **2026-07-13:** Phases **1–4.1 ✅**. **Next:** 4.2 → 5.

**Problem:** Survey job #5 — trusted network effect (Benny → Brandon). Users want to send a **personalized** book pick to a friend, not a generic link dump. Copy-paste acquisition snippets (M1.695) do not capture the “why you’ll love this” social moment.

**Goal:** At **any time**, User A picks a book from their **read list**, **want list**, or **last catalog rec**, adds a one-sentence personal note, and delivers via **hybrid Telegram transport**:

- **Warm path:** Friend already uses `@TomeWhispererBot` → bot sends whisper card to their bot chat.
- **Cold path:** Friend not on bot → sender uses native **`t.me/share/url`** share picker (pre-filled preview + deep link — **not** manual copy-paste).

User B opens the whisper (in-bot or via deep link), sees a **whisper card**, one-taps **Add to TBR**, then sees **M1.68 welcome + next steps** — not a dead end.

**Product constraint (v0):** Whisper is a **first-class LangGraph route** (like `find_book` / `discuss`) — **not** a post-recommend-only footer action.

**Telegram constraint (drives hybrid design):** Bots **cannot** post into User A ↔ User B private DMs as the sender. Warm delivery = bot chat; cold delivery = share sheet from sender's account.

**Architecture (fits existing stack):**

| Layer | Approach |
|-------|----------|
| **Routing** | Intake early-return → `action_plan: ["whisper"]` → `_run_whisper` in `action_runner.py` |
| **Storage** | `book_whispers` — token, sender, book fields, `source`, note, `recipient_tg_user_id`, `recipient_label`, expiry |
| **Book resolution** | `resolve_whisper_target()` — want list · read list · last rec ordinal · list ordinal · conversation focus (mirrors `find_book`) |
| **Multi-turn note** | `profile_json.pending_whisper` — same pattern as `pending_log_read`; optional recipient label (Phase 3a) |
| **Delivery** | **Hybrid** — warm: bot `sendMessage` to recipient; cold: `t.me/share/url` share picker |
| **Telegram (recipient)** | Pre-router in `telegram_handlers` for `/start whisper_{token}` + `callback_query`; inline keyboards |
| **Deep link** | `https://t.me/TomeWhispererBot?start=whisper_{token}` |
| **TBR save** | `add_to_want_list` (catalog id or custom row) |
| **Memory (M1.7a Phase 4)** | **M1.696 Phase 4.2** — on redeem: `friend_recommendations` + `reading_events` |

**Implementation phases** ([M1_696_WHISPER.md](./M1_696_WHISPER.md)):

| Phase | Deliverable | Research gate |
|-------|-------------|---------------|
| 1 | `book_whispers` + `friend_recommendations` schema; CRUD + tests | pytest ✅ |
| **2.1** | LangGraph route; core resolution (want/read title + last rec ordinal); sender text flow | **G5** ✅ |
| **2.2** | List ordinal + conversation focus + ambiguous clarifier | **G6** ✅ |
| **3a** | Recipient context + RequestUsers + Telegram client basics | — ✅ |
| **3b** | Dual delivery (warm in-bot + cold share path) | Manual warm + cold ✅ (2026-07-10) |
| **3c** | Share UI polish + polling callbacks | — ✅ |
| **4.1** | Recipient deep link → TBR → next-step confirmation (Telegram) | Manual E2E ✅ (2026-07-13) |
| **4.2** | Friend memory writes + “what did [name] recommend?” discuss + list footers | **G7** ✅ (interim: `test_whisper_memory.py`) |
| **5.1** | **M1.7a discuss synthesis** — A+B+C ✅ (A.5 post-playtest) | [M1_7a_DISCUSS_SYNTHESIS.md](./M1_7a_DISCUSS_SYNTHESIS.md) |
| 5 | Whisper polish + M1.7 demo gate | E1 regression optional |

**Research gates 🔬** ([RESEARCH_GATES.md](../research/RESEARCH_GATES.md) · **E7** · `whisper_gold.json`): **G5** before 2.1 ✅ · **G6** after 2.2 ✅ · **G7** after 4.2 · **G4** (E6) before M1.7. **M1.7a:** G1–G2 ✅ · G3 ⬜ E2 TBD.

**Scope (v0 — playtest-safe):**

- **Triggers (rule-based intake):** `whisper {title} to a friend` · `whisper second to a friend` · `whisper #N from my want list` · `whisper this to a friend` (conversation focus); alias `send … to a friend`
- Multi-source resolution: **read list**, **want list** (incl. custom import rows), **last rec ordinals** — no fresh rec required ✅
- Pending note collection (≥3 words) → whisper row → **warm or cold delivery** (Phase 3b–3c)
- Optional recipient label before note (Phase 3a′)
- `/start whisper_{token}` → whisper card → **Add to TBR** → consolidated next-step confirmation
- Token expiry (30 days); basic logging
- **Telegram-only** for delivery UI (CLI playtesters complete text flow; skip share UI)

**Out of scope (v0 — track for later):**

| Item | Target |
|------|--------|
| **“Say Thanks”** relay to sender | v0.2 |
| **Sender whisper outbox** (“what did I tell X?”) | **M1.696 v0.2** — see § M1.696 v0.2 |
| LLM-paraphrase routing (“tell my friend about that sci-fi one”) | Post-playtest |
| Title with **no** list/rec/catalog match | v0.2 — clarifier + suggest list |
| Auto-popup whisper after every recommend | Rejected — optional footer hint only |
| CLI / SMS / iMessage share | **M1.695** (deferred) |
| Whisper analytics dashboard | Post-playtest |
| python-telegram-bot SDK | Rejected — extend httpx client |
| Separate sync `sqlite3` whisper script | Rejected — use async `Store` |
| Share-URL as **only** delivery path | Rejected — hybrid warm + cold |

**Depends on:** M1.68 ✅ · M1.7a Phases 1–3 ✅ · Telegram bot via **local polling or VM**. **Does not require M1.67.**

**Does not depend on:** M1.65 catalog miss, M2 taste pillars.

**Exit criteria:**

- **Sender text flow** (want / read / last rec / list ordinal / focus) ✅ Phase 2.x
- **Warm delivery:** friend on bot receives whisper card in bot chat (Phase 3b).
- **Cold delivery:** share picker sends preview + deep link — not copy-paste (Phase 3b–3c).
- Recipient: link or in-bot card → **Add to TBR** → want list → **welcome + next-step CTAs**.
- Invalid/expired token → friendly error.
- pytest: CRUD, multi-source resolution, delivery path selection, TBR callback, expiry.
- Manual Telegram E2E on two test accounts (warm + cold paths).

**Playtest demo script (§ M1.7 — steps 6–7):**

| Step | User action | Expected behavior |
|------|-------------|-------------------|
| 6 | `whisper Code of Capital to a friend` → note → deliver *(Telegram)* | From **want list** — warm or cold path per friend |
| 7 | Friend opens link / in-bot card → Add to TBR; sender asks “what did [name] recommend?” | Memory stored; **M1.7a** friend-rec query works |

**Effort:** ~6–7 focused sessions (Phases 1–4.1 ✅ + **4.2** → 5 per [M1_696_WHISPER.md](./M1_696_WHISPER.md)).

**M1.7a alignment:** **M1.696 Phase 4.2** completes **M1.7a Phase 4** — `friend_recommendations` + `reading_events` + friend-rec discuss. Phase 4.1 ships recipient onboarding first.

---

## M1.7a — Reading memory first (D21) — prototype gate

**Problem:** Users already have books; interviews show pain is **remembering**, **organizing**, and **choosing** — not discovering strangers in a 15k catalog. Default `"What should I read next?"` still runs M1.6 catalog retrieve.

**Goal:** Reposition as **personal reading memory / decision support engine** — recommendations emerge from backlog + evidence + friend recs, ranked **for today**. Database is source of truth; LLM organizes evidence and explains — does not invent history or search catalog on backlog path.

**Architecture (two layers):**

```
User message (+ mood) → memory_retrieve (SQL, ≤15 BacklogCandidate + evidence)
                      → LLM rank 1–3, cite evidence
                      → (fallback) M1.6 catalog retrieve if backlog < 3 or "something new"
```

**Includes:**

- **`BacklogCandidate`** — in-memory view (title, author, `want_note`, friend evidence, read-memory hooks, catalog blurb); **no** new relationship table
- **`build_evidence_bundle()`** — structured bullets for LLM (D21.10); LLM organizes, does not invent
- **Backlog-first recommend** — default when want list ≥ 3; current message mood influences pick (D21.12)
- **`reading_events`** append-only table — import, log, note, friend rec, abandoned
- **Memory-aware discuss** — “why did I save X?”, compare want-list titles, friend rec queries
- **M1.6 as fallback** — explicit “something new”, genre/trope asks, thin backlog, TW-REG-004 read-history path
- **Metrics** — books imported, events created, backlog rec queries, 7-day return

**Out of scope (M1.7a):**

- `user_books` table or global user-derived catalog (**→ M1.7c** lazy enrichment)
- Dropping `read_list` / `want_list` tables (incremental migration only)
- New LangGraph nodes or vector DB
- Catalog expansion (M1.75d), M1.6 optimization, find_book v2

**Depends on:** **M1.68** (import + `read_note` / `want_note`). **Phases 1–3 ✅** shipped on Telegram. **Paused** — Phase 4 (whisper memory) ships with **M1.696**.

**Blocks:** **M1.7** playtest — must validate memory hypothesis, not catalog rec quality.

**Effort:** 2–4 focused sessions (Phases 1–3); +1–2 if Whisper memory wiring (Phase 4).

**Full spec:** [M1_7a_MEMORY_FIRST.md](./M1_7a_MEMORY_FIRST.md).

**Research gates 🔬** (run scripts before advancing — details: [research/RESEARCH_GATES.md](../research/RESEARCH_GATES.md)):

| Gate | When | Command |
|------|------|---------|
| **G1** | Before Phase 1 code | `python research/scripts/run_e1_routing_eval.py --label baseline_pre_m17a` |
| **G2** | Phase 1 exit — before Phase 2 | `python research/scripts/run_e1_routing_eval.py --label post_phase1` (≥85% memory-source accuracy) |
| **G3** | Evidence bundles exit — before Phase 3 | E2 ablation (script TBD) |
| G0 optional | Anytime | E3 catalog + E4 lock baselines |

**Exit criteria:**

- [ ] Want list ≥ 3 → `"What should I read next?"` picks from backlog, **cites evidence** from notes (not invented)
- [ ] Mood in message (“exhausted”, “something light”) influences backlog pick
- [ ] `"Why did I save [title]?"` answered from DB without catalog retrieve
- [ ] M1.6 path still works for `"recommend something new in sci-fi"`
- [ ] Revised M1.7 demo script (§ M1.7) passes CLI + Telegram

---

## M1.7c — Lazy book enrichment (deferred)

**Problem:** Custom / unmatched want-list titles lack catalog blurbs; backlog LLM relies on notes + title only.

**Goal:** **Organic catalog growth** — when users mention unknown titles, enqueue OL/metadata fetch; enrich `books_ol` (or linked row) for future evidence bundles. Not a blind 5M ingest.

**Trigger:** Post–M1.7a retention signal, or playtest shows metadata gaps hurt backlog rec quality.

**Depends on:** M1.7a evidence-bundle path shipped.

**Effort:** Medium (1–2 sessions).

**Full detail:** [M1_7a_MEMORY_FIRST.md](./M1_7a_MEMORY_FIRST.md) § M1.7c.

---

## M1.7b — Backlog decision surface — post-playtest UX

**Problem:** M1.7a delivers backlog-first advice as **Telegram prose** — correct logic, but users with 10–20 want-list books may want a **scannable decision view** (“which of my books should I read?”) without re-reading paragraphs.

**Goal:** Present the **same M1.7a decision engine** in a structured, low-friction surface — not a new recommend pipeline.

**Job:** “Help me choose from books I already know about.”

**Includes (v1 — Telegram):**

- Formatted backlog reply: up to 5 candidates with title, author, one-line `want_note` / friend reason
- Inline keyboard: `Pick #1` · `Compare top 3` · `Something lighter` · `Show more`
- Callback handlers wire to discuss / confirm pick / mood-filtered re-rank (still SQL + LLM on small set)
- Post-import nudge: “You have N unread — want help choosing?” (after M1.68 / M1.9 import)

**Includes (v2 — optional, later):**

- Telegram Mini App or lightweight web view: swipe/compare cards, mood chips
- Design north-star: external mockups (Canvas / MCP) — **not** required for beta

**Out of scope:**

- Catalog retrieve (M1.6) as default on this screen
- New memory schema (uses `want_list`, `want_note`, `friend_recommendations`, `reading_events`)
- Replacing Telegram as primary surface for playtest cohort

**Depends on:** **M1.7a** Phases 1–3 shipped; **M1.7** playtest shows users want richer backlog UX OR retention signal positive.

**Trigger to start:** Majority of playtesters use backlog rec **and** ask for “see all options” / “compare” / visual list.

**Effort:** v1 Telegram ≈ 1–2 sessions; v2 Mini App ≈ 3–5 sessions.

**Exit criteria:**

- [ ] User with 10+ want books gets card-style reply + working inline buttons
- [ ] `Pick #1` does not trigger catalog retrieve
- [ ] TW-REG / Suite 6 extended for button callbacks
- [ ] No regression on M1.7a text-only path

---

## Post-playtest idea backlog — GPT synthesis (2026-06)

**Purpose:** Single parking lot for ideas from external playtest review (GPT) that **align with D21** but are **not yet scheduled**. Pull by iteration signal after **M1.7** — do **not** build before retention validates.

**Already covered elsewhere (not duplicated here):** friend recipient memory → **M1.696 4.2**; backlog decision prose engine → **M1.7a**; structured backlog UX → **M1.7b**; catalog retrieve polish → **M1.6 / M1.75d frozen**; acquisition links → **M1.69 frozen**.

| Idea (GPT) | Milestone | Trigger to start |
|------------|-----------|------------------|
| Reading Memory Timeline UI | **M1.7d** | Users ask to “see my history” or unprompted memory browsing |
| Searchable rich memory cards | **M1.7d** | Same + heavy use of “why did I save/love X?” discuss |
| Proactive weekly nudges | **M2.6** | Positive **7-day return** + exit interview wants reminders |
| Sender “who I told what” outbox | **M1.696 v0.2** | Whisper sends ≥ N per user; Nick-style “what did I tell Simon?” |

---

## M1.7d — Reading memory timeline & search (post-playtest)

**Problem:** **M1.7a** writes `reading_events` (import, finish, whisper, ask) and discuss answers from notes — but there is **no user-facing life story**. Users cannot browse, search, or skim “what happened in my reading life this year.” GPT flagged this as the natural complement to memory-first positioning.

**Goal:** Make accumulated reading memory **visible and searchable** — not a new recommend pipeline.

**Job:** “Show me my reading story” · “Find that note about why I loved X.”

**Includes (v1 — Telegram):**

- Chronological **memory timeline** reply: added / finished / whispered / asked events with date + one-line summary
- **Search** over `want_note`, `read_note`, `friend_recommendations.reason`, event payloads — ranked snippets with source (self · friend · import)
- Rich **memory card** format: title, author, note excerpt, date, source label, optional “similar reads from your history” (SQL on same user, no catalog retrieve)
- Triggers: `show my reading timeline` · `what did I read this year?` · `find my note about [title]` (rule-based intake, like `find_book`)

**Includes (v2 — optional):**

- Filter chips: finished only · friend recs · backlog adds
- Export snippet (copy-paste block for journaling apps)

**Out of scope:**

- Social feed / public profiles
- Replacing discuss for deep “why” questions (timeline = browse; discuss = reasoning)
- Catalog discovery as default on this surface

**Depends on:** **M1.7a** Phases 1–3 ✅; **M1.696 4.2** for friend-sourced events; **M1.7** playtest shows retention on memory, not just one-session wow.

**Trigger to start:** Playtesters use memory discuss **and** ask for history view **or** exit interview ranks “see my reading life in one place” highly.

**Effort:** v1 Telegram ≈ 2–3 sessions; v2 filters ≈ +1 session.

**Exit criteria:**

- [ ] User with import + whispers gets ordered timeline without manual SQL
- [ ] Search returns correct note for golden title within top 3
- [ ] No catalog retrieve on timeline/search routes
- [ ] TW-REG extended for timeline + search golden cases

**Source:** GPT playtest synthesis 2026-06 — “Reading Memory Timeline”; complements **M1.7b** (decision surface) without duplicating backlog pick UX.

---

## M1.696 v0.2 — Whisper sender outbox (post-playtest)

**Problem:** **M1.696** v0 optimizes **recipient** redeem + friend memory (“what did Steve recommend?”). Senders have no recall of **what they told whom** — Nick survey signal.

**Goal:** Sender-side **outbox** of whispers sent: book, recipient label, note snippet, date, delivery path (warm/cold).

**Job:** “What did I tell Simon?” · “Did I already whisper *Code of Capital*?”

**Includes:**

- Query `book_whispers` by `sender_tg_user_id`; list recent with recipient label + title + note preview
- Intake triggers: `what did I tell [name]?` · `my whispers` · `who did I whisper to?`
- Optional: tap to **resend** or **whisper again** to same label (reuses Phase 3 delivery)

**Out of scope:** Read receipts; “Say Thanks” relay (separate v0.2 item in [M1_696_WHISPER.md](./M1_696_WHISPER.md)).

**Depends on:** **M1.696** Phases **3b–4.1** (whispers persisted + redeem path live).

**Trigger to start:** ≥2 whispers sent per active playtester **or** unprompted sender recall questions.

**Effort:** Small (1 session).

**Exit criteria:**

- [ ] Sender sees last N whispers with correct recipient + book
- [ ] Name filter matches `recipient_label` case-insensitively
- [ ] No leak of other users’ whispers

---

## M1.9 — Bookshelf photo import (P2 onboarding)

**Problem:** Physical-book readers won’t type or paste 40+ titles — friction blocks memory investment even when paste works for Notes users.

**Goal:** **Zero-friction reading memory import** from a **bookshelf photo** — onboarding only, not discovery.

**Job:** “Import my library without typing.”

**Pipeline (no recommend at end):**

```
User sends photo(s) of bookshelf (vertical spines)
  → vision/OCR extracts title (+ author when visible)
  → fuzzy match Open Library / local catalog
  → reply: "Found 96 — 92 confident, 4 need you — Import?"
  → user confirms / fixes rows
  → batch_log_reads / batch_add_wants + reading_events (same as M1.68 paste)
  → optional nudge: "Want help choosing from unread?" → M1.7a (not auto-rec)
```

**Product constraints:**

- **Bookshelf mode** — vertical spines; discourage stacked/pile photos in copy
- **Confirmation required** — never silent import of low-confidence spines
- **No LLM recommend** after scan — memory first, decision assistant second
- Reuse M1.68 import confirmation + `MAX_IMPORT_TITLES` cap

**Onboarding rank:** #2 after paste (above Goodreads CSV per interview synthesis).

**Out of scope (v1):**

- Kindle/screenshot OCR, spine training, 360° room scan
- Auto-shelf vs read vs want classification (default: all → want or prompt)
- Paid API without playtest budget approval (D13) — evaluate local vision vs API at implementation time

**Depends on:** **M1.68** text import solid; **M1.7** playtest completed; retention or explicit “I’d photograph my shelf” signal.

**Does not block:** M1.7 playtest — **do not build before M1.7**.

**Effort:** ≈ 2–3 focused sessions (Telegram photo handler + vision + match + confirm UI).

**Exit criteria:**

- [ ] Single bookshelf photo → ≥80% of visible spines offered for import after confirm
- [ ] Low-confidence rows shown for user edit/skip
- [ ] Imported books appear on want/read list; optional `reading_events`
- [ ] No automatic catalog recommendation in same turn

**Priority vs M1.68b:** Build **M1.9 before M1.68b** if playtest shows physical-library owners; build **M1.68b first** if someone has Goodreads export and asks.

---

## M1.7 — Friend playtest (prototype release)

**Goal:** 20–50 users, ~1 hour session, validate **reading memory retention** — not catalog discovery quality.

**Hypothesis (D21):** “Can TomeWhisperer become the **system of record** for someone's reading life?” Success = users import history, use backlog decisions, and would be **annoyed if data disappeared**.

**Prerequisite milestones (all required):** M1.6 (fallback) + **M1.68** + **M1.69** ✅ + **M1.7a** + **M1.696**.

**Recommended before playtest:** **M1.7a** memory-first UX + **M1.696** Whisper (friend rec as memory event).

**Setup:**

- Run bot via **local Telegram polling** (`python scripts/run_telegram_polling.py`) — coordinate sessions with friends; **or** Oracle VM (M1.67) if 24/7 needed.
- `CATALOG_SOURCE=openlibrary`; onboarding + backlog rec + memory discuss + Whisper live.
- `ENABLE_PURCHASE_LINKS=1` for find_book demo only.
- Collect: import depth, backlog rec usage, memory discuss queries, whisper sends, **7-day return**; secondary: misfires, missing titles (→ M1.65 / M1.75d backlog if retention proven).

### Prototype demo script (gate before inviting friends)

| Step | User action | Expected bot behavior |
|------|-------------|----------------------|
| 1 | New user `/start` | **M1.68** welcome — memory-first framing (import · decide · discuss · whisper · find) |
| 2 | Paste annotated read + want lists | Batch import + notes saved (`reading_events` after M1.7a) |
| 3 | “What should I read next?” | **M1.7a** — picks from **want backlog**, cites notes — not catalog strangers |
| 4 | “Why did I save [title]?” | **M1.7a** memory discuss — answer from `want_note` / events |
| 5 | “Recommend something completely new in [genre]” | **M1.6 fallback** — catalog retrieve demo |
| 6 | `whisper Code of Capital to a friend` → reason → share *(Telegram)* | **M1.696** — from **want list**; friend TBR + reason stored as memory |
| 7 | Friend: “What did [name] recommend?” | **M1.7a** — friend recommendation query |
| 8 | “help me find #1” | **M1.69** `find_book` (unchanged, optional) |

### Playtest interview questions

- Did you import your reading history?
- Did you add books to your backlog?
- Did you save friend recommendations?
- Did TomeWhisperer help you choose from books you **already knew about**?
- Would you be annoyed if your reading history disappeared?
- Would you want to **browse or search** your reading history in one place? *(→ **M1.7d** appetite)*
- If the bot occasionally reminded you about a saved book or friend recommendation, would that feel **helpful or annoying**? *(→ **M2.6** appetite — do not build until signal)*

### Playtest tiers (2026-07)

| Tier | Scope | Validates |
|------|-------|-----------|
| **Tier 1** | Acts 1–7 minus whisper (or whisper optional) | Memory import, backlog rec, discuss, find_book — **retention hypothesis core** |
| **Tier 2** | Full script incl. whisper + friend memory | GPT Q5 “whisper context” + **M1.696 4.1 / 4.2** required |

**Exit criteria:**

- Majority “would use again” / would be upset if history lost.
- Qualitative signal on **memory value** stronger than catalog rec praise.
- Missing-title backlog reviewed for **post-retention** M1.75d / M1.65 — not blocking memory validation.

**Survey alignment (post-interview):** Memory + backlog (#1–2) → **M1.7a**; friend network (#4) → **M1.696**; vibe discovery (#5) → **M1.6 fallback**; where-to-get (#6) → **M1.69** frozen; franchise (#7) → **M2b** post-retention.

**Not a pure code milestone** — operational; gates wider beta and paid enrichment only if memory retention validates.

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
| **Now (pre-M2)** | Prompt + code: blurbs include mandatory **Why I think you'll like this** tied to read list (TW-REG-068); sentiment on log sets rating only |
| **M2** | Persist `read_why` / aspect tags; blend into `profile_query_blob` + BM25 tokens for retrieve |
| **M2.5** | User answers “why you enjoyed…” → discuss on last picks + merge into pillars (not a new catalog search) |
| **M2b** | Experiential overlap uses why-aspects + book experiential tags |

**Anti-preferences:** `disliked_elements` / `avoid_tropes` applied **before** vector/BM25 (Gemini “safenet” for reading slumps).

---

## M5 — Latency-only fixes (quality-first track)

**Principle:** Quality stack first (**M1.75 → M1.6 → M1.68 → M1.7a → M1.696 → M1.67 (optional) → M1.7 playtest**), then whole-turn speed **without degrading memory UX**. Catalog retrieve is fallback tier only.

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
| **Acquisition vs discovery priority** | Survey shows both matter; temptation to ship links before vibe matching | **M1.6 + M1.75f + M1.6f** ✅ demo-ready; **M1.65 → M1.68 → M1.69** before M1.7; links via **`find_book` route only** (D20) — not on every rec |
| **Global juvenile block vs parent use case** | Adult filter broke MG for parents | **D19:** bidirectional modes — block only in `adult_literary`; promote in `parent_shopping` / `mg_reader` |
| **Franchise downrank only** | Star Wars wrong for literary list; Fabio wants entry guidance | **D19:** downrank in `adult_literary`; **uprank+lock** in `franchise_entry`; full order in M2b |
| **Lexile / grade / age_min fields** | Gemini suggests school metrics | **Reject** — D11 `target_audience` + complexity/intensity; no Lexile in POC |
| **Links on request vs auto-append** | Old D6 said non-blocking append | **Rejected for v0:** D20 `find_book` on demand; rec path stays link-free for latency |
| **Goodreads import** | Minority use Goodreads exports | **M1.68b** deferred — paste-first per D16/D21; CSV when retention validates |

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
- Goodreads profile scrape or OAuth (**M1.68b** CSV only, deferred)
- Auto-append acquisition links on every recommend reply (D20 — use `find_book` instead)
- Promising exact edition/format during recommendation (D9 — channel links are search pages, not edition picks)
- **M1.696 Whisper** v0 deferrals: “Say Thanks”, LLM paraphrase routing, CLI share, whisper analytics, unmatched free-form titles (see § M1.696 out-of-scope table)
- **M1.695** `share_book` SMS/iMessage copy-paste snippet — deferred until post-**M4** or explicit cohort ask

---

## M1.695 — `share_book` route (copy-and-text-a-friend) — **deferred**

**Status:** **Deferred — post-M4 / low priority.** Not useful for the current prototype demo. Social sharing for the friend playtest is covered by **M1.696** (Telegram Whisper).

**Problem (original):** A shareable link block could help the trusted-network job, but embedding it in every `find_book` reply makes acquisition output too bulky.

**Goal (if ever built):** On-demand route — e.g. “share links for #2” — reusing `build_shareable_snippet()` from `app/acquisition_links.py` as a compact SMS/iMessage paste block (not the full 3×3 find block).

**Scope (when built):**

- Intake action `share_book` (explicit user ask only).
- Resolve title same as `find_book` (named · ordinal · discuss focus · pronoun).
- Plain-text snippet optimized for SMS/iMessage paste.

**Out of scope:**

- Telegram native share / Whisper (**M1.696**)
- Auto-append on recommend replies (D20)
- Affiliate tracking; deep analytics on shares
- Replacing or duplicating M1.696 gift-card UX

**Depends on:** **M1.69** ✅ (`find_book` link builders + title resolution).

**Exit criteria:**

- “Share links for The Martian” → compact copy-paste block only (no full find_book sections).

**Effort:** Small (≤1 session). **Not blocking anything** — revisit only if playtest cohort explicitly asks for non-Telegram link sharing.

---

## Next step (start here)

**Immediate:** Telegram smoke Phase **C** → push → **M1.696** Phase 5 polish → **M1.67** *(optional)* → **M1.7** video playtest → **A.5** post-playtest.

1. **M1.7a Phase 5.1:** Discuss synthesis A+B+C ✅ — [M1_7a_DISCUSS_SYNTHESIS.md](./M1_7a_DISCUSS_SYNTHESIS.md) ← **commit/push C, shelf enrich, then playtest**
2. **M1.696:** Phase 5 polish — [M1_696_WHISPER.md](./M1_696_WHISPER.md) (4.2 ✅)
3. **M1.67:** Oracle deploy *(optional)* — [M1_67_ORACLE_DEPLOY.md](./M1_67_ORACLE_DEPLOY.md) · quick ref [DEPLOY_ORACLE.md](./DEPLOY_ORACLE.md)
4. **M1.7:** friend playtest — [M1_7_DEMO_SCRIPT.md](./M1_7_DEMO_SCRIPT.md)
5. **Post-playtest:** Phase **A.5** tiered read ranking · then M1.7b · **M1.7d** · **M1.696 v0.2** · etc. if retention validates

---

## Handoff for new chat

> **Where we are (2026-07-14):** M1 + M1.5 + M1.75 + **M1.6** + **M1.75f** + **M1.6f** + **M1.69** + **M1.68** ✅ + **M1.7a Phases 1–4** ✅ + **M1.696 Phases 1–4.2** ✅. **Product refocus:** reading memory / **decision support** (D21).
>
> **You are here:** **M1.7a Phase 5.1 Discuss synthesis** — **A ✅ B ✅ C ✅**. Branch: `m696-whisper-phases-1-2`. Source of truth: [M1_7a_DISCUSS_SYNTHESIS.md](./M1_7a_DISCUSS_SYNTHESIS.md).
>
> **Do not implement A.5** until after M1.7 playtest. Order: **Telegram C smoke → playtest → A.5**.
>
> **Key files:** `app/prompts.py` (`CROSS_BOOK_FIT_RULES`), `app/memory_retrieve.py` (`pick_read_contrast_titles`), `app/discuss_utils.py`, `app/llm.py`, `app/action_runner.py` (`_run_discuss`).
>
> **Playtest account:** `tg:5988752925`. Runtime: `python scripts/run_telegram_polling.py` · `@TomeWhispererBot` · `data/tomewhisperer.db`.
>
> **Deferred:** Goodreads CSV → **M1.68b**; lazy enrichment → **M1.7c**; bookshelf photo → **M1.9**; backlog decision UI → **M1.7b**; memory timeline → **M1.7d**; whisper sender outbox → **M1.696 v0.2**; proactive nudges → **M2.6**. Catalog retrieve = fallback tier.
>
> **Survey priority (post-interview):** (1) reading memory capture → **M1.68**, (2) backlog decisions → **M1.7a**, (3) friend network → **M1.696**, (4) catalog discovery → **M1.6 fallback**, (5) find book → **M1.69** frozen.
>
> **Prototype gates:** **M1.68** messy import. **M1.7a** before playtest. **M1.696** Whisper. **5.1** conversation quality before video playtest.
>
> **Deferred:** M1.68b Goodreads CSV; M1.695 SMS snippet; M1.6 validation backlog; M1.75d catalog scale — until retention signal.

Speak **English** in all user-facing docs and bot copy.
