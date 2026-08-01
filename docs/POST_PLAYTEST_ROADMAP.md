# TomeWhisperer Post-Playtest Roadmap Milestones (v1.1)

Living plan for **after M1.7 playtest + survey round 2+ (~40 responses)**. Companion to [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) (pre-playtest / Phase 1 memory retention). **English.**

**Last updated:** 2026-07-31 — Resequenced around **open moments** (Capture → Why → People → Finish → Read Next → Find → Import). **M1.9 photo/screenshot ingest ✅** (Telegram path + locked gold pack). Next: **unified provenance + Why is this here?**

**Moved from pre-playtest roadmap:** M1.9 · M1.68b · M1.7c · M1.7b · M1.7d · M1.696 v0.2 · M2.6 (and related capture/UI ideas). Specs below are authoritative; old doc keeps stubs only.

**Regression / quality:** [tests/POST_PLAYTEST_REGRESSION.md](../tests/POST_PLAYTEST_REGRESSION.md) · `python scripts/verify_photo_ingest_gold.py --locked`

---

## Product thesis (locked post-survey)

**What surveys validated**

> People repeatedly describe the same pain unprompted: they’d miss **why they saved a book**, **reading history**, **notes**, and **friend recommendations**. That is one asset — **personal reading memory**.

**What surveys did *not* ask for**

> A smarter catalog AI, a native reading app, a social feed, or another standalone destination they must live in. Users rarely asked for “more AI”; they asked for **better memory**.

**Beta sentence (v1.1)**

> **TomeWhisperer remembers your reading life so you don’t have to.**  
> Recommendations are the *payoff* of memory — not the product.

**Hardest remaining uncertainty**

> Can capture be so effortless that people actually build memory over years — **without** downloading “another app” as their primary habit?

**Kill criterion (only after this roadmap’s capture + WHY loop)**

> After frictionless ingest (photo / screenshot / URL / CSV / share) **and** reliable “why is this here?” recall, if people still say they don’t care about remembering their reading life → stop. Until then, the objection is **effort** or **unqueryable memory**, not **value**.

**Strategy for the next 2–3 months (updated)**

> 1. Finish making **every capture** write the same rich memory (provenance).  
> 2. Make memory **queryable** in the moments people open the bot (Why / Who / What I thought / Person / Read Next).  
> 3. Default **finish → reflection** so memory compounds.  
> 4. Only then expand **import + distribution** (CSV, URL, web, Chrome, iOS).  
> Do **not** expand catalog recommendation capability. Keep SQLite + Ollama; optional cloud OCR / object storage only when needed.

---

## Open moments (product north star)

Don’t think in feature checklists. Think in **moments when someone reaches for TomeWhisperer**.

| # | Moment | Experience | Beta priority |
|---|--------|------------|---------------|
| 1 | I found something worth remembering | Photo / screenshot / Whisper / paste (+ later URL) with **provenance** | P0 |
| 2 | A friend recommended something | Whisper → one-tap Add | P0 (exists → deepen) |
| 3 | Why did I save this? / Who recommended? / What did I think? | Signature memory queries | P0 |
| 4 | I finished reading | One-message reflection | P0 |
| 5 | What should I read? | Memory-backed **Read Next** (cites history) | P0 |
| 6 | Everything from [person / Lex / BookTok] | People & source recall | P0 |
| 7 | Where can I get this? | Kindle / Libby / Audible links | P1 (have → wire) |
| 8 | I already have 700 books | CSV / Goodreads export | P1 (adoption) |
| 9 | Talk across my library | Compare / theme / emotional search | **Later** (needs dense notes) |
| 10 | Friend trust % / social / streaks / Year in Review | — | **Not beta** |

---

## Survey signal summary (round 2+)

| Theme | Signal | Implication |
|-------|--------|-------------|
| Remember WHY / notes / history | Near-universal among fans | Memory is the product |
| Personalized + **friend** recs | Converge on same asset | Provenance > new rec engine |
| “Won’t download another app” | Repeated | Distribution later — thin clients after query loop works |
| Photo / one-click / import asks | Repeated | Capture family P0 — **photo ✅**; provenance next |
| Catalog discovery praise | Weak / secondary | Keep M1.6 as fallback; don’t polish golden queries |

**Confidence scores (GPT synthesis, adopted):** Problem 9/10 · Current solution 6.5/10 · Distribution 4/10 · Long-term potential 7.5/10 (if capture compounds).

---

## Locked decisions (post-playtest)

