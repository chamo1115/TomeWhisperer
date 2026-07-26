# TomeWhisperer Post-Playtest Roadmap Milestones (v1.0)

Living plan for **after M1.7 playtest + survey round 2**. Companion to [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) (pre-playtest / Phase 1 memory retention). **English.**

**Last updated:** 2026-07-26 — Survey retention signal positive; **distribution + frictionless capture** are the active bets. **Next:** **M1.9 Phase 1 — Photo ingest**.

**Moved from pre-playtest roadmap:** M1.9 · M1.68b · M1.7c · M1.7b · M1.7d · M1.696 v0.2 · M2.6 (and related capture/UI ideas). Specs below are authoritative; old doc keeps stubs only.

---

## Product thesis (locked post-survey)

**What surveys validated**

> People repeatedly describe the same pain unprompted: they’d miss **why they saved a book**, **reading history**, **notes**, and **friend recommendations**. That is one asset — **personal reading memory**.

**What surveys did *not* ask for**

> A smarter catalog AI, a native reading app, a social feed, or another standalone destination they must live in.

**Hardest remaining uncertainty (GPT + surveys)**

> Can capture be so effortless that people actually build memory over years — **without** downloading “another app” as their primary habit?

**Kill criterion (only after this roadmap)**

> After frictionless ingest (photo / screenshot / URL / CSV / share) is shipped, if people still say they don’t care about remembering their reading life → stop. Until then, the objection is **effort**, not **value**.

**Strategy for the next 2–3 months**

> Spend almost all engineering on **reducing capture friction + meeting users where they already are**. Do **not** expand AI recommendation capability. Keep SQLite + Ollama local stack; add cloud OCR / object storage only when photo ingest needs it.

---

## Survey signal summary (round 2)

| Theme | Signal | Implication |
|-------|--------|-------------|
| Remember WHY / notes / history | Near-universal among fans | Memory is the product |
| Personalized + friend recs | Converge on same asset | Provenance graph > new rec engine |
| “Won’t download another app” | Repeated | Distribution problem — thin clients + Share Sheet / Chrome / chat |
| Photo / one-click / import asks | Repeated | Capture family is P0 |
| Catalog discovery praise | Weak / secondary | Keep M1.6 as fallback; don’t polish golden queries yet |

**Confidence scores (GPT synthesis, adopted):** Problem 9/10 · Current solution 6.5/10 · Distribution 4/10 · Long-term potential 7.5/10 (if capture compounds).

---

## Locked decisions (post-playtest)

| # | Topic | Decision |
|---|--------|----------|
| PP1 | **Product is memory, not discovery** | Capture → retrieve → decide. Catalog retrieve stays fallback (D21 unchanged). |
| PP2 | **Capture family is one pipeline** | Photo · screenshot · URL · CSV all end at: extract titles → confirm → existing `batch_log_reads` / `batch_add_wants` + notes + `reading_events`. |
| PP3 | **OCR-first for images** | Prefer on-device / cheap OCR (Apple Vision, Gemini Flash Vision, or cloud OCR) → text → same import as paste. Do **not** co-resident heavy VL + `qwen2.5:14b` on 18GB for v1. |
| PP4 | **Confirm before silent import** | Low-confidence spines / OCR rows always shown for edit/skip. Never silent bulk import. |
| PP5 | **Group notes, not whole-shelf notes** | Multi-select subset of titles → one shared `want_note` / friend provenance. |
| PP6 | **Web capture = distribution escape hatch** | Link from any chat → upload photo / paste URL / paste list. Portable unit = **web UI + API**; Telegram / Chrome / iOS / WhatsApp are thin adapters. |
| PP7 | **Thin iOS app = infrastructure** | Share Sheet + later push / Shortcuts / widgets. Users spend &lt;5s then return. **Not** a reading app. |
| PP8 | **Chrome before App Store when desktop capture matters** | Extension ships before or in parallel with thin iOS if screenshots are desktop-heavy. |
| PP9 | **No Goodreads/Kindle OAuth sync** | CSV **export** import (M1.68b) yes. Scrape / OAuth / continuous sync no. |
| PP10 | **No stack rewrite for 30–90 days** | Stay on SQLite + local embeddings + Ollama. Optional: R2 for images, cloud OCR provider. Supabase/pgvector migration **not** a prerequisite. |
| PP11 | **“Because…” reasoning is polish, not a new engine** | Always cite note / friend / sequence. No new retrieve/rerank rabbit hole. |
| PP12 | **Insights / nudges after dense memory** | M2.6 only when capture is feeding the DB weekly. |
| PP13 | **WhatsApp last among chat surfaces** | Link → web capture first; Business API later. Friend whisper harder than Telegram. |