| # | Topic | Decision |
|---|--------|----------|
| PP1 | **Product is memory, not discovery** | Capture → retrieve → decide. Catalog retrieve stays fallback (D21 unchanged). |
| PP2 | **Capture family is one pipeline** | Photo · screenshot · URL · CSV · Whisper all end at: confirm → `batch_log_reads` / `batch_add_wants` + notes + `reading_events` + **provenance**. |
| PP3 | **OCR-first for images** | Apple Vision (default) / cheap cloud OCR → text → same import as paste. No co-resident heavy VL + `qwen2.5:14b` on 18GB for v1. |
| PP4 | **Confirm before silent import** | Low-confidence rows always shown for edit/skip. Never silent bulk import. |
| PP5 | **Group notes, not whole-shelf notes** | Multi-select subset → shared `want_note` / friend provenance (web UI preferred). |
| PP6 | **Web capture = distribution escape hatch** | Ships **after** Telegram WHY / Read Next loop is solid — not before provenance. |
| PP7 | **Thin iOS / Chrome = infrastructure** | Share Sheet / extension after web capture API. **Not** a reading app. |
| PP8 | **Chrome before App Store when desktop capture matters** | Extension after web API; not before memory queries. |
| PP9 | **No Goodreads/Kindle OAuth sync** | CSV **export** import (M1.68b) yes. Scrape / OAuth / continuous sync no. |
| PP10 | **No stack rewrite for 30–90 days** | Stay on SQLite + local embeddings + Ollama. |
| PP11 | **“Because…” reasoning is polish, not a new engine** | Always cite note / friend / sequence. No new retrieve/rerank rabbit hole. |
| PP12 | **Insights / nudges after dense memory** | M2.6 only when capture is feeding the DB weekly **and** WHY queries work. |
| PP13 | **WhatsApp last among chat surfaces** | Link → web first; Business API later. |
| PP14 | **Sequence: provenance → query → finish → Read Next → import/distribution** | Do not build CSV/web/Chrome before Why / Read Next are trustworthy. |
| PP15 | **Photo quality via locked gold pack** | Hi-res + **Telegram-compressed** fixtures; never loosen old thresholds to pass new cases. |

### Explicitly do **not** build yet (beta)

| Defer | Why |
|-------|-----|
| Native reading experience | Not the wedge |
| Social feed / ratings network | Surveys want memory, not Goodreads clone |
| Kindle deep sync / Goodreads OAuth | Export CSV + photo cover the seed job |
| Complex catalog recommendation engine | Fallback tier; frozen M1.6 polish |
| Weekly insights before capture + WHY | Empty / creepy without dense **queryable** memory |
| Replatform to Postgres/Supabase | Premature at &lt;50 validating users |
| Friend trust % graph | Needs finish outcomes; post-beta |
| Highlight / theme OS / flashcards / Year in Review | Wrong stage |
| Cross-book “disagree” / emotional search as product | Needs dense notes first |

---

## Validation phases (updated)

| Phase | Goal | Status |
|-------|------|--------|
| **1 — Prove memory retention** | Users entrust memory; backlog decisions work | ✅ Playtest + surveys |
| **2 — Effortless memory input** | Photo / screenshot / Whisper / paste | ✅ **M1.9 done**; provenance unify **← next** |
| **3 — Memory becomes useful** | Why / Who / Finish reflection / Read Next / People | **← Active** |
| **4 — Seed & meet users where they are** | CSV · URL · web · Chrome · thin iOS | After Phase 3 |
| **5 — Smarter surfaces** | Dashboard · timeline · nudges | After dense weekly capture |

---

## Prototype path (v1.1 — moment-ordered)

```
✅ M1.68 paste · ✅ M1.7a memory-first · ✅ M1.696 whisper · ✅ M1.69 find_book
✅ M1.7 playtest/surveys · ✅ M1.9 photo + screenshot ingest (+ Telegram gold pack)

→ M1.91  Unified capture provenance              ← **NEXT**
→ M1.73  Why is this here? (memory query harden)
→ M1.74  Telegram book detail card
→ M1.72  Friend & source recall                  (pulled earlier)
→ M1.71  Post-finish reflection (+ light sessions)
→ M1.8   Read Next + “because…” citation hard requirement
→ M1.69b Find links wired onto detail / after pick

—— beta-ready query loop ——

→ M1.68b Goodreads CSV                           (adoption)
→ M1.92  URL ingest
→ M1.93  Web capture page
→ M1.7c  Lazy book enrichment                    (parallel OK once imports grow)

—— post-beta distribution ——

→ M1.94  Chrome extension
→ M1.95  Thin iOS Share Sheet
→ M1.7b  Simple dashboard
→ M1.7d  Memory timeline & search
→ M2.6   Insights / nudges
→ M1.96  WhatsApp
→ M1.696 v0.2 Whisper sender outbox
```

**Legend:** **Have** = ships · **Modify** = exists, harden · **Build** = new thin layer

---

## Milestones (execution order)

### Active / beta path

| Milestone | Status | Build vs modify | User sees | Exit criteria |
|-----------|--------|-----------------|-----------|---------------|
| **M1.9 — Photo + screenshot ingest** | ✅ **Done** | Have | Scan shelf / cover / screenshot → confirm → want | Locked gold pack green; confirm; no auto-rec |
| **M1.91 — Unified provenance** | **Next** | **Modify** writers | Every add stores why / who / source / when | Photo, paste, whisper same shape; WHY answerable |
| **M1.73 — Why is this here?** | Planned | **Modify** discuss/memory_query | `why did I save…?` cites memory | Fail closed if no evidence when data exists |
| **M1.74 — Book detail (Telegram)** | Planned | **Build** thin | One book: status, WHY, notes, find | No full web app required |
| **M1.72 — Friend & source recall** | Planned | **Modify** (+ light Build for source_label) | Everything Peter / Lex / BookTok recommended | Lists only stored provenance |
| **M1.71 — Finish → reflection** | Planned | **Modify** log_read | After finish: “What stood out?” | Note feeds WHY + Read Next |
| **M1.8 — Read Next + because…** | Planned | **Modify** recommend | “What should I read?” cites history | No bare “Read this.” on backlog path |
| **M1.69b — Find attach** | Planned | **Modify** | Links on detail + after pick | M1.69 reuse |

### Beta adoption (after query loop)

| Milestone | Status | Notes |
|-----------|--------|-------|
| **M1.68b — Goodreads CSV** | Planned | Biggest seed ROI once WHY works |
| **M1.92 — URL ingest** | Planned | Same pipeline + provenance |
| **M1.93 — Web capture** | Planned | Distribution escape hatch |
| **M1.7c — Lazy enrichment** | Planned | Parallel when customs flood |

### Post-beta / later (moved out of near-term queue)

| Milestone | Status | Why later |
|-----------|--------|-----------|
| **M1.94 — Chrome extension** | Later | Needs capture API; after web |
| **M1.95 — Thin iOS Share Sheet** | Later | After web API / usage |
| **M1.7b — Simple dashboard** | Later | Telegram detail first |
| **M1.7d — Timeline & search** | Later | WHY chat path first |
| **M2.6 — Insights / nudges** | Later | Dense weekly memory first |
| **M1.96 — WhatsApp** | Later | After pay/usage signal |
| **M1.696 v0.2 — Whisper outbox** | Later | If whisper adoption high |
| **M1.65 — Catalog miss fallback** | Parking | Discovery not the wedge |

---

## Priority order (what to run next)

| Order | Deliverable | Milestone | Check |
|-------|-------------|-----------|-------|
| — | Photo ingest (shelf / cover / rec photo) | M1.9 Phase 1 | [x] |
| — | Screenshot ingest (same pipeline) | M1.9 Phase 2 | [x] |
| — | Telegram confirm + number-pick + gold pack | M1.9 D/E | [x] |
| **1** | **Unified provenance on all captures** | **M1.91** | [ ] |
| **2** | **Why / who / what-I-thought query harden** | **M1.73** | [ ] |
| **3** | Telegram book detail card | M1.74 | [ ] |
| **4** | Friend & source recall | M1.72 | [ ] |
| **5** | Post-finish reflection default | M1.71 | [ ] |
| **6** | Read Next + citation hard requirement | M1.8 | [ ] |
| **7** | Find links on detail / after pick | M1.69b | [ ] |
| 8 | Goodreads CSV | M1.68b | [ ] |
| 9 | URL ingest | M1.92 | [ ] |
| 10 | Web capture + group notes | M1.93 | [ ] |
| 11 | Lazy catalog enrichment | M1.7c | [ ] |
| — | Chrome / iOS / dashboard / timeline / nudges / WhatsApp | Later | [ ] |

**Rule:** Do not start **M1.68b / M1.92 / M1.93** until M1.91 + M1.73 (+ ideally M1.8) work on a demo user. Do not start Chrome/iOS until web capture API exists and people use capture weekly.

---

## Master checklist

### Phase A — Capture writes rich memory