### Explicitly do **not** build yet

| Defer | Why |
|-------|-----|
| Native reading experience | Not the wedge |
| Social feed / ratings network | Surveys want memory, not Goodreads clone |
| Kindle deep sync / Goodreads OAuth | Export CSV + photo cover the seed job |
| Complex catalog recommendation engine | Fallback tier; frozen M1.6 polish |
| Weekly insights before capture ships | Empty / creepy without dense memory |
| Replatform to Postgres/Supabase | Premature at &lt;50 validating users |

---

## Validation phases (updated)

| Phase | Goal | Status |
|-------|------|--------|
| **1 — Prove memory retention** | Users entrust memory; backlog decisions work | ✅ Playtest + surveys — memory is what they’d miss |
| **2 — Effortless memory input** | Photo / screenshot / URL / CSV / share | **← Active** (this document) |
| **3 — Meet users where they are** | Web · Chrome · thin iOS · later WhatsApp | Active after Capture core |
| **4 — Smarter surfaces** | Dashboard · timeline · nudges · find polish | After dense memory exists |

---

## Prototype path (post-playtest)

```
✅ M1.68 paste import · ✅ M1.7a memory-first · ✅ M1.696 whisper · ✅ M1.69 find_book · ✅ M1.7 playtest/surveys
→ M1.9   Photo ingest (+ screenshot)          ← **NEXT**
→ M1.92  URL ingest
→ M1.93  Web capture page (confirm + group notes)
→ M1.68b Goodreads CSV import
→ M1.7c  Lazy book enrichment                 (parallel with capture)
→ M1.94  Chrome extension
→ M1.8   Reasoning quality pass (“because…”)
→ M1.95  Thin iOS Share Sheet
→ M1.7b  Simple dashboard (library / memories / friends)
→ M1.7d  Memory timeline & search
→ M1.71  Reading sessions (started / finished / DNF)
→ M1.72  Friend provenance queries
→ M1.69b Find / format polish
→ M2.6   Automatic insights / nudges
→ M1.96  WhatsApp (link → web first)
→ M1.696 v0.2 Whisper sender outbox           (if whisper usage warrants)
```

---

## Milestones (execution order)

| Milestone | Status | Includes | User sees | Exit criteria |
|-----------|--------|----------|-----------|---------------|
| **M1.9 — Photo + screenshot ingest** | **Next** | Image → OCR → title match → confirm → same import as paste | “Scan my shelf / cover / screenshot” | ≥80% visible titles offered; confirm required; no auto-rec |
| **M1.92 — URL ingest** | Planned | Paste Goodreads / Amazon / Reddit / blog → extract → import | Paste link → books + optional note | Fixture URLs → correct titles; bad URL → friendly error |
| **M1.93 — Web capture page** | Planned | Auth-light upload / paste / confirm / group-note UI | Link from Telegram: open → save → done | Phone upload works without App Store |
| **M1.68b — Goodreads CSV** | Planned | Export CSV → read/want + reviews → notes | Upload/paste CSV → library seeded | [M1_68b_GOODREADS_IMPORT.md](./M1_68b_GOODREADS_IMPORT.md) |
| **M1.7c — Lazy book enrichment** | Planned | Custom titles → background OL match/enrich/relink | Custom books gain blurbs/genres over time | Customs contribute to genres/discuss/find |
| **M1.94 — Chrome extension** | Planned | One-click “Save to TomeWhisperer” from page | &lt;5s save from browser | Extension → same import API |
| **M1.8 — Reasoning quality pass** | Planned | Always “read this because…” from note/friend/sequence | Recs cite stored evidence | No bare “Read this.” on backlog path |
| **M1.95 — Thin iOS Share Sheet** | Planned | Share Sheet only → save → bounce | Save from IG/Safari without living in app | App Store thin client; no reader UI |
| **M1.7b — Simple dashboard** | Planned | Library · memories · friends · timeline entry | Not a reading app — scannable memory | Web + optional Telegram cards |
| **M1.7d — Memory timeline & search** | Planned | Browse/search `reading_events` + notes | “Show my reading year” | Search hits correct note top 3 |
| **M1.71 — Reading sessions** | Planned | Started / finished / DNF / rating / notes fields | Session status queryable | Events + list fields consistent |
| **M1.72 — Friend provenance graph** | Planned | Who recommended what; alignment; chains | “What else did Elena recommend?” | Provenance queries without catalog |
| **M1.69b — Find / format polish** | Planned | Clearer Kindle / Libby / Apple Books / audio choice | Pick format after choosing title | No edition graph yet |
| **M2.6 — Automatic insights / nudges** | Later | Weekly memory-grounded insights | “You’ve been saving philosophy lately” | Cite real data; `/quiet`; weekly cap |
| **M1.96 — WhatsApp** | Later | Link → web first; Business API later | Save without Telegram | After paid/usage validation |
| **M1.696 v0.2 — Whisper outbox** | Later | “What did I tell Simon?” | Sender recall | If whisper adoption high |
| **M1.65 — Catalog miss fallback** | Parking | DNA miss → hybrid search | Missing title still useful | Only if discovery asks rise |

---

## Priority order (what to run next)

| Order | Deliverable | Milestone | Check |
|-------|-------------|-----------|-------|
| **1** | **Photo ingest (shelf / cover / rec photo)** | **M1.9 Phase 1** | [ ] |
| 2 | Screenshot ingest (same pipeline) | M1.9 Phase 2 | [ ] |
| 3 | URL ingest | M1.92 | [ ] |
| 4 | Web capture + confirm + group notes | M1.93 | [ ] |
| 5 | Goodreads CSV | M1.68b | [ ] |
| 6 | Lazy catalog enrichment (parallel OK) | M1.7c | [ ] |
| 7 | Chrome extension | M1.94 | [ ] |
| 8 | Reasoning quality (“because…”) | M1.8 | [ ] |
| 9 | Thin iOS Share Sheet | M1.95 | [ ] |
| 10 | Simple dashboard | M1.7b | [ ] |
| 11 | Memory timeline & search | M1.7d | [ ] |
| 12 | Reading sessions | M1.71 | [ ] |
| 13 | Friend provenance | M1.72 | [ ] |
| 14 | Find / format polish | M1.69b | [ ] |
| 15 | Insights / nudges | M2.6 | [ ] |
| 16 | WhatsApp | M1.96 | [ ] |
| — | Whisper sender outbox | M1.696 v0.2 | [ ] |
| — | Catalog miss fallback | M1.65 | [ ] |

**Rule:** Do not build past **M1.95** (thin iOS) as a company-bet until people **consistently use** capture and show willingness to pay. Chrome + web may ship before iOS if that is how early users actually save.

---

## Master checklist

### Phase A — Frictionless capture

- [ ] **M1.9 Phase 1** — Photo ingest API + Telegram photo handler
- [ ] **M1.9 Phase 2** — Screenshot ingest (same path)
- [ ] **M1.92** — URL ingest
- [ ] **M1.93** — Web capture page (upload / paste / confirm / group notes)

### Phase B — Seed & enrich

- [ ] **M1.68b** — Goodreads CSV ([spec](./M1_68b_GOODREADS_IMPORT.md))
- [ ] **M1.7c** — Lazy book enrichment background queue

### Phase C — Distribution surfaces

- [ ] **M1.94** — Chrome extension
- [ ] **M1.95** — Thin iOS Share Sheet app
- [ ] **M1.96** — WhatsApp (deferred until usage/pay signal)

### Phase D — Memory quality & surfaces

- [ ] **M1.8** — Reasoning quality pass
- [ ] **M1.7b** — Simple dashboard
- [ ] **M1.7d** — Timeline & search
- [ ] **M1.71** — Reading sessions
- [ ] **M1.72** — Friend provenance
- [ ] **M1.69b** — Find / format polish
- [ ] **M2.6** — Insights / nudges
- [ ] **M1.696 v0.2** — Whisper outbox *(optional)*

---

## M1.9 — Photo + screenshot ingest ⚡ **NEXT**

**Moved from:** [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) § M1.9 (pre-playtest deferred).

**Problem:** Physical-book and social-media readers won’t type 40+ titles. Surveys repeatedly ask for photo / one-click saving. Paste alone will not compound memory.

**Goal:** **Zero-friction reading memory import** from images — shelf spines, book covers, recommendation photos, and screenshots (IG / Reddit / BookTok / YouTube / Twitter).

**Job:** “Import my library / this rec without typing.”

### Pipeline (shared with paste — no recommend at end)