- [x] **M1.9 Phase 1** — Photo ingest API + Telegram photo handler
- [x] **M1.9 Phase 2** — Screenshot ingest (chrome / grid / Audible polish)
- [x] **M1.9** — Locked gold pack (`verify_photo_ingest_gold.py --locked`) incl. Telegram twins
- [ ] **M1.91** — Unified provenance (`source_type`, person, label, reason, `captured_at`) on photo / paste / whisper

### Phase B — Memory becomes useful (beta core)

- [ ] **M1.73** — Why is this here? / who recommended? / what did I think?
- [ ] **M1.74** — Telegram book detail card
- [ ] **M1.72** — Friend & source recall
- [ ] **M1.71** — Post-finish reflection
- [ ] **M1.8** — Read Next + because…
- [ ] **M1.69b** — Find attach

### Phase C — Seed & distribution (after B)

- [ ] **M1.68b** — Goodreads CSV
- [ ] **M1.92** — URL ingest
- [ ] **M1.93** — Web capture page
- [ ] **M1.7c** — Lazy book enrichment

### Phase D — Post-beta surfaces

- [ ] **M1.94** — Chrome extension
- [ ] **M1.95** — Thin iOS Share Sheet
- [ ] **M1.7b** — Simple dashboard
- [ ] **M1.7d** — Timeline & search
- [ ] **M2.6** — Insights / nudges
- [ ] **M1.96** — WhatsApp
- [ ] **M1.696 v0.2** — Whisper outbox *(optional)*

---

## M1.9 — Photo + screenshot ingest ✅ **DONE**

**Implementation slices (A–E):** [M1_9_PHOTO_INGEST.md](./M1_9_PHOTO_INGEST.md)  
**Regression:** [POST_PLAYTEST_REGRESSION.md](../tests/POST_PLAYTEST_REGRESSION.md) · `PP-PHOTO-###` · Telegram fixtures `*_telegram.jpg`

**Problem:** Physical-book and social-media readers won’t type 40+ titles. Surveys repeatedly ask for photo / one-click saving.

**Goal:** **Zero-friction reading memory import** from images — shelf spines, book covers, recommendation photos, and screenshots (IG / Reddit / BookTok / Audible / Amazon).

### Pipeline (shared with paste — no recommend at end)

```
User sends photo / screenshot
  → OCR (Apple Vision) + screenshot polish when UI chrome detected
  → fuzzy match catalog
  → Telegram: Found N — M confident — Import? (numbers / buttons)
  → batch_log_reads / batch_add_wants + reading_events
  → (M1.91) provenance fields written
```

### Phase 1 — Photo ingest

| Sub | Item | Status |
|-----|------|--------|
| M1.9.1 | Image intake on Telegram (`photo` / document image) | [x] |
| M1.9.2 | OCR provider adapter (Apple Vision default) | [x] |
| M1.9.3 | Title (+ author) extraction → candidate list | [x] |
| M1.9.4 | Catalog fuzzy match reuse | [x] |
| M1.9.5 | Confirm UX in Telegram (Import / Import all / Skip) | [x] |
| M1.9.5b | Interim: reply with row numbers (`1, 4, 6`) — tap/select → **M1.93** | [x] |
| M1.9.6 | Persist via existing batch import + `reading_events` | [x] |
| M1.9.7 | Store original image under `data/uploads/photo_ingest/` | [x] |
| M1.9.8 | Tests + locked gold pack (incl. Telegram-compressed) | [x] |

### Phase 2 — Screenshot ingest

| Sub | Item | Status |
|-----|------|--------|
| M1.9.9 | Screenshot-tuned heuristics (`photo_screenshot.py`) | [x] |
| M1.9.10 | Amazon, IG/TikTok, Audible/Libby, social grids | [x] |
| M1.9.11 | Strip UI chrome / multi-title grids | [x] |
| M1.9.12 | Regression fixtures + Telegram twins + MANIFEST | [x] |

### Product constraints

- **Confirmation required** — never silent import of low-confidence rows
- **No LLM recommend** after scan — memory first
- Prefer **pattern** OCR fixes; book-specific repairs last resort (documented in gold MANIFEST)
- Cover thumbnails / tap-select → **M1.93** / **M1.7c.3b** (later)

### Exit criteria

- [x] Cover / screenshot / shelf fixtures usable
- [x] Telegram path live (confirm + number-pick)
- [x] Locked gold pack including `screenshot_06_telegram` / `screenshot_11_telegram`
- [x] No automatic catalog recommendation in same turn
- [ ] Provenance richness on photo import → **M1.91**

---

## M1.91 — Unified capture provenance ⚡ **NEXT**

**Build vs modify:** **Modify** existing writers (photo apply, paste import, whisper redeem, `reading_events`, want/read notes).

**Problem:** Capture exists, but photo/paste often omit **who / source / reason / when** in a consistent shape — so WHY queries cannot be magical.

**Goal:** Every capture path writes the same memory object:

| Field | Examples |
|-------|----------|
| `source_type` | photo · screenshot · paste · whisper · url · csv |
| `source_person` | Ryan, Peter, … |
| `source_label` | BookTok, Lex Fridman, podcast name, bookstore |
| `reason` / note | “Said it changed how he thinks about startups” |
| `captured_at` | event timestamp |

**Stories:** 1 (found a book), 2 (whisper), 5–8 (why / who / context).

| Sub | Item | Status |
|-----|------|--------|
| M1.91.1 | Define canonical provenance helpers (shared module) | [ ] |
| M1.91.2 | Photo import: attach source_type + optional note/person | [ ] |
| M1.91.3 | Paste import: map friend/via lines → provenance | [ ] |
| M1.91.4 | Whisper redeem: already strong — align field names | [ ] |
| M1.91.5 | Confirm UX copy: “Added to Reading Memory” (+ why line when present) | [ ] |
| M1.91.6 | Regression: PP-MEM / capture cases in post-playtest catalog | [ ] |

**Depends on:** M1.9 ✅ · M1.68 ✅ · M1.696 ✅  

**Exit criteria:**

- [ ] Demo: photo + whisper + paste each answerable by “why did I save X?”
- [ ] No capture path writes a bare title with zero provenance when user/friend supplied context

---

## M1.73 — Why is this here? (memory query harden)

**Build vs modify:** **Modify** `discuss_utils` `memory_query`, prompts, routing, onboarding examples.

**Problem:** Partial “why did I save…?” exists but is inconsistent; does not always cite person/date/source.

**Goal:** Signature queries always grounded:

- Why did I save Atomic Habits?
- Who recommended Thinking Fast and Slow?
- What did I think about Dune?

| Sub | Item | Status |
|-----|------|--------|
| M1.73.1 | Harden intent routing for why / who / what-I-thought | [ ] |
| M1.73.2 | Prompt: cite only stored provenance; fail closed | [ ] |
| M1.73.3 | Prefer read_note / want_note / whisper reason over blurb | [ ] |
| M1.73.4 | Onboarding / help examples for these three asks | [ ] |
| M1.73.5 | Automated + Suite PP-B cases | [ ] |

**Depends on:** M1.91 (provenance writers).  

**Exit criteria:** Seeded demo user always gets evidence-backed answers when data exists; never invents a friend.

---

## M1.74 — Telegram book detail card

**Build vs modify:** **Build** thin presentation over existing Store rows (not a full web app).

**Problem:** Books feel like DB objects; users need one place for status + WHY + notes + find.

**Goal:** After import or on ask (“show Atomic Habits”), a card with:

- Title / author / status (want/read)
- Why is this here? (provenance)
- Notes / reflections
- Find links (Kindle / Libby / Audible) via M1.69

| Sub | Item | Status |
|-----|------|--------|
| M1.74.1 | Format book detail message (+ optional inline “Why” / “Find”) | [ ] |
| M1.74.2 | Hook from import success + discuss title resolve | [ ] |
| M1.74.3 | Cover thumbnails deferred to M1.7c.3b / M1.93 | [ ] |

**Depends on:** M1.91 · M1.73 (for WHY body) · M1.69 ✅  

**Exit criteria:** User can open one book and see memory without scrolling chat archaeology.

---

## M1.72 — Friend & source recall

**Build vs modify:** **Modify** friend-memory / whisper queries; light **Build** for `source_label` filters once M1.91 lands.

**Problem:** Surveys exploded on “remember people” — not social feed. Whisper exists; list/query UX is incomplete.

**Goal:**

- Everything Peter recommended
- Everything I saved from Lex / BookTok / that podcast
- (Later) friend trust % → post-beta

| Sub | Item | Status |
|-----|------|--------|
| M1.72.1 | Harden “what did [friend] recommend?” routing + empty states | [ ] |
| M1.72.2 | Source-label queries (BookTok, Lex, podcast) | [ ] |
| M1.72.3 | Optional: chain display when A→B→you exists | [ ] |
| M1.72.4 | Friend trust % / alignment | **Deferred post-beta** |