```
User sends photo / screenshot
  → OCR / cheap vision extracts title (+ author when visible)
  → fuzzy match Open Library / local catalog (`resolve_import_catalog_match` / shelf matcher)
  → reply or web UI: "Found N — M confident, K need you — Import?"
  → user confirms / fixes / multi-selects for group note
  → batch_log_reads / batch_add_wants + reading_events (same as M1.68)
  → optional nudge: "Want help choosing from unread?" → M1.7a (not auto-rec)
```

### Phase 1 — Photo ingest (start here)

| Sub | Item | Status |
|-----|------|--------|
| M1.9.1 | Image intake on Telegram (`photo` / document image) | [ ] |
| M1.9.2 | OCR provider adapter (local Vision / Gemini Flash / cloud OCR — pick at impl) | [ ] |
| M1.9.3 | Title (+ author) extraction → candidate list | [ ] |
| M1.9.4 | Catalog fuzzy match reuse (shelf / import matcher) | [ ] |
| M1.9.5 | Confirm UX in Telegram (edit / skip / import) | [ ] |
| M1.9.6 | Persist via existing batch import + `reading_events` | [ ] |
| M1.9.7 | Store original image (local path or R2) for debug/replay | [ ] |
| M1.9.8 | Tests: fixture shelf photo → titles; low-confidence row editable | [ ] |

**Modes in Phase 1:**

| Mode | Input | Notes |
|------|-------|-------|
| Bookshelf | Vertical spines | Primary; discourage pile photos in copy |
| Cover | Single book cover | High precision; good for “add this” |
| Recommendation photo | Photo of a handwritten / chat rec | Extract title + optional note text |

### Phase 2 — Screenshot ingest

| Sub | Item | Status |
|-----|------|--------|
| M1.9.9 | Same OCR path; screenshot-tuned prompts/heuristics | [ ] |
| M1.9.10 | Sources: Instagram, Reddit, BookTok, YouTube, Twitter/X | [ ] |
| M1.9.11 | Strip UI chrome / handle multi-title screenshots | [ ] |
| M1.9.12 | Regression fixtures per source type | [ ] |

### Product constraints

- **Confirmation required** — never silent import of low-confidence rows
- **No LLM recommend** after scan — memory first
- Reuse M1.68 `MAX_IMPORT_TITLES` + confirmation patterns
- **Group notes** via M1.93 web UI preferred; Telegram multi-select if cheap

### Out of scope (v1)

- Spine ML training / 360° room scan
- Auto shelf vs read vs want classification (default: want, or explicit prompt)
- Co-resident Qwen2.5-VL-7B + qwen2.5:14b on 18GB
- Paid vision without budget note (prefer free/cheap Flash OCR)

### Depends on

- **M1.68** text import ✅
- Playtest / survey retention signal ✅

### Effort

≈ 2–3 focused sessions Phase 1; +1–2 Phase 2.

### Exit criteria

- [ ] Single bookshelf photo → ≥80% of visible spines offered after confirm
- [ ] Cover photo → correct single title confidently
- [ ] Screenshot → at least one correct title from fixture set
- [ ] Low-confidence rows shown for edit/skip
- [ ] Imported books on want/read list; `reading_events` written
- [ ] No automatic catalog recommendation in same turn

---

## M1.92 — URL ingest

**Problem:** Users already save Goodreads / Amazon / Reddit / blog / podcast-note links. Forcing retyping kills capture.

**Goal:** Paste a URL → extract book title(s) + optional context → same import path.

**Includes:**

| Sub | Item | Status |
|-----|------|--------|
| M1.92.1 | URL detector in intake (before plain paste) | [ ] |
| M1.92.2 | Fetch + extract for Goodreads / Amazon product pages | [ ] |
| M1.92.3 | Best-effort extract for Reddit / blog / generic OG tags | [ ] |
| M1.92.4 | Multi-title pages → confirm list | [ ] |
| M1.92.5 | Optional note from page snippet / user suffix | [ ] |
| M1.92.6 | Tests with fixture HTML (no live scrape in CI) | [ ] |

**Out of scope:** Continuous sync, login walls, Kindle library scrape, podcast full-transcript AI.

**Depends on:** M1.68 batch import ✅. Can ship right after or parallel with M1.9 Phase 1 API shape.

**Effort:** ≈ 1–2 sessions.

**Exit criteria:**

- [ ] Fixture Goodreads + Amazon URLs → correct title/author → import
- [ ] Unknown / blocked URL → friendly error (not crash)
- [ ] Does not break messy paste import

---

## M1.93 — Web capture page

**Problem:** Telegram-only reach is a distribution risk. Users say “meet me where I am.” Need an escape hatch from any chat.