**Depends on:** M1.696 ✅ · M1.91  

**Out of scope:** Follow graph, public profiles, feed, trust %.

---

## M1.71 — Post-finish reflection (+ light sessions)

**Build vs modify:** **Modify** `log_read` / note capture so reflection is the **default** after finish (not a buried optional path).

**Problem:** Closing a book and forgetting kills future WHY / Read Next quality.

**Goal:** “I finished Project Hail Mary” → “What stood out?” → note stored → memory grows.

| Sub | Item | Status |
|-----|------|--------|
| M1.71.1 | After `log_read` finish: always prompt for short reflection | [ ] |
| M1.71.2 | Persist to `read_note` + `reading_events` | [ ] |
| M1.71.3 | Light session fields (`started_at` / DNF) if cheap | [ ] |
| M1.71.4 | Voice capture of reflection | **Deferred** (same field later) |

**Out of scope:** Streaks, gamification, review network.

**Depends on:** Notes schema ✅ · feeds M1.73 / M1.8  

**Exit criteria:** Finish without a note is the exception; reflections appear in WHY / Read Next citations.

---

## M1.8 — Read Next + “because…” (reasoning quality pass)

**Build vs modify:** **Modify** backlog recommend + copy (not a new engine).

**Problem:** People open TW when they don’t know what to read — they want a **decision**, not embeddings.

**Goal:** “What should I read?” / Read Next returns a few books, **each citing memory** (friend, want_note, finish note, sequence, time sitting on list). Mood / “like Sapiens” / surprise-me use the same citation rule.

| Sub | Item | Status |
|-----|------|--------|
| M1.8.1 | Framing: Read Next (not “generate recommendations”) | [ ] |
| M1.8.2 | Prompt + post-check: backlog blurbs cite evidence | [ ] |
| M1.8.3 | Sequence / mood constraints when signals exist | [ ] |
| M1.8.4 | Surprise-me: old wants with strong WHY, low recent attention | [ ] |
| M1.8.5 | Regression: golden “because Gina…” / forgotten want cases | [ ] |

**Out of scope:** New hybrid retrieve; taste pillars (M2); ranking model rewrites.

**Depends on:** M1.7a ✅ · M1.91 · M1.71 strongly preferred  

**Exit criteria:**

- [ ] Backlog path never returns evidence-free pitch when note/friend exists
- [ ] Demo Read Next cites friend + delay + recent finish

---

## M1.69b — Find / format attach

**Build vs modify:** **Modify** wiring of existing M1.69 `find_book` onto detail card + after Read Next pick.

**Goal:** Stories 21–23 — where can I read / audiobook / buy — without a new acquisition graph.

| Sub | Item | Status |
|-----|------|--------|
| M1.69b.1 | Channels already partially exist — expose on M1.74 card | [ ] |
| M1.69b.2 | After Read Next pick → find affordance | [ ] |
| M1.69b.3 | Optional stored format preference | [ ] |

**Out of scope:** Live Libby availability; edition matching; price APIs.

**Depends on:** M1.69 ✅ · M1.74  

---

## M1.68b — Goodreads CSV import *(beta adoption)*

**Moved from:** near-term queue → **after** M1.91–M1.8 so imports inherit provenance hooks.

**Problem:** “I already have 700 books” — highest bulk seed ROI.

**Goal:** Goodreads **library export CSV** → read/want + reviews → notes. **Not** OAuth.

Full stub: [M1_68b_GOODREADS_IMPORT.md](./M1_68b_GOODREADS_IMPORT.md).

| Sub | Item | Status |
|-----|------|--------|
| M1.68b.1–6 | Parse / map shelves / reviews / tests | [ ] |
| M1.68b.7 | Map review text → notes + `source_type=csv` provenance | [ ] |

**Depends on:** M1.91 preferred first.

---

## M1.92 — URL ingest *(beta adoption)*

**Problem:** Users already save Goodreads / Amazon / Reddit / blog links.

**Goal:** Paste URL → extract title(s) + optional context → same import + provenance.

| Sub | Item | Status |
|-----|------|--------|
| M1.92.1 | URL detector in intake | [ ] |
| M1.92.2 | Fetch + extract Goodreads / Amazon | [ ] |
| M1.92.3 | Best-effort Reddit / blog / OG tags | [ ] |
| M1.92.4 | Multi-title → confirm list | [ ] |
| M1.92.5 | Note from snippet / user suffix + provenance | [ ] |
| M1.92.6 | Fixture HTML tests (no live scrape in CI) | [ ] |