**Goal:** Shared **web UI + API** for: upload photo, paste URL/list, confirm titles, **group-note multi-select**. Thin clients deep-link here.

**Includes:**

| Sub | Item | Status |
|-----|------|--------|
| M1.93.1 | Auth-light link (Telegram deep link / token) | [ ] |
| M1.93.2 | Upload image → M1.9 pipeline | [ ] |
| M1.93.3 | Paste URL / list → import preview | [ ] |
| M1.93.4 | Confirm table: edit title, skip, set read vs want | [ ] |
| M1.93.5 | Multi-select → one group note / friend provenance | [ ] |
| M1.93.6 | Mobile-first layout; &lt;5s happy path | [ ] |
| M1.93.7 | API endpoints reusable by Chrome / iOS later | [ ] |

**Out of scope:** Full product dashboard (→ M1.7b); social features; App Store requirement.

**Depends on:** M1.9 Phase 1 API (image → candidates) strongly preferred first.

**Effort:** ≈ 2–4 sessions.

**Exit criteria:**

- [ ] User opens link on phone → uploads shelf photo → confirms → books in DB
- [ ] Group note attaches to selected subset only
- [ ] Works without installing a native app

---

## M1.68b — Goodreads CSV import

**Moved from:** pre-playtest deferred; full stub [M1_68b_GOODREADS_IMPORT.md](./M1_68b_GOODREADS_IMPORT.md).

**Problem:** Minority who maintain Goodreads can seed years of memory in one shot — highest bulk seed ROI after photo.

**Goal:** Goodreads **library export CSV** → read/want split + reviews → notes. **Not** OAuth sync.

| Sub | Item | Status |
|-----|------|--------|
| M1.68b.1 | `app/goodreads_import.py` — parse CSV (quoted fields, UTF-8 BOM) | [ ] |
| M1.68b.2 | Map `Exclusive Shelf`: `read` → read; `to-read` → want | [ ] |
| M1.68b.3 | `My Review` → `read_note`; `My Rating` → `rating` | [ ] |
| M1.68b.4 | Intake / web upload fast path | [ ] |
| M1.68b.5 | `MAX_IMPORT_TITLES` truncation | [ ] |
| M1.68b.6 | `tests/test_goodreads_import.py` + fixture CSV | [ ] |

**Out of scope:** OAuth, profile URL scrape, StoryGraph, Notion API.

**Effort:** ~1 focused session.

**Exit criteria:** See [M1_68b_GOODREADS_IMPORT.md](./M1_68b_GOODREADS_IMPORT.md).

---

## M1.7c — Lazy book enrichment

**Moved from:** [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) / [M1_7a_MEMORY_FIRST.md](./M1_7a_MEMORY_FIRST.md) § M1.7c.

**Problem:** Custom / unmatched titles lack blurbs and genres; discuss / “what genres do I enjoy?” / find degrade after cheap ingest.

**Goal:** **Organic catalog growth** — background upgrade customs → OL match → enrich → relink. Never block ingest.

```
User mentions / imports unknown title
  → saved as custom or weak match
  → enqueue enrichment (OL search, metadata, optional embed)
  → relink list row when confident
  → evidence bundles / genres / find improve over time
```

| Sub | Item | Status |
|-----|------|--------|
| M1.7c.1 | Queue table / asyncio worker for unmatched titles | [ ] |
| M1.7c.2 | OL search + confidence gate | [ ] |
| M1.7c.3 | Enrich row (`tropes` / blurb / subjects) when found | [ ] |
| M1.7c.4 | Relink `read_list` / `want_list` `book_id` | [ ] |
| M1.7c.5 | Idempotent; rate-limited; observable | [ ] |
| M1.7c.6 | Tests: custom → matched after job | [ ] |

**Trigger:** Now — runs **parallel** with capture so photo/CSV floods don’t leave a junk catalog.

**Depends on:** M1.7a evidence path ✅.

**Effort:** Medium (1–2 sessions).

**Exit criteria:**

- [ ] Custom want after job has usable blurb or honest still-custom state
- [ ] Genre aggregation includes formerly-custom titles when matched
- [ ] Ingest latency unchanged (async only)

---

## M1.94 — Chrome extension

**Problem:** Desktop users screenshot / browse Goodreads / Reddit constantly. App Store is slower than an extension for that habit.

**Goal:** One-click **Save to TomeWhisperer** from the current page (URL and/or selection) → same import API as M1.92 / M1.93.

| Sub | Item | Status |
|-----|------|--------|
| M1.94.1 | MV3 extension scaffold | [ ] |
| M1.94.2 | Capture page URL + optional selected text | [ ] |
| M1.94.3 | Auth to existing user (token / Telegram link once) | [ ] |
| M1.94.4 | Call capture API; show success toast | [ ] |
| M1.94.5 | Optional: open web confirm for multi-title | [ ] |

**Out of scope:** Full sidebar reading app; scraping behind logins.

**Depends on:** M1.93 API (or minimal capture API from M1.9/M1.92).

**Effort:** ≈ 1–2 sessions after API exists.

**Exit criteria:**

- [ ] From Amazon/Goodreads page → book lands in want/read list in &lt;5s happy path
- [ ] No Telegram required for that save once linked

---

## M1.8 — Reasoning quality pass (“Read this because…”)

**Problem:** Strongest wedge is evidence-backed choice. Product must **always** sound like memory, never generic “Read this.”

**Goal:** Harden backlog recommend + discuss to **require** citation of `want_note` / friend reason / sequence / mood — polish, not a new engine.

| Sub | Item | Status |
|-----|------|--------|
| M1.8.1 | Prompt + post-check: backlog blurbs cite evidence | [ ] |
| M1.8.2 | Sequence-aware hints (heavy→light, F↔NF) when signals exist | [ ] |
| M1.8.3 | Regression: golden “because Gina…” / “you’re tired…” cases | [ ] |
| M1.8.4 | Demo script update for video / onboarding | [ ] |

**Out of scope:** New hybrid retrieve; taste pillar system (M2); ranking model rewrites.

**Depends on:** M1.7a ✅.

**Effort:** ≈ 1 session.

**Exit criteria:**

- [ ] Backlog “what next?” never returns evidence-free pitch when note/friend exists
- [ ] TW-REG cases for citation

---

## M1.95 — Thin iOS Share Sheet app

**Problem:** Share Sheet / Shortcuts / later widgets require a native shell. Users refuse a full app — they want &lt;5s capture.

**Goal:** Infrastructure app: **Share Sheet → Save to TomeWhisperer → dismiss**. Not a reading product.

| Sub | Item | Status |
|-----|------|--------|
| M1.95.1 | Minimal iOS app + Share Extension | [ ] |
| M1.95.2 | Accept URL / image / text → capture API | [ ] |
| M1.95.3 | Auth once; thereafter silent save + toast | [ ] |
| M1.95.4 | Return to host app immediately | [ ] |

**Later (not v1):** Push notifications, Siri Shortcuts, Widgets.

**Out of scope:** In-app library browser as primary UX; social; reader.

**Depends on:** Capture API (M1.93). Prefer after Chrome if desktop is the current bottleneck.

**Effort:** ≈ 3–5 sessions (App Store overhead).

**Exit criteria:**

- [ ] Share from Safari/IG → book saved → user back in host app in &lt;5s
- [ ] No mandatory “open TomeWhisperer home” after save

---

## M1.7b — Simple dashboard (library / memories / friends)

**Moved from:** pre-playtest “backlog decision surface”; reframed per surveys — **not** a reading app.

**Problem:** Users need a scannable place for library + memories + friends after capture compounds. Telegram prose alone does not scale to 50+ books.

**Goal:** Lightweight surface — **library · memories · friends · timeline entry** — same M1.7a engine underneath.

### Includes (v1 — web, preferred)

| Sub | Item | Status |
|-----|------|--------|
| M1.7b.1 | Library list (read / want) with note snippets | [ ] |
| M1.7b.2 | Memories / notes browser | [ ] |
| M1.7b.3 | Friends / whisper provenance list | [ ] |
| M1.7b.4 | “Help me choose” → backlog rank (reuse M1.7a) | [ ] |
| M1.7b.5 | Entry from web capture account | [ ] |

### Includes (v1b — Telegram, optional)

| Sub | Item | Status |
|-----|------|--------|
| M1.7b.6 | Formatted backlog cards + inline buttons | [ ] |
| M1.7b.7 | `Pick #1` · `Compare top 3` · `Something lighter` | [ ] |

**Out of scope:** Native reader; social feed; catalog discovery home; Mini App required for v1.

**Depends on:** M1.7a ✅; M1.93 useful for shared UI shell.

**Effort:** Web v1 ≈ 2–4 sessions; Telegram cards ≈ 1–2.

**Exit criteria:**