**Out of scope:** Continuous sync, login walls, Kindle scrape, full podcast transcripts.

**Depends on:** M1.68 ✅ · M1.91 · prefer after M1.73  

**Trigger:** After WHY / Read Next loop works on Telegram; or if URL is blocking a specific cohort.

---

## M1.93 — Web capture page *(beta adoption / distribution)*

**Problem:** Telegram-only reach is a distribution risk.

**Goal:** Shared **web UI + API**: upload photo, paste URL/list, confirm, group-note multi-select. Thin clients deep-link here.

| Sub | Item | Status |
|-----|------|--------|
| M1.93.1 | Auth-light link (Telegram deep link / token) | [ ] |
| M1.93.2 | Upload image → M1.9 pipeline | [ ] |
| M1.93.3 | Paste URL / list → import preview | [ ] |
| M1.93.4 | Confirm table: edit / skip / read vs want | [ ] |
| M1.93.4b | Tap-to-select rows (replaces typing numbers) | [ ] |
| M1.93.4c | Cover thumbnails (see M1.7c.3b) | [ ] |
| M1.93.5 | Multi-select → group note / friend provenance | [ ] |
| M1.93.6 | Mobile-first; &lt;5s happy path | [ ] |
| M1.93.7 | API reusable by Chrome / iOS | [ ] |

**Out of scope:** Full dashboard (→ M1.7b); social; App Store requirement.

**Depends on:** M1.9 ✅ · M1.91 · strongly prefer M1.73 done so web saves are queryable  

**Trigger:** After Telegram query loop; when “won’t live in Telegram” blocks adoption.

---

## M1.7c — Lazy book enrichment *(parallel with adoption)*

**Problem:** Custom titles lack blurbs/genres after cheap ingest.

**Goal:** Background OL match → enrich → relink. Never block ingest.

| Sub | Item | Status |
|-----|------|--------|
| M1.7c.1 | Queue / worker for unmatched titles | [ ] |
| M1.7c.2 | OL search + confidence gate | [ ] |
| M1.7c.3 | Enrich blurb / subjects | [ ] |
| M1.7c.3b | Cover URL via Open Library Covers API (store URL, not blobs) | [ ] |
| M1.7c.4 | Relink list `book_id` | [ ] |
| M1.7c.5–6 | Idempotent + tests | [ ] |

**Trigger:** When photo/CSV floods leave many customs — **parallel OK**, not ahead of M1.91–M1.8.

---

## Later milestones (post-beta — specs retained)

Detailed sub-tables below. **Do not pull forward** until the beta query loop (M1.91→M1.8) is demo-ready.

### M1.94 — Chrome extension

One-click Save from page → capture API.

| Sub | Item | Status |
|-----|------|--------|
| M1.94.1 | MV3 extension scaffold | [ ] |
| M1.94.2 | Capture URL + optional selection | [ ] |
| M1.94.3 | Auth once | [ ] |
| M1.94.4 | Call capture API; toast | [ ] |
| M1.94.5 | Optional web confirm for multi-title | [ ] |

**Depends on:** M1.93 API. Do not start before web API.

### M1.95 — Thin iOS Share Sheet

Share Sheet → save → bounce. **Not** a reading app.

| Sub | Item | Status |
|-----|------|--------|
| M1.95.1 | Minimal app + Share Extension | [ ] |
| M1.95.2 | URL / image / text → capture API | [ ] |
| M1.95.3 | Auth once; silent save | [ ] |
| M1.95.4 | Return to host app immediately | [ ] |

**Depends on:** M1.93. Prefer after Chrome if desktop is the bottleneck.

### M1.7b — Simple dashboard

Library · memories · friends — scannable web surface. **After** Telegram detail (M1.74) proves the card model.

| Sub | Item | Status |
|-----|------|--------|
| M1.7b.1 | Library list with note snippets | [ ] |
| M1.7b.2 | Memories / notes browser | [ ] |
| M1.7b.3 | Friends / whisper provenance list | [ ] |
| M1.7b.4 | “Help me choose” → backlog rank (M1.7a / M1.8) | [ ] |
| M1.7b.5 | Entry from web capture account | [ ] |
| M1.7b.6–7 | Optional Telegram cards | [ ] |

**Depends on:** M1.7a ✅ · M1.74 · M1.93 for shell  

### M1.7d — Memory timeline & search

Browse/search `reading_events` + notes. **After** chat WHY path (M1.73) is trusted.