- [ ] User with 10+ wants can scan library without chat scroll hell
- [ ] Choose flow does not trigger catalog retrieve by default
- [ ] No regression on text-only Telegram path

---

## M1.7d — Reading memory timeline & search

**Moved from:** pre-playtest post-playtest parking lot.

**Problem:** `reading_events` exist but users cannot browse their reading life story.

**Goal:** Visible, searchable memory — timeline + note search.

| Sub | Item | Status |
|-----|------|--------|
| M1.7d.1 | Chronological timeline (added / finished / whispered / asked) | [ ] |
| M1.7d.2 | Search over notes + friend reasons + event payloads | [ ] |
| M1.7d.3 | Memory card format (title, excerpt, date, source) | [ ] |
| M1.7d.4 | Triggers: chat commands and/or dashboard tab | [ ] |

**Out of scope:** Social feed; replacing discuss for deep why-questions.

**Depends on:** M1.7a ✅; M1.696 for friend events.

**Effort:** ≈ 2–3 sessions.

**Exit criteria:**

- [ ] Import + whispers → ordered timeline without SQL
- [ ] Search returns correct note for golden title in top 3
- [ ] No catalog retrieve on timeline/search routes

---

## M1.71 — Reading sessions

**Problem:** Memory is stronger when start / finish / DNF / rating / notes are first-class — surveys care about history continuity.

**Goal:** Light session fields on top of existing lists/events. No onboarding quiz.

| Sub | Item | Status |
|-----|------|--------|
| M1.71.1 | `started_at` / `finished_at` / DNF status on reads | [ ] |
| M1.71.2 | Chat + web capture for “started X” / “DNFed X” | [ ] |
| M1.71.3 | Rating + notes remain (already partial) — unify UX | [ ] |
| M1.71.4 | Timeline shows session transitions | [ ] |

**Out of scope:** Goodreads-style review network; reading streak gamification.

**Depends on:** Capture compounding; can be thin if M1.68 already covers notes/ratings.

**Effort:** ≈ 1–2 sessions.

---

## M1.72 — Friend provenance graph

**Problem:** Friend recommendations are a differentiator (whisper exists). Users want “what else did X recommend?” and soft taste alignment — not a social network.

**Goal:** Queryable provenance: who recommended what; simple alignment; recommendation chains.

| Sub | Item | Status |
|-----|------|--------|
| M1.72.1 | Harden friend-rec query routing (extend M1.7a / whisper) | [ ] |
| M1.72.2 | “What else did [friend] recommend?” list | [ ] |
| M1.72.3 | Optional: friends whose recs you finished/loved | [ ] |
| M1.72.4 | Chain display when A→B→you exists | [ ] |

**Out of scope:** Follow graph, public profiles, feed.

**Depends on:** M1.696 ✅.

**Effort:** ≈ 1–2 sessions.

---

## M1.69b — Find / format polish

**Problem:** After choosing, users still juggle Kindle / Libby / Apple Books / audio. v0 links exist (M1.69 ✅); polish format choice without edition graph.

**Goal:** Clearer multi-store “help me find” + optional format preference (“I usually want Libby / Kindle”).

| Sub | Item | Status |
|-----|------|--------|
| M1.69b.1 | Channels: Kindle, Apple Books, Libby, Spotify, Audible, Google Books | [ ] |
| M1.69b.2 | User picks format after title commit | [ ] |
| M1.69b.3 | Optional stored format preference | [ ] |

**Out of scope:** Live Libby availability APIs; edition matching; price APIs (M4).

**Depends on:** M1.69 ✅.

**Effort:** ≈ 1 session.

---

## M2.6 — Automatic insights / nudges

**Moved from:** pre-playtest deferred.

**Problem:** Pull-only bot loses 7-day return. Insights should feel like memory, not marketing.

**Goal:** Memory-grounded weekly insights / nudges — always cite **their** data.

### Includes (v1)

| Sub | Item | Status |
|-----|------|--------|
| M2.6.1 | Stale backlog nudge with `want_note` excerpt | [ ] |
| M2.6.2 | Friend rec nudge from `friend_recommendations` | [ ] |
| M2.6.3 | Pattern insight (“lots of philosophy lately”) | [ ] |
| M2.6.4 | Cap 1 proactive msg / user / week; `/quiet` | [ ] |

**Out of scope:** Catalog new-release digests; cold acquisition spam; email/SMS until multi-surface ready.

**Depends on:** Dense memory from Phase A–B; preferably M1.7d for “view timeline” CTA.

**Trigger:** Capture in weekly use **and** interview appetite for reminders.