| Sub | Item | Status |
|-----|------|--------|
| M1.7d.1 | Chronological timeline | [ ] |
| M1.7d.2 | Search notes + friend reasons + events | [ ] |
| M1.7d.3 | Memory card format | [ ] |
| M1.7d.4 | Chat and/or dashboard tab | [ ] |

**Depends on:** M1.73 first; M1.7a ✅ · M1.696  

### M2.6 — Automatic insights / nudges

Weekly memory-grounded nudges; `/quiet`; cite real data only. **Only when** capture is weekly **and** WHY works.

| Sub | Item | Status |
|-----|------|--------|
| M2.6.1 | Stale backlog nudge with `want_note` | [ ] |
| M2.6.2 | Friend rec nudge | [ ] |
| M2.6.3 | Pattern insight | [ ] |
| M2.6.4 | Cap 1/week; `/quiet` | [ ] |

### M1.96 — WhatsApp

| Sub | Item | Status |
|-----|------|--------|
| M1.96.1 | Deep link / QR → web capture | [ ] |
| M1.96.2 | Optional Business API photo → OCR | [ ] |
| M1.96.3 | Friend whisper — defer until identity clear | [ ] |

**Trigger:** After pay/usage signal.

### M1.696 v0.2 — Whisper sender outbox

| Sub | Item | Status |
|-----|------|--------|
| M1.696.v02.1 | Query whispers by sender | [ ] |
| M1.696.v02.2 | `what did I tell [name]?` | [ ] |
| M1.696.v02.3 | Optional resend | [ ] |

**Trigger:** Whisper adoption warrants.

### M1.65 — Catalog miss fallback (parking)

Discovery not the wedge. Pull only if “not in catalog” hurts discovery asks after memory is solved. Spec remains in [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) § M1.65.

---

## Infrastructure notes (cheap / optional)

| Need | Choice | When |
|------|--------|------|
| App DB | **SQLite** (current) | Keep |
| Image originals | `data/uploads/photo_ingest/` → R2 if needed | M1.9 ✅ |
| OCR | Apple Vision / optional cloud adapter | M1.9 ✅ |
| Photo regression | Locked gold + Telegram twins | Ongoing |
| LLM chat | Ollama `qwen2.5:14b` | Keep |
| Embeddings | Existing local MiniLM / bge | Keep |
| Hosting | Local polling · optional Oracle (M1.67) | As needed |

---

## Relationship to pre-playtest roadmap

| Still in PRODUCT_ROADMAP.md | Lives here |
|-----------------------------|------------|
| Shipped M1–M1.696 memory core | M1.9 ✅ photo/screenshot |
| M1.6 / M1.75 frozen polish | M1.91 provenance → M1.8 Read Next |
| M2 taste · M3–M6 | M1.92/93 adoption; M1.94+ later |
| M1.67 Oracle optional | M1.68b CSV |
| M1.65 DNA miss (parking) | M1.7c enrich; M1.7b/d; M2.6 |

---

## Next step (start here)

**Immediate: M1.91 — Unified capture provenance**

1. Canonical provenance helper used by photo apply, paste import, whisper redeem.
2. Confirm copy: “Added to Reading Memory.”
3. Seed a demo user → prove M1.73 WHY answers.
4. Then M1.73 → M1.74 → M1.72 → M1.71 → M1.8 → M1.69b.
5. Only then CSV / URL / web.

**Do not start next:** Chrome, iOS, WhatsApp, weekly insights, dashboard-as-home, catalog golden-query polish, Supabase migration.

**Keep green:** `python scripts/verify_photo_ingest_gold.py --locked` on any `app/photo_*.py` change.

---

## Handoff for new chat

> **Where we are (2026-07-31):** Memory retention validated. **M1.9 photo/screenshot ingest shipped** (Telegram + locked gold pack). Active bet = **provenance → queryable memory → Read Next**, then import/distribution.
>
> **You are here:** [POST_PLAYTEST_ROADMAP.md](./POST_PLAYTEST_ROADMAP.md) — **M1.91 Unified provenance** → **M1.73 Why is this here?**
>
> **Regression:** [tests/POST_PLAYTEST_REGRESSION.md](../tests/POST_PLAYTEST_REGRESSION.md)
>
> **Reuse:** `photo_import_*`, `paste_import`, whisper redeem, `discuss_utils` memory_query, M1.7a backlog recommend, M1.69 find_book, `reading_events` / notes.
>
> **Stack rule:** SQLite + Ollama stay.
>
> **Kill criterion:** Only after capture + WHY are effortless and users still don’t care about memory.

Speak **English** in all user-facing docs and bot copy.