**Effort:** v1 ≈ 2 sessions.

**Exit criteria:**

- [ ] Nudge cites real note/friend reason — never hallucinated
- [ ] `/quiet` suppresses 30 days
- [ ] No nudge without ≥1 reading memory event
- [ ] Weekly cap enforced in tests

---

## M1.96 — WhatsApp integration

**Problem:** “Meet me in WhatsApp” appears in surveys. Harder than Telegram (Business API, templates, whisper).

**Goal:** Start with **link → M1.93 web capture**. Full bot later.

| Sub | Item | Status |
|-----|------|--------|
| M1.96.1 | Deep link / QR to web capture from WhatsApp bio/message | [ ] |
| M1.96.2 | Optional: inbound photo via Business API → same OCR | [ ] |
| M1.96.3 | Friend whisper — defer until identity model clear | [ ] |

**Trigger:** Do not prioritize before M1.95 validation / willingness to pay.

---

## M1.696 v0.2 — Whisper sender outbox

**Moved from:** pre-playtest parking lot.

**Goal:** “What did I tell Simon?” — sender-side whisper history.

| Sub | Item | Status |
|-----|------|--------|
| M1.696.v02.1 | Query whispers by sender | [ ] |
| M1.696.v02.2 | Intake: `what did I tell [name]?` · `my whispers` | [ ] |
| M1.696.v02.3 | Optional resend | [ ] |

**Trigger:** Whisper adoption in cohort.

**Effort:** ≈ 1 session.

---

## M1.65 — Catalog miss fallback (parking lot)

**Status:** Deprioritized. Discovery is not the wedge. Keep custom-read honest miss copy.

**When to pull:** Users complain about “not in catalog” on **discovery** asks after memory capture is solved — then DNA miss → hybrid search + `missing_books` log (spec remains in [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) § M1.65 historical detail, or restore here when started).

---

## Infrastructure notes (cheap / optional)

| Need | Choice | When |
|------|--------|------|
| App DB | **SQLite** (current) | Keep |
| Image originals | Local `data/uploads/` → Cloudflare R2 if needed | With M1.9 |
| OCR | Apple Vision / Gemini Flash Vision / cloud OCR adapter | M1.9.2 |
| LLM chat | Ollama `qwen2.5:14b` | Keep |
| Embeddings | Existing local MiniLM / bge | Keep |
| Hosting | Local polling · optional Oracle (M1.67) · Railway/Render later | Only if 24/7 required |
| Vector | Current SQLite vectors — **not** pgvector migration yet | — |

---

## Relationship to pre-playtest roadmap

| Still lives in PRODUCT_ROADMAP.md | Moved here |
|-----------------------------------|------------|
| Shipped M1–M1.696 memory core | M1.9 photo/screenshot |
| M1.6 / M1.75 frozen polish | M1.92 URL |
| M2 taste · M2b franchise · M3–M6 | M1.93 web capture |
| M1.67 Oracle optional | M1.68b CSV |
| M1.65 full DNA miss spec (parking) | M1.7c lazy enrich |
| M1.695 SMS snippet | M1.7b / M1.7d / M2.6 / thin clients |

---

## Next step (start here)

**Immediate: M1.9 Phase 1 — Photo ingest**

1. Design OCR adapter + candidate list schema (reuse shelf/import matcher).
2. Telegram photo → OCR → confirm → `batch_add_wants` / `batch_log_reads`.
3. Fixture tests for shelf + cover.
4. Then screenshot (Phase 2) and URL (M1.92).

**Do not start:** M2 taste pillars, catalog golden-query polish, WhatsApp Business, Supabase migration, weekly insights.

---

## Handoff for new chat

> **Where we are (2026-07-26):** Memory retention validated by playtest + surveys. Active bet = **frictionless capture + distribution**.
>
> **You are here:** [POST_PLAYTEST_ROADMAP.md](./POST_PLAYTEST_ROADMAP.md) — **M1.9 Phase 1 Photo ingest**.
>
> **Pre-playtest history:** [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) (shipped core; stubs for moved items).
>
> **Reuse:** `app/shelf_ingest.py`, `batch_log_reads` / `batch_add_wants`, `resolve_import_catalog_match`, M1.68 confirm patterns.
>
> **Stack rule:** SQLite + Ollama stay; optional cloud OCR + image storage only.
>
> **Kill criterion:** Only after photo/URL/CSV/share exist and users still don’t care about memory.

Speak **English** in all user-facing docs and bot copy.
