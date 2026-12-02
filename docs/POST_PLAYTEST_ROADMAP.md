# TomeWhisperer Post-Playtest Roadmap Milestones (v1.1)

Living plan for **after M1.7 playtest + survey round 2+ (~40 responses)**. Companion to [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) (pre-playtest / Phase 1 memory retention). **English.**

**Last updated:** 2026-11-12 — **M1.8** Phases 1–4 ✅ (ranker + sessions + exclude in-progress); **M1.71.2** card/chat currently-reading ✅. **▶ active = M1.74.8** (reader state **Phase 5** — Will I like + `DecisionProfile`). **Next = M1.71.3** ingest dates + playtest before trusting decay. See [READER_STATE.md](./READER_STATE.md) · [READING_SESSIONS.md](./READING_SESSIONS.md).

**Moved from pre-playtest roadmap:** M1.9 · M1.68b · M1.7c · M1.7b · M1.7d · M1.696 v0.2 · M2.6 (and related capture/UI ideas). Specs below are authoritative; old doc keeps stubs only.

**Reader state (Job 2 spine — authoritative):** [READER_STATE.md](./READER_STATE.md) — rank TBR from cached trajectory/persona; phases 0–7; supersedes duplicate backlog “taste” bullets in this file.

**Regression / quality:** [tests/POST_PLAYTEST_REGRESSION.md](../tests/POST_PLAYTEST_REGRESSION.md) · `python scripts/verify_photo_ingest_gold.py --locked`

---

## Product thesis (locked post-survey)

**What surveys validated**

> People repeatedly describe the same pain unprompted: they’d miss **why they saved a book**, **reading history**, **notes**, and **friend recommendations**. That is one asset — **personal reading memory**.

**Deeper survey read (locked 2026-08-07)**

> Users are not hiring TW to *summarize books* or answer a literal FAQ titled “Why did I save this?” They want to **recover meaning that would otherwise be lost** — remind me why *this* mattered *to me*. Three jobs dominate: **(1) recover forgotten context**, **(2) decide what to read using my history**, **(3) preserve identity** (notes / reactions / how books changed me — almost a diary). Synthesis must answer the relationship between **person ↔ book**, not catalog plot.

**What surveys did *not* ask for**

> A smarter catalog AI, a native reading app, a social feed, or another standalone destination they must live in. Users rarely asked for “more AI”; they asked for **better memory**.

**Beta sentence (v1.1)**

> **TomeWhisperer remembers your reading life so you don’t have to.**  
> Recommendations are the *payoff* of memory — not the product.

**Hardest remaining uncertainty**

> Can capture be so effortless that people actually build memory over years — **without** downloading “another app” as their primary habit?

**Kill criterion (only after this roadmap’s capture + WHY loop)**

> After frictionless ingest (photo / screenshot / URL / CSV / share) **and** reliable “why is this here?” recall that feels like **getting memory back**, if people still say they don’t care about remembering their reading life → stop. Until then, the objection is **effort** or **unqueryable / hollow memory**, not **value**.

**Strategy for the next 2–3 months (updated 2026-08-10)**

> 1. ~~Every capture writes rich memory (provenance).~~ ✅ **M1.91** + **M1.91b**.  
> 2. ~~Make memory **feel returned** in Why/Who (**M1.73b**).~~ ✅  
> 3. ~~Telegram detail card + jobs keyboard (**M1.74** Phases 0–5).~~ ✅ (actions wired).  
> 4. ~~**Package V1 spine** (**M1.74.9**).~~ ✅  
>    **Now:** **M1.74.8** Will I like (**READER_STATE Phase 5**) → **M1.71.3** ingest/session dates + **ingest playtest** → **M1.71.1** finish reflection → **M1.72**. **M1.8** backlog rank + exclude in-progress ✅; do not deepen decay-on-dates until **M1.71.3** exit.  
> 5. **Adoption / smart memory:** **M1.7c** lazy enrichment (parallel once customs hurt) → CSV / URL → **Chrome** capture (desktop) before Mini App polish.  
> 6. **M1.75 Mini App** = nicer browse only — after Telegram V1 loop is loved; not on V1 critical path.  
> Do **not** invent life-stage / taste-profile Synthesis without captured evidence. Keep SQLite + Ollama. Latency pass **after** quality on the spine.

---

## Open moments (product north star)

Don’t think in feature checklists. Think in **moments when someone reaches for TomeWhisperer**.

| # | Moment | Experience | Beta priority |
|---|--------|------------|---------------|
| 1 | I found something worth remembering | Photo / screenshot / Whisper / paste (+ later URL) with **provenance** | P0 |
| 2 | A friend recommended something | Whisper → one-tap Add | P0 (exists → deepen) |
| 3 | Why did I save this? / Who recommended? / What did I think? | Signature asks; **Synthesis recovers meaning** (person↔book), Memory shows receipts | P0 |
| 4 | I finished reading | One-message reflection | P0 |
| 5 | What should I read **now**? | Memory-backed **Read Next** (cites history) — Job 2; **not** Why-saved Synthesis | P0 |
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
| **Recover forgotten context** | Dominant phrasing (“I forgot why…”, “what my friend said”) | Synthesis = meaning returned, not book summary |
| Decide next using **my** history | Second job | **M1.8** Read Next — separate from Why discuss |
| Preserve identity / diary | Notes, reactions, “what I used to think” | **M1.71** + detail card; not catalog AI |
| Personalized + **friend** recs | Converge on same asset | Provenance > new rec engine |
| “Won’t download another app” | Repeated | Distribution later — thin clients after query loop works |
| Photo / one-click / import asks | Repeated | Capture family P0 — **photo ✅** · provenance ✅ · photo Why ✅ |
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
| PP16 | **Provenance contract** | `source_person` optional (`null` = self/unknown — **never** fake `"myself"`). `source_label` for BookTok/Lex/bookstore. Same book + new recommender → **append** event / friend row, never overwrite. Multi-source / “everyone recommends” queries = **M1.72 / M1.73**, not M1.91 UI. |
| PP17 | **Capture time ≠ reading session** | `captured_at` / `added_at` = when saved to memory. **Started / finished / currently reading** = **M1.71** (sessions). Mid-read quotes/thoughts = later “while reading” layer — not M1.91. |
| PP18 | **Whisper already-on-TBR = confirm perspective, not re-Add to TBR** | **Option B (locked 2026-08-05):** On redeem, if the book is already on the recipient’s want list, do **not** pitch “Add to TBR”. Show Person + note + copy that the title is already on TBR, and ask to add **this friend’s perspective** to Reading Memory (**Yes / No**). Writes still go to separate `friend_recommendations` + `reading_events` (source of truth for “Person A/B said…”). Do **not** silent-auto-write on link open (Option A rejected for v1). Spec → **M1.91.E1**. Multi-source *answers* remain **M1.73**. |
| PP19 | **Synthesis = meaning recovery (person↔book)** | User may ask “why did I save X?”; Synthesis answers **why this became / stays meaningful to this person** using only captured memory. **Memory (raw)** = receipts (exact quotes). **About** = catalog only. Never invent life stage, goals, or taste not grounded in notes/events. Vacuous N-friends filler banned when richer weave exists. Chat length ≈ **3 short beats**. Full reflective essay → detail card / later **M1.73c**. Job 2 (“why read **now**?”) = **M1.8**, not Why discuss. |
| PP20 | **V1 order (updated 2026-11-12)** | **M1.74.9** ✅ → **M1.8** ✅ Phases 1–4 ([READER_STATE.md](./READER_STATE.md): cache, rank, because…, **exclude currently reading**) → **▶ M1.74.8** (Phase 5: Will I like + `DecisionProfile`) → **M1.71.3** (honest `finished_at` / start dates on **paste·chat·import** + **ingest playtest**) → **M1.71.1** reflection → **M1.72** → latency. Then **M1.7c** (parallel OK) → CSV/URL → **Chrome** before **M1.75**. **M1.91c** / **M1.73c** pull on pain only. |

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
| Life-stage / “AI phase” / travel diary in Synthesis | **No capture** — inventing breaks trust (**PP19**) |
| Dedicated taste / goals / mood profile for Why | Not built; hallucinated “you consistently enjoy…” banned in **M1.73b** |
| Contradiction engine (“normally you avoid…”) | Needs anti-pattern model + dense shelf — post-**M1.73c** at earliest |
| Five-beat reflective essay on every Why reply | Too long for Telegram; reserve for **M1.74** / **M1.73c** |

---

## Validation phases (updated)

| Phase | Goal | Status |
|-------|------|--------|
| **1 — Prove memory retention** | Users entrust memory; backlog decisions work | ✅ Playtest + surveys |
| **2 — Effortless memory input** | Photo / screenshot / Whisper / paste | ✅ **M1.9** + **M1.91** + **M1.91b** |
| **3 — Memory becomes useful** | V1 spine packaged; What next + Will I like quality; honest ingest dates; people filter | **← Active** (**M1.8 / M1.71.2 ✅**; **▶ M1.74.8** Phase 5; **M1.71.3** ingest next) |
| **4 — Seed & meet users where they are** | Lazy enrichment · CSV · URL · **Chrome** · thin iOS · Mini App later | After Phase 3 V1 loop |
| **5 — Smarter surfaces** | Dashboard · timeline · nudges | After dense weekly capture |

---

## Prototype path (v1.1 — moment-ordered)

```
✅ M1.68 paste · ✅ M1.7a memory-first · ✅ M1.696 whisper · ✅ M1.69 find_book
✅ M1.7 playtest/surveys · ✅ M1.9 photo + screenshot ingest (+ Telegram gold pack + OCR polish)
✅ M1.91  Unified capture provenance              (A–E; B4 → M1.91b)
✅ M1.73  Why is this here? (memory query harden) (.1–.6)
✅ M1.91b Photo “Why save?” (B4)                  (+ .5 already-read note append)

→ M1.73b Meaning-recovery Synthesis (Why/Who)   ✅
→ M1.74  Telegram book detail (Phases 0–5)       ✅
→ M1.74.9 V1 surface package                     ✅ 2026-08-10
→ M1.8   Read Next / reader state Phases 1–4      ✅ 2026-11-12 ([READER_STATE.md](./READER_STATE.md))
→ M1.74.8 Will I like (`DecisionProfile`)        ← **ACTIVE** (reader state Phase 5; routing/HITL ✅)
→ M1.71.3 Ingest + session dates + playtest      ← **NEXT** after M1.74.8 golden (or parallel if staffed)
→ M1.71   Finish reflection + journey notes      (M1.71.1 / M1.71.0 after .3)
→ M1.72  Friend & source recall (My books people filter)
→ M1.69b Find on detail (mostly done with card Find)

—— beta-ready “remember → see → decide” loop ——

→ M1.7c  Lazy book enrichment                    (↑ priority — customs / smarter catalog)
→ M1.68b Goodreads CSV                           (adoption)
→ M1.92  URL ingest
→ M1.93  Thin capture API / web confirm          (unblocks Chrome)
→ M1.94  Chrome extension                        (desktop capture Telegram can’t reach)

—— nicer browse (after V1 loved; not required to validate thesis) ——

→ M1.75  My books Mini App

—— pull when photo hits wrong list (not on critical path) ——

→ M1.91c Photo Want vs Read target

—— optional after rich users still want deeper weave ——

→ M1.73c Deep “matters to me” reflective Synthesis (parked)

—— post-beta ——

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
| **M1.9 — Photo + screenshot ingest** | ✅ **Done** (+ OCR polish) | Have | Scan shelf / cover / screenshot → confirm → want | Locked gold pack green; confirm; no auto-rec |
| **M1.91 — Unified provenance** | ✅ **Done** (B4 → M1.91b) | **Modify** writers | Every add stores why / who / source / when | A–E + E3; photo Why = **M1.91b** |
| **M1.73 — Why is this here?** | ✅ **Done** | **Modify** discuss/memory_query | `why/who/what I thought` cites memory | .1–.6 + Anathem/Dune TG + S1–S3 |
| **M1.91b — Photo Why (B4)** | ✅ **Done** | **Modify** TG photo confirm | Optional “Why save these?” after import | After M1.73 ✅ |
| **M1.73b — Meaning-recovery Synthesis** | **✅ Done** | **Modify** prompts + facts inject + post-process | Why/Who feels like memory returned (not N-friends filler) | PP19; Anathem + S1/S2 · Suite PP-D |
| **M1.74 — Book detail (Telegram)** | **✅ Phases 0–5** | **Build** thin | Card + My books + jobs keyboard + Why/Find/More | Exit: Phase 7 live TG; Phase 6 Forgotten Why optional |
| **M1.74.9 — V1 surface package** | **✅ Done** | **Modify** UI | Card: **Memory · Will I like / What I thought · Find · More** | Packaging only — no new capabilities |
| **M1.8 — Read Next + reader state** | **Phases 1–4 done** | **Modify** rank + recommend | Rank TBR + exclude in-progress + because… | [READER_STATE.md](./READER_STATE.md) Phases 1–4 ✅; decay honesty → **M1.71.3** |
| **M1.74.8 — Will I like this? quality** | **Active** | **Modify** justify_prior + state | Golden fit + non-fit via `DecisionProfile` | Reader state **Phase 5**; do not duplicate taste logic in prompts |
| **M1.71.3 — Ingest session dates** | **Queued (next)** | **Modify** paste/chat/writers | Honest `finished_at` / optional start on capture | **Ingest playtest** gate before production trust on trajectory |
| **M1.71 — Finish → reflection** | Planned | **Modify** log_read | After finish: “What stood out?” | After **M1.71.3** |
| **M1.72 — Friend & source recall** | Planned | **Modify** (+ My books filter) | Filter My books by person/source (preferred UX) | Lists only stored provenance |
| **M1.69b — Find attach** | Mostly done | **Modify** | Links on detail + after pick | Card Find ✅; residual polish only |
| **M1.7c — Lazy enrichment** | Planned (↑) | **Build** worker | Customs get blurbs/subjects/covers over time | Parallel once imports grow / quality needs catalog |
| **M1.91c — Photo Want vs Read** | **Parked** | **Modify** TG photo confirm | Choose TBR vs Read for photo batch | Pull when wrong-list pain — not critical path |
| **M1.73c — Deep reflective Synthesis** | **Parked** | **Modify** | Longer “matters to me” weave when evidence dense | Only if M1.73b still thin on rich users |

### Beta adoption (after V1 decide loop)

| Milestone | Status | Notes |
|-----------|--------|-------|
| **M1.68b — Goodreads CSV** | Planned | Biggest seed ROI once WHY / What next work |
| **M1.92 — URL ingest** | Planned | Same pipeline + provenance |
| **M1.93 — Thin capture API / web confirm** | Planned | Unblocks Chrome; full web UI optional |
| **M1.94 — Chrome extension** | Planned (before Mini App) | Desktop capture Telegram can’t reach |

### Post-beta / later (moved out of near-term queue)

| Milestone | Status | Why later |
|-----------|--------|-----------|
| **M1.75 — My books Mini App** | Later | Nicer browse only — after Telegram V1 loop is loved |
| **M1.95 — Thin iOS Share Sheet** | Later | After capture API / usage |
| **M1.7b — Simple dashboard** | Later | Telegram detail first |
| **M1.7d — Timeline & search** | Later | WHY chat path first |
| **M2.6 — Insights / nudges** | Later | Dense weekly memory first; includes unread-whisper inbox nudges |
| **M1.96 — WhatsApp** | Later | After pay/usage signal |
| **M1.696 v0.2 — Whisper outbox** | Later | If whisper adoption high |
| **M1.696 inbox pin** | Shipped (chat) | Pinned “N whispers waiting” + short ping → durable unread list |
| **M1.65 — Catalog miss fallback** | Parking | Discovery not the wedge |
| **M1.73c — Deep reflective Synthesis** | Parking | Only if M1.73b still thin on rich users |
| **M1.91c — Photo Want vs Read** | Parking (pull on pain) | Not on V1 critical path |

---

## Priority order (what to run next)

| Order | Deliverable | Milestone | Check |
|-------|-------------|-----------|-------|
| — | Photo ingest (shelf / cover / rec photo) | M1.9 Phase 1 | [x] |
| — | Screenshot ingest (same pipeline) | M1.9 Phase 2 | [x] |
| — | Telegram confirm + number-pick + gold pack | M1.9 D/E | [x] |
| — | OCR polish (title wrap / author split / false-lock) | M1.9 follow-on | [x] |
| — | Why / who / what-I-thought query harden | M1.73 | [x] |
| — | Photo “Why save?” prompt (B4) | M1.91b | [x] |
| — | Meaning-recovery Synthesis | M1.73b | [x] 2026-08-07 |
| — | Telegram book detail + My books + card actions | M1.74 Phases 0–5 | [x] 2026-08-09 |
| **1** | **V1 surface package** (Memory · Will I like · Find · More) | **M1.74.9** | [x] 2026-08-10 |
| **2** | **What next? / reader state** Phases 1–4 (rank + sessions) | **M1.8** | [x] 2026-11-12 — [READER_STATE.md](./READER_STATE.md) |
| **3** | **Will I like?** + honest non-fit (`DecisionProfile`) | **M1.74.8** | [~] ← **active** — reader state Phase 5 |
| **3b** | **Ingest session truth** (paste/chat dates) + playtest fixtures | **M1.71.3** | [ ] **next** — [READING_SESSIONS.md](./READING_SESSIONS.md) step 2; gate decay trust |
| **4** | Post-finish reflection + journey notes | **M1.71** | [ ] after **3b** (M1.71.1 / M1.71.0) |
| **5** | Friend/source filter in **My books** (not chat dump) | **M1.72** | [ ] |
| **6** | Latency pass on spine hot paths | — | [ ] after quality |
| 7 | Lazy catalog enrichment | **M1.7c** | [ ] ↑ (parallel OK) |
| 8 | Goodreads CSV | M1.68b | [ ] |
| 9 | URL ingest | M1.92 | [ ] |
| 10 | Thin capture API / web confirm | M1.93 | [ ] |
| 11 | Chrome extension (desktop capture) | **M1.94** | [ ] before Mini App |
| 12 | My books Mini App (nicer browse) | **M1.75** | [ ] after V1 loved |
| — | Find on detail (residual) | M1.69b | [ ] mostly done |
| — | Photo Want vs Read (pull on pain) | M1.91c | [ ] *parked* |
| — | Deep reflective Synthesis (if 73b still thin) | M1.73c | [ ] *parked* |
| — | iOS / dashboard / timeline / nudges / WhatsApp | Later | [ ] |
| — | ~~Unified provenance on all captures~~ | ~~M1.91~~ | [x] |

**Rule:** Do not start **CSV / URL / Chrome** until **M1.74.8** + **M1.71.3 ingest playtest** feel good on a demo user (**M1.8** ✅, **M1.74.9** ✅). **M1.7c** may run in parallel. **Mini App after Chrome**. **M1.91c** not on critical path (**PP20**).

---

## Master checklist

### Phase A — Capture writes rich memory

- [x] **M1.9 Phase 1** — Photo ingest API + Telegram photo handler
- [x] **M1.9 Phase 2** — Screenshot ingest (chrome / grid / Audible polish)
- [x] **M1.9** — Locked gold pack (`verify_photo_ingest_gold.py --locked`) incl. Telegram twins
- [x] **M1.91** — Unified provenance (`source_type`, person, label, reason, `captured_at`) on photo / paste / whisper  
  - [x] Phase A — shared contract (`app/provenance.py` + `tests/test_provenance.py`)  
  - [x] Phase B — photo writer + “Reading Memory” confirm (**B4** → **M1.91b** ✅)  
  - [x] Phase C — paste + whisper alignment + append-on-re-save (+ C5 annotated one-liners)  
  - [x] Phase D — demo + regression + confirm UX (D5–D9) + human TG sign-off  
  - [x] Phase E — already-on-TBR Yes/No perspective confirm (**PP18**) + E3 Anathem playtest  
- [x] **M1.91b** — Photo “Why save?” Telegram prompt (**B4**)

### Phase B — Memory becomes useful (beta core)

- [x] **M1.73** — Why / who / what-I-thought (**✅ 2026-08-06** · .1–.6 + Suite PP-B / S1–S3)
- [x] **M1.91b** — Photo “Why save?” (B4) — **✅ 2026-08-06** (+ .5 already-read append)
- [x] **M1.73b** — Meaning-recovery Synthesis (PP19) — Phase 0–4 ✅ · Suite PP-D
- [x] **M1.74** Phases 0–5 — card + My books + jobs + Why/Find/More (**✅ 2026-08-09**)
- [x] **M1.74.9** — V1 surface package (Memory · Will I like / What I thought · Find · More) **✅ 2026-08-10**
- [x] **M1.8** — Read Next + **reader state** (Job 2) Phases 1–4 — **[READER_STATE.md](./READER_STATE.md)** ✅ 2026-11-12
  - [x] 2026-11-11 — Spec + roadmap dedup (Phases 0–7; page trajectory; cache)
  - [x] Phase 1 — `reader_state_v1` snapshot + cache invalidation (`app/reader_state.py`)
  - [x] Phase 2 — rank full TBR → top‑k → backlog LLM (`tests/test_backlog_rank.py`)
  - [x] Phase 3 — intro/contrast/footer/post-checks (`tests/test_backlog_postprocess.py`; TW-REG-12x later)
  - [x] Phase 4 — sessions: exclude in-progress, trajectory hooks (`tests/test_reading_sessions.py`)
  - [ ] Phase 6 (later) — catalog rec reads same snapshot
  - [ ] Phase 7 — `inspect_reader_state.py` + QUALITY_EVALUATION links
- [~] **M1.74.8** — Will I like quality (+ honest non-fit) — **▶ active** (reader state Phase 5)
  - [x] 2026-08-12 — Telegram **book-id adapter** (`app/telegram_card_adapter.py`): Memory / Will I like / What I thought skip NL `run_agent` (fixes last-rec / recommend hijack)
  - [x] 2026-08-12 — Discuss guards: Want subject + note-referenced titles not treated as false finished reads on `justify_prior`
  - [x] 2026-08-12 — **Note→finished HITL**: detect “I loved *Title*” in want notes at ingest + Will I like footer; Yes/No log confirm (`app/note_mentioned_reads.py`)
  - [x] 2026-08-15 — Title-add UX polish: collapse confirm into one “Saved… + note?” message; defer card until after note-mention Yes/No; **Don’t ask again** after No; log callback interactions; sanitize `Title by Author` in entities
  - [x] 2026-08-17 — **Cover + card polish** (see session checkpoint)
  - [ ] Golden 2-paragraph fit + non-fit **using `DecisionProfile`** (do not duplicate finished-read logic in prompts — see reader state doc)
  - [ ] Demo-user QA (Solitaire / Dan Brown note-mention)
  - [ ] **Memory receipts:** Simon whisper on Angels (optional)
- [~] **M1.71** — Reading sessions + finish reflection — **[READING_SESSIONS.md](./READING_SESSIONS.md)**
  - [x] **M1.71.2** — started / currently reading: chat v0 + card Change status (Started · Finished · DNF · Back to TBR) + caption chip — 2026-11-12
  - [x] **M1.71.4** / **M1.8.6** — exclude currently-reading from What next? pool
  - [ ] **M1.71.3** — ingest + chat `finished_at` / optional start dates + **ingest playtest** (**next** after M1.74.8 golden)
  - [ ] **M1.71.1** — finish “What stood out?” prompt
  - [ ] **M1.71.0** — journey notes preserved across status (anti overwrite)
- [ ] **M1.72** — Friend & source recall (My books people filter preferred)
- [ ] **M1.74** Phase 7 — live TG exit (Phase 6 Forgotten Why optional / skip)
- [ ] **M1.69b** — Find attach (residual; card Find mostly done)
- [ ] **M1.91c** — Photo Want vs Read — *parked* (pull on wrong-list pain)
- [ ] **M1.73c** — Deep reflective Synthesis — *parked* (only if 73b still thin)
- [ ] Latency pass on spine hot paths — after quality

### Phase C — Seed & distribution (after B V1 loop)

- [ ] **M1.7c** — Lazy book enrichment *(↑ — parallel OK once customs / quality need it)*
- [ ] **M1.68b** — Goodreads CSV
- [ ] **M1.92** — URL ingest
- [ ] **M1.93** — Thin capture API / web confirm *(unblocks Chrome)*
- [ ] **M1.94** — Chrome extension *(desktop capture; before Mini App)*

### Phase D — Post-beta surfaces

- [ ] **M1.75** — My books Mini App *(nicer browse — after V1 loved; not V1-critical)*
- [ ] **M1.95** — Thin iOS Share Sheet
- [ ] **M1.7b** — Simple dashboard
- [ ] **M1.7d** — Timeline & search
- [ ] **M2.6** — Insights / nudges *(incl. unread-whisper proactive nudge — M2.6.5)*
- [x] **M1.696 inbox** — Pin + short ping → durable unread list *(chat)*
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
- [x] Provenance richness on photo import (writer) → **M1.91 Phase B** (paste/whisper still Phase C)

---

## M1.91 — Unified capture provenance ✅ **DONE** (B4 deferred)

> ### ✅ Closed 2026-08-06
>
> **Phases A–E complete.** E3 Anathem multi-friend playtest passed (Maya/Jordan/Priya).  
> **Deferred:** photo post-import “Why save?” (**B4**).  
> **Next milestone:** **M1.73** — multi-source why-saved / cite every friend.
>
> Regression: [POST_PLAYTEST_REGRESSION.md](../tests/POST_PLAYTEST_REGRESSION.md) (PP-CAP / PP-PROV / PP-WHISPER / Suite PP-C).

**Build vs modify:** **Modify** existing writers (photo apply, paste import, whisper redeem, `reading_events`, want/read notes). Prefer **no new list columns in v1** — put structured keys on `reading_events.metadata_json` + keep human `want_note` / `read_note` for discuss.

**User moment facilitated**

> **“I found something worth remembering — and I don’t want to lose *why*.”**  
> Capture (photo / paste / whisper) stops being “title landed in a list” and becomes “this is in my Reading Memory *because…*”.

**Biggest UX addition**

> After import / redeem, the bot confirms in **memory language** and (when known) shows the reason line — so the user *feels* the memory was kept, not just a catalog row. This is the write-side foundation for M1.73 “Why is this here?” (read-side).

**Status in code (2026-08-02)**

| Path | What persists | Gap |
|------|---------------|-----|
| Photo | ✅ Notes when reason/label/person supplied; per-title + batch events carry `source_type=photo\|screenshot`; TG copy = Reading Memory; re-save with note appends | No TG “Why save these?” prompt yet (B4) |
| Paste | ✅ Multiline + structured person/label; re-import merges; **C5** annotated one-liners → import writers | Confirm-copy polish → Phase D |
| Whisper | ✅ `source_type=whisper`; Reading Memory; already-want appends; **E1** already-on-TBR → Yes/No perspective confirm | Multi-source *answers* → **M1.73**; photo reason UI → **B4** |

**Goal:** Every capture path writes the same logical memory object:

| Field | Examples | v1 storage |
|-------|----------|------------|
| `source_type` | photo · screenshot · paste · whisper · url · csv | event `metadata_json` |
| `source_person` | Ryan, Peter, … — **optional; `null` = self/unknown** | metadata (+ `friend_recommendations` for whispers) |
| `source_label` | BookTok, Lex, podcast, bookstore | metadata |
| `reason` | “Said it changed how he thinks about startups” | `want_note` / `read_note` / `event_text` |
| `captured_at` | when **saved to memory** (not started/finished reading) | `added_at` / event `created_at` (already exist) |

**Locked contract (2026-08-01)**

| Rule | Detail |
|------|--------|
| No `"myself"` | Self-discovery → `source_person=null` + `source_label` (e.g. BookTok). Implied self. |
| One book, many sources | One want/read row; each new person/label → **append** `reading_events` (+ friend row if whisper). Never clobber prior reason. |
| “Everyone recommends X” | **Query** over distinct people/labels (M1.72 / Read Next signal) — M1.91 only ensures append-only writes. |
| Roll-up note | Optional later: `want_note` one-liner (“Ryan, Anna, + BookTok”); v1 may keep latest or first human reason + full history in events. |
| Friend voices | **Source of truth** = `friend_recommendations` + `recommended_by_friend` events (one row/event per person). Merged `want_note` is denormalized convenience only — **M1.73** synthesizes “Person A said…, Person B said…” from the separate store, not by parsing the blob. |

**Stories:** 1 (found a book), 2 (whisper), foundation for 5–8 (why / who / context).

### Implementation phases (quality gates)

Execute in order. Do not start M1.73 until **Phase E (E1)** ships (so second+ whispers are capturable with the right CTA) and Phase D human sign-off is acceptable.

#### Phase A — Shared provenance contract

| Sub | Item | Status |
|-----|------|--------|
| M1.91.A1 | Add `app/provenance.py`: normalize → `{source_type, source_person\|null, source_label, reason}` | [x] |
| M1.91.A2 | Helpers: `format_reason_note(...)` + `provenance_event_metadata(...)`; reject / normalize fake `"myself"` → null | [x] |
| M1.91.A3 | Unit tests: self+BookTok (null person); whisper person; paste recommender; **second source appends** (`tests/test_provenance.py`) | [x] |

**Exit A:** ✅ Pure functions + tests; no writer wiring yet. → **Phase B** next.

#### Phase B — Photo writer (largest gap)

| Sub | Item | Status |
|-----|------|--------|
| M1.91.B1 | `photo_import_apply`: pass note into `add_to_want_list` / `add_custom_want` / read equivalents when provided | [x] |
| M1.91.B2 | Per-title events: `source_type=photo\|screenshot`, image path / batch id in metadata (not only batch event) | [x] |
| M1.91.B3 | Telegram confirm copy: “Added to Reading Memory” (optional group-note later) | [x] |
| M1.91.B4 | Optional v1: after import, ask one line “Why save these?” → same note on selected rows (thin; full group-note UI stays M1.93) | [ ] deferred — apply accepts `reason=` today; Telegram prompt UI later |

**Exit B (code):** ✅ Photo import writes notes when reason/label/person supplied; per-title + batch events carry `source_type`.  
**Exit B (human):** ⏸ **Test / sign-off pending** (see Resume box above) → then **Phase C**.

**Key files (Phase B):** `app/provenance.py` · `app/photo_import_apply.py` · `app/photo_import_telegram.py` · `app/photo_import_preview.py` (`screenshot_kind`) · `app/reading_events.py` · `tests/test_photo_import_apply.py` · `tests/test_photo_import_telegram.py` · `scripts/smoke_photo_import_apply.py`

#### Phase C — Paste + whisper alignment

| Sub | Item | Status |
|-----|------|--------|
| M1.91.C1 | Paste: keep flattened note for humans; also write `source_person` / `source_label` / `source_type=paste` into event metadata (stop dropping structured fields) | [x] |
| M1.91.C2 | Whisper redeem: set `source_type=whisper` on events; keep `friend_recommendations` as multi-person store (already append-friendly) | [x] |
| M1.91.C3 | Confirm / redeem copy uses same “Reading Memory” language | [x] |
| M1.91.C4 | Re-save / second whisper for same title: **append** provenance event (and friend row); do not wipe prior `want_note` without merging | [x] |
| M1.91.C5 | Annotated **one-liners** (`Want: X because Y…`, `Title — note`, `Bought X after hearing…`) route through import/provenance writers — not bare `add_want` / `log_read` | [x] |

**Exit C (code):** ✅ Same metadata keys on photo / paste / whisper; append + note merge on re-save (multiline **and** annotated one-liners).  
**Exit C (human):** ⏸ **Telegram retest C5** (6/11/12) → then **Phase D**.

**Key files (Phase C):** `app/want_list_log.py` · `app/multi_book_log.py` · `app/paste_import.py` · `app/whisper_redeem.py` · `app/onboarding.py` · `app/store.py` (merge notes) · `tests/test_provenance_phase_c.py`

#### Phase D — Demo + regression + confirm UX (quality)

Playtest 2026-08-04 locked these **confirm-copy** items here (not M1.73). Writers may already be correct; Phase D makes the **user-visible** confirm path consistent. Web/detail UI later (**M1.74** / **M1.93**) helps edit notes, but does **not** replace Telegram confirm standardization.

**Playtest UX lock (cases 2 / 3 / 12 — do not drop):**

| Case | User pain | Phase D fix |
|------|-----------|-------------|
| 2 | Read paste ends with “Paste want within ~90s” instead of the want-list menu | **D5–D6** — one shared closer for want **and** read |
| 3 | “nothing new added” hides that notes were the intent | **D7** — lead with notes-saved copy |
| 6/11/12 | Different one-line confirms (`already on your list` / `I've saved…`) + dropped notes | **C5** writers first; **D5 + D8** confirm family + regression |
| 12 | Too many confirm routes → high cognitive load | **D5 + D9** — standardize capture confirms; document intentional short chat paths |

| Sub | Item | Status |
|-----|------|--------|
| M1.91.D1 | Seeded demo: photo (+ note) · paste (Recommended by X) · whisper → inspect DB notes/events | [x] `scripts/smoke_m191_provenance_demo.py` |
| M1.91.D2 | Manual: each path answerable by raw SQL / discuss with *existing* why-saved (even before M1.73 harden) | [x] demo inspect + D2 ask in script footer |
| M1.91.D3 | Add `PP-MEM` / capture cases to [POST_PLAYTEST_REGRESSION.md](../tests/POST_PLAYTEST_REGRESSION.md) | [x] |
| M1.91.D4 | Photo gold pack still green (`verify_photo_ingest_gold.py --locked`) — no OCR regressions | [x] 8/8 (2026-08-04) |
| M1.91.D5 | **Confirm UX — one family:** want + read (+ photo) use the same **Reading Memory** closer + **shared next-steps menu** (same list after both; no separate “read-only” closer) | [x] |
| M1.91.D6 | **Drop / soften 90s nudge:** when user is **not** mid split-paste (`import_expects_want_continuation` false / stale), replace “Paste your want-to-read section within ~90 seconds” with a light anytime line (e.g. “You can paste want or read lists anytime”) **and** still show the shared menu from D5. Keep the 90s prompt only for true HAVE→WANT split sessions | [x] |
| M1.91.D7 | **Note-only updates:** when titles already in memory and notes were saved, **lead with notes** — target copy shape: “All N titles were already in Reading Memory (want/read list) — only saved personal notes on N books”. Do **not** headline with “nothing new added (skipped…)” | [x] |
| M1.91.D8 | Regression: annotated one-liners (C5 shapes: Circe+Lex, PHM+Anna merge, Zine+shelf) never leave bare title / null note when user supplied reason/person/label; confirms use Reading Memory family | [x] `tests/test_provenance_phase_{c,d}.py` |
| M1.91.D9 | Spot-check: short chat `add_want` / `log_read` confirms for *unannotated* single titles stay intentional (e.g. “I've saved *X*…”); document triggers vs import family in regression pack so we don’t re-fragment | [x] |

**Exit D (milestone done):**

- [x] Demo: photo + whisper + paste each leave reason and/or structured provenance when context was supplied
- [x] No capture path writes a bare title with zero provenance when user/friend supplied context (includes annotated one-liners)
- [x] Confirm UX says **Reading Memory** with one shared menu pattern after want **and** read (D5–D6)
- [x] Note-only re-saves are affirmatively confirmed (D7)
- [x] Annotated one-liner regression green (D8); unannotated short-chat path documented (D9)
- [x] **Human Telegram sign-off** (playtest matrix) — accepted 2026-08-06 for capture/confirm paths exercised; Circe mangled-note residual + photo B4 deferred (not D blockers)

**Parked after M1.91 (do not pull into D):**

| Item | Milestone |
|------|-----------|
| Why-saved cites **all** sources (friend + paste people/labels) — e.g. PHM shows Simon **and** Ryan/Anna | **M1.73** |
| Bot says “Recommended by X / via BookTok” instead of only “personal notes” | **M1.73** (copy + retrieve) |
| Edit note on a book in a card/text box | **M1.74** / **M1.93** |
| Photo post-import “Why save these?” prompt (B4) | **M1.91b** (thin TG) · full group notes → **M1.93** |
| Why-saved lists every friend’s quote | **M1.73** (E1 only ensures second+ whispers are *captured* with the right CTA) |

#### Phase E — Whisper already-on-TBR confirm (**PP18**) + hand-off

Lowest-friction place for Option B: same redeem path as **C2/C4** (`whisper_redeem` + Telegram handlers). No new tables; no M1.73 retrieve work. Do this **before** multi-whisper playtest and before relying on M1.73 demos.

| Sub | Item | Status |
|-----|------|--------|
| M1.91.E1 | **Already-on-TBR whisper card (Option B):** On `/start whisper_*`, if title already on recipient want list → card copy: “*Title* is already on your TBR. *Person* thinks you should read it because *Y*. Add this to your Reading Memory?” Inline **Yes** / **No** (not “Add to TBR”). Yes → same append path as today’s `already_want` (friend row + events + note merge). No → no write; mark token handled / dismiss without memory. First-time (not on want) keeps **Add to TBR**. Already-read path: keep distinct copy (do not confuse with TBR). | [x] `whisper_redeem.py` + `telegram_handlers.py` (2026-08-05) |
| M1.91.E2 | Tests: not-on-want → Add to TBR; on-want → perspective confirm; Yes appends second friend; No leaves DB unchanged (`tests/test_provenance_phase_c.py` or new `test_whisper_already_want_confirm.py`) | [x] `tests/test_whisper_redeem.py` |
| M1.91.E3 | Manual: two deep links, same book, different senders → first Add to TBR, second Yes → inspect two `friend_recommendations` + two friend events | [x] 2026-08-06 Anathem: Maya/Jordan/Priya — 3 friend rows + 3 friend events |

**Exit E:** Second+ whisper on an existing TBR title never depends on the user re-interpreting “Add to TBR”; perspective confirm works; writers still append-only.

**Then hand off (out of M1.91 scope):**

| Item | Notes |
|------|-------|
| Harden `memory_query` / prompts; **multi-source WHY** (“Person A said…, Person B said…”, “3 people agreed…”) | **M1.73** |
| Book detail “Why is this here?” card | **M1.74** |

**Out of scope for M1.91:** new recommend engine; web group-note UI; CSV/URL writers (call the helper later); new list columns; **started/finished reading** (→ M1.71); **while-reading quotes/thoughts** (→ M1.71 Phase 2 / later); “everyone recommends” UI (→ M1.72); silent auto-append on whisper link open (Option A — rejected for v1, **PP18**).

**Depends on:** M1.9 ✅ · M1.68 ✅ · M1.696 ✅  

---

## M1.73 — Why is this here? (memory query harden) ✅ **DONE**

**Build vs modify:** **Modify** `discuss_utils` `memory_query`, prompts, routing, onboarding examples.

**Problem:** Partial “why did I save…?” exists but is inconsistent; does not always cite person/date/source; “who recommended [title]?” and “what did I think…?” were under-routed.

**Goal:** Signature queries always grounded:

- Why did I save Atomic Habits? / Why is X on my list?
- Who recommended Thinking Fast and Slow? *(book-centric — distinct from “What did Maya recommend?”)*
- What did I think about Dune?

When **multiple** provenance events exist, list **all** (person + label + date + reason) — not only the latest note. Prefer: **you saved because…** vs **Person A/B said…**

### Executable phases

| Sub | Piece | What “done” means | Status |
|-----|-------|-------------------|--------|
| M1.73.1 | **Routing** — why / who / what-I-thought → `memory_query` + correct submode; title extract; not stolen by rec/want/friend-list | Unit tests green; Telegram asks hit discuss | [x] 2026-08-06 |
| M1.73.2 | **Prompt fail-closed** — cite only stored provenance; never invent friends; section assembly (Memory deterministic) | Prompt + guard + assembly | [x] 2026-08-06 (playtest harden) |
| M1.73.3 | **Evidence priority** — notes / friend messages before catalog; cross-catalog orphan want/read join; event dedupe | Retrieve payload + prompt | [x] 2026-08-06 |
| M1.73.4 | **Multi-source aggregate** — all friends; user note vs whisper attribution; Why/Who/Tell-me-more/What-I-thought sections | Anathem + Dune TG playtest OK | [x] 2026-08-06 |
| M1.73.5 | Help / onboarding examples for the three asks (+ photo ingest in Import) | Copy in welcome/help | [x] 2026-08-06 |
| M1.73.6 | Automated + Suite PP-B | Regression + `test_m173_smoke_shapes` S1–S3 | [x] 2026-08-06 |

**Depends on:** M1.91 ✅  

**Exit criteria:** ✅ Met — evidence-backed Why/Who/What-I-thought; multi-whisper cites every friend; S1–S3 automated; Suite PP-B catalog updated.

### Smoke shapes (generalize beyond Anathem) — **M1.73.6**

| # | Shape | Automated |
|---|--------|-----------|
| S1 | Only your note | `tests/test_m173_smoke_shapes.py::test_s1_only_your_note_no_invented_friends` |
| S2 | One friend | `…::test_s2_one_friend_exactly` |
| S3 | Custom-title want | `…::test_s3_custom_title_want_resolves_without_wrong_book` |

---

## M1.73b — Meaning-recovery Synthesis (Why/Who) *(✅ Phase 0–4 · 2026-08-07)*

**Build vs modify:** **Modify** Why/Who Synthesis prompts + structured-facts inject + post-process. Keep deterministic **Memory (raw)**. Catalog stays in **About** only.

**Problem (locked after Anathem playtest 2026-08-06; reframed 2026-08-07):** M1.73 made evidence trustworthy, but Synthesis fail-closed to count filler (“3 friends also pointed you here”). Surveys say the job is not “summarize why saved” or “summarize the book” — it is **recover forgotten personal context**: remind me why *this* mattered *to me*. Synthesis must center the **person ↔ book** relationship.

**Goal:** Asking *why did I save [title]?* / *who recommended [title]?* returns a short weave that feels like **memory returned** — not a re-dump of Memory and not vacuous N-friends copy. User-facing ask can stay “why did I save…?”; Synthesis answers **why this became / stays meaningful to this person** (**PP19**).

### Phase 0 — PP19 lock ✅ **(2026-08-07)**

**Shipped:** Contract only (no code). Binding for Phases 1–4.

#### Locked contract (pass/fail)

| # | Rule | Pass looks like | Fail looks like |
|---|------|-----------------|-----------------|
| C1 | **Job** = recover meaning for *this person* × *this title* | Synthesis reconstructs forgotten personal context | Book summary / Goodreads blurb energy |
| C2 | Ask vs answer | User may say “why did I save X?”; answer = why it became/stays meaningful | Literal FAQ filler with no personal weave |
| C3 | **Memory (raw)** = receipts | Exact your-note + friend quotes | Paraphrase-only Memory; missing friends |
| C4 | **About** = catalog only | Plot/genre in About | Catalog in Synthesis or Memory |
| C5 | **Evidence only** | Uses note / friends / status / provenance / ≤1 shelf echo | Invented life stage, goals, “AI phase,” taste profile |
| C6 | **Chat shape** ≈ 3 beats | Anchor → people → status/personal | Five-beat essay / “Enjoy!” closer |
| C7 | **No N-friends filler** when richer weave exists | Names + angles, or note-led anchor | “3 friends also pointed you here” as the whole answer |
| C8 | **Sparse → short** | Honest “you left this note…” / “no note yet” | Padding with catalog or invented diary |
| C9 | **Job 2 stays out** | “Why read **now**?” / mood decide → **M1.8** | Why-saved Synthesis pitches “read it this week because mood…” |
| C10 | **Who vs Why** | Same evidence; Who foregrounds people; Why leads with your reason when present | Who dumps catalog; Why ignores friends on file |

#### Acceptance test cases (verify after Phases 1–4; use in Phase 4 playtest)

Setup once per case, then ask the listed query on Telegram (or agent discuss path).

| ID | Setup (captured memory) | Ask | Expect **Synthesis** | Expect **Memory (raw)** | Expect **About** | Must **not** |
|----|-------------------------|-----|----------------------|-------------------------|------------------|--------------|
| **TC1** Rich Why | Your note + 3 friends with distinct whisper texts (Anathem-shaped) | `why did I save [title]?` | Anchor from **your** note (rewritten); friends as people+angles; optional status | All 3 friend quotes + your note exact | Catalog OK if present | “N friends also pointed you here” as the whole Synthesis; inventing a 4th friend; catalog plot in Synthesis |
| **TC2** Who (same book) | Same as TC1 | `who recommended [title]?` | Names the friends (angles OK, short) | Same receipts as TC1 | Catalog OK | Treating whisper text as “you wrote”; empty Synthesis when friends exist |
| **TC3** S1 only-note | Want note only, no friends | `why did I save [title]?` | Leads with your reason; short | Your note only | Catalog OK / skip | Invented friends (“Maya said…”) |
| **TC4** S2 one-friend | One whisper, no user note | `why did I save [title]?` / `who recommended…?` | Attributes that one friend | That friend’s quote | Catalog OK | Labeling whisper as “Your note”; inventing extra friends |
| **TC5** Sparse empty | Title on list, no note, no friends | `why did I save [title]?` | Honest short (“no note / no friend on file”) | Says nothing on file (or equivalent) | Catalog OK | Invented diary / life stage / “you always loved…” |
| **TC6** Status | Same title on TBR for a long time **or** finished with rating | `why did I save [title]?` | Mentions status when facts injected (Phase 2+) | Unchanged receipts | Catalog OK | Fake “you finished last week” if not on file |
| **TC7** Capture source | Photo/paste with `source_label` or clear photo Why reason | `why did I save [title]?` | May mention source lightly if present | Note/reason in receipts | Catalog OK | “From Instagram” when no label stored |
| **TC8** Shelf echo | One finished read with a concrete shared trait + pick has note | `why did I save [title]?` | At most **one** comparison, or none | Receipts only for this title | Catalog OK | Listing many finished reads; defaulting to Foundation/etc. with no trait |
| **TC9** Catalog bleed | Catalog description exists | Any Why/Who | No plot dump in Synthesis | No catalog sentences in Memory | Plot lives here only | Synthesis that could pass as a Goodreads blurb |
| **TC10** Job 2 separation | Any | `why should I read [title] now?` / backlog Read Next | **Not** judged as M1.73b Why Synthesis | — | — | Changing Why-saved prompt to answer “read now” mood/decision (belongs **M1.8**) |

**Baseline today (pre–Phase 1):** TC3/TC4 Memory paths already covered by M1.73 S1/S2. TC1 Synthesis often **fails** on N-friends filler — that is what Phases 1–3 fix.

### What Synthesis may use (evidence we already have)

| Priority | Input | Source today |
|----------|--------|--------------|
| Must | User reason (rewritten naturally) | `want_note` / `read_note` |
| Must | Friend angles (name + theme, not raw re-quote of every line) | `friend_recommendations` / Raw memory bullets |
| Must | Current status | List membership + event ages + rating + return count |
| Usually | Capture source (light) | Provenance `source_type` / `source_label` / reason on events |
| Usually | At most **one** concrete finished-read comparison | Existing read-context section for memory_query |
| Spice only | Friend-count (“three people independently…”) | Only when richer weave is impossible |

### Chat shape (Telegram)

~**3 short beats** — not a five-part essay:

1. **Anchor** — original / dominant personal reason  
2. **Human context** — friends as people with angles  
3. **Status / personal connection** — still unread N months · finished + rating · returned N times · optional one shelf echo  

Longer reflective form → **M1.74** card / later **M1.73c**.

### Executable run phases (quality-gated — run in order)

Each phase ends with a **quality gate** before the next starts. **PP19** (Phase 0) is the contract for every later phase.

| Phase | Name | What you ship | Quality gate before next | Status |
|-------|------|---------------|--------------------------|--------|
| **0** | **PP19 lock** | Contract + acceptance TCs below | You say “start Phase 1” | [x] 2026-08-07 |
| **1** | **Prompt (PP19)** | Rewrite Why/Who addenda in `prompts.py` to the meaning-recovery brief | Unit/smoke: prompt text present; no catalog-in-Synthesis instructions; sparse→concise called out | [x] 2026-08-07 |
| **2** | **Facts inject** | Structured status + light provenance lines into discuss payload before LLM | Unit: TBR age / finished+rating / return count / source_label appear when data exists; absent when not | [x] 2026-08-07 |
| **3** | **Post-process + fallbacks** | Fix `_default_synthesis` + assembly: augment under-attributed friends; ban N-friends-only when note/angles exist; strip catalog bleed; optional **max-one** shelf echo (skip if none) | Unit: Anathem-shaped fixture no longer defaults to “N friends also pointed you here”; S1/S2 still honest | [x] 2026-08-07 |
| **4** | **Regression + playtest** | Automated regression + live TG Why; run **TC1–TC10** | Exit criteria checklist green → mark M1.73b ✅ | [x] 2026-08-07 — Suite PP-D; Klara/Anathem gold locked |

**Roadmap ids:** Phase 1 = M1.73b.1 · Phase 2 = M1.73b.2 · Phase 3 = M1.73b.3+M1.73b.4 · Phase 4 = M1.73b.5.

**Build order = phase order.** Do not start Phase 2 until Phase 1 gate passes; same for 3→4.

### Explicitly out of scope for M1.73b

- Invented life stage, goals, “AI phase,” travel diary  
- Dedicated taste / mood / goals profile  
- Contradiction engine  
- “Why should I read this **now**?” → **M1.8**  
- Catalog / genre / bestseller / author bio in Synthesis  
- Splitting into four separate Why products in one milestone  
- **M1.91c** Want vs Read picker  

**When:** Immediately — **next** after M1.91b ✅ (**PP20**). Before **M1.74** so the card is not an empty shell.

**Depends on:** M1.73 ✅ (Memory raw + routing) · M1.91 provenance ✅  

**Not the same as:** **M1.8** (Read Next / “why read **now**”) · **M1.73c** (deeper reflective weave) · **M1.74** (presentation surface)

**Exit criteria (Phase 4):**

- [x] Demo Why on a rich multi-friend title feels personal (anchor + people + status), not “N friends also pointed you here”
- [x] Sparse titles stay honest and short (no invented diary)
- [x] Memory (raw) still exact quotes; About still catalog-only
- [x] S1 / S2 / Anathem-style regression green

**Closed:** 2026-08-07 — see Suite **PP-D** in [POST_PLAYTEST_REGRESSION.md](../tests/POST_PLAYTEST_REGRESSION.md).

---

## M1.73c — Deep reflective Synthesis *(parked — optional)*

**Build vs modify:** **Modify** Synthesis when evidence is dense.

**When to open:** Only if **M1.73b** still feels thin for users who already have rich notes + multiple events + finishes. Not on the beta critical path.

**Candidates (later):** Longer “why this matters to me” mode; light taste lines **strictly** grounded in their notes; journey-as-story polish (overlaps **M1.7d** / M1.74.4). Still **never** invent life stage without capture.

**Playtest note (2026-08-07):** Empty-evidence Why (e.g. *Educated* with no note/friends) currently stays honest (“nothing on file”). Soft fallback — frame a **labeled guess** from liked themes / finished reads / genres — is attractive but **deviates from PP19 memory-only**. Park here (not M1.73b): must be explicitly framed as hypothesis, never as recovered memory. Overlaps M1.73c.3 + optionally M1.8 taste framing.

| Sub | Piece | Status |
|-----|-------|--------|
| M1.73c.1 | Gate: only run deep weave when evidence density threshold met | [ ] *parked* |
| M1.73c.2 | Optional longer beats for detail card / “tell me more” | [ ] *parked* |
| M1.73c.3 | Grounded pattern lines from notes (no profile DB) | [ ] *parked* |
| M1.73c.4 | Empty-evidence soft shelf hypothesis (labeled guess, not memory) | [ ] *parked* |

---

## M1.91b — Photo “Why save?” (B4) *(capture polish — tracked explicitly)* ✅

**Was:** M1.91.B4 deferred (“optional v1 after import”). Not lost — parked here so it stays visible.

**Goal:** After Telegram photo confirm, ask one line **“Why save these?”** (optional) → apply same `reason` to selected rows via existing `photo_import_apply` (`reason=` already works). Caption-as-reason can be a thin follow-on.

| Sub | Item | Status |
|-----|------|--------|
| M1.91b.1 | After photo import confirm, prompt once for optional why/reason | [x] |
| M1.91b.2 | Persist via apply `reason=` + `source_type=photo\|screenshot` | [x] |
| M1.91b.3 | Optional: use image caption as default reason when present | [x] (*use caption*) |
| M1.91b.4 | Suite / regression for photo+reason Telegram path | [x] (`tests/test_photo_import_telegram.py`) |
| M1.91b.5 | Already-on-**read**: still append Why onto `read_note` + event; honest confirm (never claim notes saved when dropped) | [x] |

**Out of scope here:** Full group-note multi-select UI → **M1.93.5**. Photo Want vs Read picker → **M1.91c**. Timestamped multi-note timeline UX → **M1.7d** (+ detail card **M1.74**).

**When:** ✅ Done (2026-08-06). Fixture playtest: `cover_01` → Anna Karenina reason in Memory; `screenshot_01` → use caption. Live TG: Ove/Henrietta shared Why ✅; already-read append fixed in .5.

**Depends on:** M1.9 ✅ · M1.91 apply writers ✅  

**User experience:** Photo → preview → Import → bot asks optional *“Why save these?”* → skip / type a reason / *use caption* → titles land on TBR with that note → later `why did I save [title]?` cites it. If a title is already read, memory still grows (note appends on the read row).

---

## M1.91c — Photo Want vs Read target *(capture polish — PARKED)*

**Goal:** After photo preview (or with Why-save), let the user choose **Save to TBR** vs **Mark as read** for the selected batch — so finished / re-read stacks write to the right list while still appending notes (M1.91b.5).

| Sub | Item | Status |
|-----|------|--------|
| M1.91c.1 | TG prompt or buttons: Want vs Read for pending photo selection | [ ] |
| M1.91c.2 | Wire `target=` through pending → apply (already supported in apply) | [ ] |
| M1.91c.3 | Confirm copy + Why prompt copy reflect chosen list | [ ] |
| M1.91c.4 | Suite / smoke | [ ] |

**Default remains Want** (shelf/cover hauls). Web full table already planned under **M1.93.4**.

**Depends on:** M1.91b ✅  

**When:** **Parked** off the critical path (**PP20**). Pull when live photo demos repeatedly land on the wrong list — **not** before **M1.73b** / **M1.74**.

---

## M1.74 — Telegram book detail card + moment navigation

**Build vs modify:** **Build** thin Telegram presentation over existing Store rows (not a Mini App / web dashboard).

**Problem:** Memory is trapped in chat archaeology; episodic users (survey: weeks between opens) will not remember NL commands. Books feel like DB rows, not recoverable reading life.

**Goal:** Persistent **jobs keyboard** + **book card** as the object users land on at turning points (decide / recover / capture).

### Phase 0 — Product contract *(locked 2026-08-08)*

| Decision | Lock |
|----------|------|
| Nav | Persistent reply keyboard: **What next?** · **My books** · **Add books** (chat-first; Mini App later) |
| Add books | Hub message → Photo · Title & author · Paste list · Cancel |
| My books | **Chat v1:** chooser Want / Read → compact title list + chips (Newest · Most Recs · Search). **Library UI** → **M1.75 Mini App** (covers/grid). Job-split chips later. |
| Card chrome | Cover (when available) · Title · Author · Status · **humanized short why (1–2 lines)** |
| Card actions (Phase 5 shipped) | Why · Find · More (+ Who / Notes / Discuss / Whisper / Will I like / status / remove) |
| Card actions (**M1.74.9 V1 target**) | **Memory** (why+who+notes/date) · **Will I like this** · **Find** · **More** (Discuss · Whisper · status · remove) |
| More menu | Notes · Who recommended · Discuss · **Whisper** (send to a friend) · Why I’d like this (when TBR/rec) · Change status · Remove. Whisper stays book-scoped under More (not the jobs bar) — receive path remains `/start whisper_*` deep link |
| Card job | “What is this + what can I do?” — not the full essay |
| Why button | Full M1.73b meaning-recovery (Synthesis + evidence inside that flow) |
| Proactivity in M1.74 | **Forgotten Why** optional wedge after card+keyboard green — not Phase 1. No unread-count nags. No full cross-book Notice engine |
| Find | Primary action (M1.69) |
| Covers | Open Library Covers API → store **URL / OL ids** on catalog (M1.74.3 / M1.7c.3b); text-only fallback |
| What next? picks as cards | **M1.8.8** (reuses M1.74 card renderer) |

**Short why vs Why button:** Short blurb = teaser on the card (1–2 lines from note/friend/status). **Why it's here** = full meaning-recovery reply (same quality as live Why discuss). Not two different products — teaser vs expand.

### Subs

| Sub | Item | Status |
|-----|------|--------|
| M1.74.0 | Phase 0 contract (above) | [x] 2026-08-08 |
| M1.74.1 | Card renderer: cover + identity + short why + Why / Find / More | [x] 2026-08-08 — `app/book_card.py` + `app/covers.py` + `send_photo`; tests `tests/test_m174_phase1_book_card.py` |
| M1.74.2 | Entry hooks: import success · resolve title · keyboard **My books** pick | [x] 2026-08-08 — `show/open [title]` + `Open card` after single add/import; **My books** pick → Phase 4 |
| M1.74.3 | Cover URLs via Open Library Covers API (ISBN / OLID); persist on `books`; graceful miss | [x] 2026-08-08 — `cover_url`/`cover_olid` migration + lazy persist on card open · **2026-08-17:** ingest vs reopen policy + English guard + placeholder (see checkpoint) |
| M1.74.4 | Dated note/event perspectives behind More → Notes (feeds **M1.7d**) | [x] 2026-08-09 — More → Notes timeline (current note + dated events) |
| M1.74.5 | Persistent keyboard + Add books capture hub | [x] 2026-08-08 — `app/moment_nav.py`; What next? / My books stub / Add books hub (two-step: Want|Read → Photo|Title|Paste; no Back/Cancel) |
| M1.74.6 | **My books** browse: chooser → compact list + shared chips → Open card. Cover pager reverted (chat spam). Library grid → **M1.75** | [x] 2026-08-09 — compact keyboard; chips one row; active sort re-tap no-ops; **Most Recs** label |
| M1.74.7 | Optional: Forgotten Why proactive → Open card | [ ] — skip for V1 unless pulled |
| M1.74.8 | **Will I like quality** — golden fit + non-fit via **reader state Phase 5** (`DecisionProfile`) | [ ] — routing/HITL ✅; golden after **M1.8** Phase 3 |
| M1.74.9 | **V1 surface package** — Memory · Will I like this / What I thought · Find · More; catalog teaser; Memory + chronological receipts; Who/Notes hidden | [x] 2026-08-10 |

**Depends on:** M1.91 · **M1.73b** ✅ · M1.69 ✅ · M1.73 ✅  

**Exit criteria:** User can open one book from the keyboard and see memory without scrolling chat archaeology; Add books discovers photo/title/paste without memorizing commands. **V1 spine** (M1.74.9): one clear Memory answer + Will I like + Find without button sprawl.

### My books (locked — option A)

Telegram has **no native library carousel**. **v1:** sectioned **Want** / **Read** title lists (inline buttons or numbered taps) → opens book card. Optional later: cover pager when cover density is high. Edit/remove only via card **More**.

### Implementation phases

| Phase | Scope | Gate |
|-------|-------|------|
| **0** | Product contract | [x] 2026-08-08 |
| **1** | Card renderer (caption + short why + Why/Find/More + OL cover URL + text fallback). No TG wiring yet | [x] 2026-08-08 — unit fixtures green |
| **2** | Persist cover keys (M1.74.3) + entry hooks / resolve title (`show …`, Open card CTA) | [x] 2026-08-08 |
| **3** | Persistent keyboard + Add books hub | [x] 2026-08-08 |
| **4** | My books Want/Read lists → open card | [x] 2026-08-08 |
| **5** | Wire Why/Find/More callbacks (Why → M1.73b; Find → M1.69; More menu incl. Whisper send) | [x] 2026-08-09 |
| **6** | Optional Forgotten Why | [ ] |
| **7** | Suite PP-E + live TG exit | [ ] |

**Phase 2 deliverables:** `app/book_card_access.py` · catalog `cover_url`/`cover_olid` · TG `show/open [title]` · `bc:open` · Open card after single want add / single paste-import. **My books** browse remains Phase 4.

**Phase 3 deliverables:** Persistent reply keyboard **What next?** · **My books** · **Add books**. Add books hub (two-step) → Want (TBR) | Already read → Photo / Title & author / Paste list (restart via **Add books**; no Back/Cancel). Destination drives title (`add` / `I finished`), paste section headers, and photo import target. What next? → decide utterance. My books → stub until Phase 4. **Closed 2026-08-08** (plus polling singleton lock).

**Phase 4 deliverables:** **My books** → chooser → one message with chips (**Newest** · **Most Recs** · **Search**) + compact title buttons + Prev/More → `bc:open` card. Humanized short-why on detail cards. Compact HTML list header (no full-width pad hacks). Re-tapping the active sort chip is a no-op (no duplicate message). Chrome buttons use Telegram `style=success` (green; `primary` was too close to default on Desktop); title rows stay default. Shared chips for both lists in v1. Cover-photo pager **reverted** (overwhelming/slow). **Closed 2026-08-09.**

**Phase 5 deliverables:** Card **Why it's here** → M1.73b via injected NL; **Find** → M1.69 acquisition links; **More** expands keyboard (Notes · Who · Discuss · Whisper · Why I'd like this on Want · Change status · Remove · Back). Notes = dated timeline (M1.74.4; deduped TBR/friend noise). Discuss opens free-form thread (not another Synthesis dump). Why I'd like this → justify_prior / reading-history case. Whisper seeds pending note → Choose friend. Status/remove with confirm. **Closed 2026-08-09.**

**Status follow-up:** Change status ships **Started reading · Finished · DNF · Back to TBR** (2026-11-12); confirmation on card only (no duplicate chat toast).

### Why I'd like this — quality bar (parked; high priority)

**Golden case (playtest film):** *Why do you think I'll like The Master and Margarita?* → ~2 paragraphs tying **finished reads** (e.g. Crime and Punishment psychological depth; Dracula multi-layer storytelling) to the pick’s substance — **not** Synthesis → About → Memory.

**Routing status (2026-08-10):** `justify_prior` path restored (NL + card button). Quality still below golden case — evaluate later with Preferred-fit anchors + prompt polish.

| Follow-up | Where | Notes |
|-----------|--------|--------|
| **Justify quality pass** — golden 2-¶ fit via **`DecisionProfile`** + contrast anchors | **M1.74.8** after [READER_STATE.md](./READER_STATE.md) Phase 5 | Do not re-spec finished-read weighting in prompts |
| **Honest non-fit** — profile conflict (e.g. page trajectory) | **M1.74.8** Phase 5 | Uses same state as What next? |
| Golden transcript + regression for Master and Margarita case | tests / `REGRESSION_CASES` | Capture film reply as reference |

**Parked from Phase 4 playtest (do not forget):**

| Follow-up | Where | Notes |
|-----------|--------|--------|
| **Job-split sort chips** — TBR = decide/backlog; Read = history insights | **M1.8.9** / **M1.71.6** | v1 ships one chip row for both |
| Genre / trope filter chips | **M1.7c.7** | Needs enrichment density |
| **Library Mini App** (cover grid, scroll, chips) | **M1.75** | After V1 loved + Chrome capture path; not required to validate thesis |

### M1.74.9 — V1 surface package *(next)*

**Build vs modify:** **Modify** card keyboard + action routing only. No new AI modes.

**Problem:** Phase 5 shipped a capable card, but Why / Who / Notes / Discuss / Will I like compete as peers — V1 demo feels noisy and quality polish has no single front door.

**Goal:** One composition users can learn in 10 seconds:

| Primary | Job |
|---------|-----|
| **Memory** | Why here + who + notes/date (merge Why/Who/Notes into one answer; receipts inside) |
| **Will I like this?** | Reading-history fit / honest non-fit (`justify_prior`) |
| **Find** | Acquisition links (M1.69) |
| **More** | Discuss · Whisper · Change status · Remove · (raw Who/Notes if still needed) |

**Jobs bar (unchanged for V1):** What next? · My books · Add books

| Sub | Item | Status |
|-----|------|--------|
| M1.74.9.1 | Card keyboard = Memory · Will I like this / What I thought · Find · More | [x] 2026-08-10 |
| M1.74.9.2 | Memory action → meaning-recovery + chronological receipts (incl. TBR-added) | [x] 2026-08-10 |
| M1.74.9.3 | Catalog teaser (genres → blurb → status); Who/Notes hidden from More | [x] 2026-08-10 |
| M1.74.9.4 | Tests + Find direct path; Memory/like via **book-id adapter** (NL agent path retired for those buttons 2026-08-12) | [x] 2026-08-10 · adapter 2026-08-12 |
| M1.74.9.5 | **Discuss vs Memory** — More → Discuss opens LLM Q&A thread (not Memory Synthesis template); user follow-ups (`Why does this fit me?`) must stay **discuss**, not why_saved sections; optional warm kickoff instead of template stub | [ ] playtest 2026-11-12 |

**Out of scope:** People filter (→ **M1.72**), What next quality (→ **M1.8**), justify quality (→ **M1.74.8**), Mini App, latency project.

**Exit:** Demo user never needs to choose between Why vs Who vs Notes to recover context.

---

## M1.75 — My books Mini App (library shelf)

**Build vs modify:** **Build** Telegram Mini App focused on **library browse** (not a full product rewrite). Chat keeps discuss / Why / Whisper / What next / Add books.

**When:** **After** V1 spine quality (M1.74.9 → **M1.8** → M1.74.8) and preferably after **Chrome** capture proves distribution value. Mini App is **nicer browse**, not a new product job — do not block V1 validation on it.

**Problem:** Cover-rich shelf browse in chat is slow and spammy. Users need a real library surface that still opens the same book object (card actions / memory).

**Goal:** From **My books** → open Mini App shelf for Want or Read with covers + sorts; tap book → detail that reuses M1.74 actions (Why / Find / More / Whisper) via bot callbacks or in-app panels.

| Sub | Item | Status |
|-----|------|--------|
| M1.75.0 | Product contract: chat vs Mini App boundary (browse in app; conversation in chat) | [ ] |
| M1.75.1 | Telegram WebApp scaffold + auth (initData → `tg:` user) | [ ] |
| M1.75.2 | Shelf API: Want / Read lists, covers, Newest / Most Rec. / Search | [ ] |
| M1.75.3 | Cover grid UI + pagination / infinite scroll | [ ] |
| M1.75.4 | Book detail in Mini App → Why / Find / More / Whisper handoff to bot | [ ] |
| M1.75.5 | Deep link from **My books** keyboard + empty states | [ ] |
| M1.75.6 | Job-split chips when M1.8 / M1.71 ready | [ ] |

**Depends on:** M1.74 card + list APIs · covers (M1.74.3) · preferably after Phase 5 Why/Find/More wired  

**Out of scope for M1.75:** Rebuilding capture, discuss, or What next inside the Mini App (keep chat). Full web dashboard → related to **M1.93** but capture-first.

**Effort (order of magnitude):** shelf-only Mini App ~1.5–3 weeks; not a months-long “full Telegram app.”

**Exit criteria:**

- [ ] Opening My books → Want/Read feels like a library, not a chat dump
- [ ] Tap book reaches same memory actions as the Telegram card
- [ ] Chat remains the home for discuss / decide / whisper send

---

## M1.72 — Friend & source recall

**Build vs modify:** **Modify** friend-memory / whisper queries + **My books** filter UI; light **Build** for `source_label` filters once M1.91 lands.

**Problem:** Surveys exploded on “remember people” — not social feed. Whisper exists; list/query UX is incomplete.

**Preferred UX (locked 2026-08-10):** Filter **inside My books** (edit list in place) — not a long chat essay of titles. Chat NL (“everything Simon recommended”) remains a power-user path.

**Goal:**

- Everything Peter recommended
- Everything I saved from Lex / BookTok / that podcast
- **Books many people/sources recommended to me** (“what is everyone recommending?”) — count distinct `source_person` / labels per title
- (Later) friend trust % → post-beta

| Sub | Item | Status |
|-----|------|--------|
| M1.72.1 | Harden “what did [friend] recommend?” routing + empty states | [ ] |
| M1.72.2 | Source-label queries (BookTok, Lex, podcast) — person may be null | [ ] |
| M1.72.3 | Multi-source popularity: titles with ≥2 distinct recommenders/labels | [ ] |
| M1.72.4 | Optional: chain display when A→B→you exists | [ ] |
| M1.72.5 | Friend trust % / alignment | **Deferred post-beta** |
| M1.72.6 | **My books “Most recommended” depth** — distinct people/labels in sort + chip copy (v1 chip only counts friend rows) | [ ] |
| M1.72.7 | **My books people filter** — tap **Most Recs** (or a **People** chip) → in-place submenu of top names (+ optional Search name) → filtered title list → Open card. Does **not** change per-book **Memory** | [ ] |

**Difficulty note (M1.72.7):** Medium. Data already exists (`friend_recommendations`). Top-N name chips + edit-message filter is doable in chat. Full “search any name” needs ForceReply / text capture and gets cramped — ship top names first; rich people UI is happier in **M1.75** later. **Do not cram into M1.74.9.**

**Depends on:** M1.696 ✅ · M1.91 append-only provenance · My books list (M1.74.6) ✅  

**Out of scope:** Follow graph, public profiles, feed, trust %. Does not redefine card **Memory** (that stays one-book who+why+notes).

---

## M1.71 — Reading sessions + finish reflection

**Authoritative date/session plan:** [READING_SESSIONS.md](./READING_SESSIONS.md) — **ingest + honest `finished_at` before trusting reader-state decay**; Phase 4 exclude-in-progress can ship earlier.

**Build vs modify:** **Modify** `log_read` / list status / events. Distinct from M1.91 `captured_at` (when saved).

**Problem:** Closing a book and forgetting kills future WHY / Read Next quality. Users also need **started / currently reading / finished** so we stop pushing a book they’re already mid-read, and can later attach mid-read memories.

**User moments:** “I finished X” · “I started X” · (later) “I loved this quote while reading”

### Locked product decision — journey notes stay intact (2026-08-04)

Surveys prioritized **reflective reading memory**. Do **not** collapse stages by copying `want_note` → `read_note` and dropping the want note.

| Stage | What we keep | Query example |
|-------|----------------|---------------|
| **Pre-read / want** | Why I saved it (`want_note` + capture events) | “What did I expect before I read X?” |
| **During** | While-reading quotes/thoughts (Phase 2) | “What did I note while reading X?” |
| **Post** | Finish reflection (`read_note` / finish event) | “What stood out after I finished X?” |

Status may move (want → currently reading → read), but **each stage’s notes remain queryable forever** (list fields and/or append-only `reading_events`). Book detail / M1.73 must be able to show the full arc — not a single overwritten blob.

**Anti-pattern (today’s shortcut — retire in M1.71):** `promote_want_row_to_read` copying `want_note` into `read_note` then deleting the want row’s memory.

### Phase 1 — Beta (do after M1.91 / with M1.8)

| Sub | Item | Status |
|-----|------|--------|
| M1.71.0 | **Preserve journey notes:** status transitions must not destroy pre-read / during / post notes; dual-write events; stop want→read note overwrite as the permanent model | [ ] |
| M1.71.1 | After finish: always prompt “What stood out?” → **post** `read_note` + event (does not erase want/during) | [ ] |
| M1.71.2 | `started_at` / **currently reading** — events + chat + card Change status + caption chip | [x] 2026-11-12 |
| M1.71.3 | `finished_at` from ingest + chat; defaults documented; **ingest playtest** | [ ] **next** after M1.74.8 |
| M1.71.4 | **Read Next excludes** currently-reading titles | [x] → **M1.8.6** + `fetch_backlog_candidates` |
| M1.71.5 | Voice capture of reflection | **Deferred** (same field later) |
| M1.71.6 | **My books Read-list chips (job-split):** newest finished · rating · insight sorts once finish/rating density exists (shared v1 chips in M1.74.6) | [ ] |

**Exit Phase 1:** Finish without a note is the exception; started books leave the “what should I read?” pool; reflections feed WHY / Read Next; **pre-read notes still retrievable after finish**.

### Phase 2 — While-reading memories *(later — align with memory OS, not M1.91)*

Mid-read capture: favorite quotes, ideas, thoughts, events tied to a **currently reading** book.

| Sub | Item | Status |
|-----|------|--------|
| M1.71.W1 | Event type or note stream: `while_reading` / quote / thought | [ ] |
| M1.71.W2 | Chat: “note on [title I’m reading]: …” | [ ] |
| M1.71.W3 | Surface in WHY / refresh-me / book detail **alongside** want + post notes | [ ] |

**Trigger:** After Phase 1 sessions work and users actually mark “started.” Do **not** block M1.91 or beta WHY loop.

**Out of scope (all of M1.71):** Streaks, gamification, review network, Year in Review.

**Depends on:** Notes schema ✅ · feeds M1.73 / **M1.8** ([READER_STATE.md](./READER_STATE.md) trajectory layer) / M1.74  

**Reader state cross-ref:** **M1.71.2–M1.71.4** (`started_at`, currently reading, exclude from Read Next) = reader state **Phase 4** + **M1.8.6**. Finish reflection (**M1.71.1**) still writes post notes that feed snapshots — do not rebuild ranking logic in M1.71.

---

## M1.8 — Read Next + reader state (“because…” / Job 2)

**Authoritative implementation plan:** [READER_STATE.md](./READER_STATE.md) (Phases 0–7). This section is the **milestone index** only — do not duplicate ranking/cache/page-trajectory detail here.

**Build vs modify:** **Modify** backlog recommend: **cached `ReaderState` → rank TBR → top‑k → LLM explain** (not “first 15 wants + LLM picks”).

**Problem:** Job 2 needs a **decision from the saved shelf** grounded in **trajectory** (recency, page sequence, notes), not catalog discovery (**PP19**).

**Goal:** What next? returns 3 ranked saves; each blurb cites **want_note / friend / read contrast**; intro never invents mood on the pinned button.

| Sub | Item | Status |
|-----|------|--------|
| M1.8.0 | **Reader state + TBR ranker** — `reader_state_v1` cache, invalidation, `rank_backlog_candidates` (see reader state Phases 1–2) | [x] 2026-11-12 |
| M1.8.1 | Framing: Read Next (not “generate recommendations”) + pick-count footer | [x] Phase 3 |
| M1.8.2 | Prompt + post-check: backlog blurbs cite evidence; per-pick contrast; no duplicate anchors | [x] Phase 3 |
| M1.8.3 | **DecisionProfile** — default persona + explicit mood override (incl. page / “short” asks); warm pinned intro via `synthesize_backlog_taste_clause` (genres/trajectory, not author list) | [~] intro shipped 2026-11-12 |
| M1.8.4 | Surprise-me: strong want_note + old `added_at` (rank tie-breaker) | [ ] Phase 2 |
| M1.8.5 | Multi-source wants (“Ryan + Anna”) rank boost when M1.91 data exists | [ ] Phase 2 |
| M1.8.6 | Exclude currently-reading from pool → **M1.71.4** (reader state Phase 4) | [x] 2026-11-12 |
| M1.8.7 | Regression: golden because… / page-palate / forgotten want (`TW-REG-12x`) | [ ] Phase 3 |
| M1.8.8 | What next? → **M1.74 book card** per pick (presentation; after ranker stable) | [ ] |
| M1.8.9 | My books TBR chips (mood · surprise · sitting longest) — job-split with **M1.71.6** | [ ] |

**Out of scope:** New hybrid retrieve (catalog alignment = reader state **Phase 6**); taste pillars (M2); Markov / ML ranker.

**Depends on:** M1.7a ✅ · M1.91 ✅ · **M1.71.2 / M1.71.4** ✅ for in-progress capture + exclude. **Honest `finished_at` on bulk ingest** → **M1.71.3** (decay layer; not blocking What next? rank).

**Exit criteria (M1.8 backlog — Phases 1–4 ✅; polish remains):**

- [x] Cached state rebuilds on read/want writes; What next? uses `get_reader_state` cache
- [x] TBR rank uses full want list (capped), not list-order slice
- [x] Page trajectory + in-progress exclude covered by tests (`test_reader_state`, `test_reading_sessions`)
- [x] Backlog post-checks + contrast anchors (Phase 3)
- [ ] **M1.8.7** TW-REG-12x golden playbooks on demo user
- [ ] Trajectory decay treated as production-trustworthy only after **M1.71.3** ingest playtest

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
| M1.7c.1b | **Custom-miss UX** — when title ingest does not hit catalog confidence, tell the user we saved a provisional entry and will match/enrich in the background; optional notify once relinked (covers “Scymore Row”-style typos vs silent fake success) | [ ] |
| M1.7c.2 | OL search + confidence gate | [ ] |
| M1.7c.3 | Enrich blurb / subjects | [ ] |
| M1.7c.3b | Cover URL via Open Library Covers API (store URL / OLID / ISBN key — not image blobs; `?default=false` for misses) | [x] 2026-08-08 — shipped with **M1.74.3** |
| M1.7c.3c | **Catalog cover sweep** — batch pass over `books_ol` (and shelf customs after relink) to fill missing `cover_url` / `cover_olid` via OL search with English + title guards; report coverage %; idempotent; never overwrite a reachable cover | [ ] |
| M1.7c.4 | Relink list `book_id` | [ ] |
| M1.7c.5–6 | Idempotent + tests | [ ] |
| M1.7c.7 | **My books genre/trope filter chips** — only after subjects/enrichment are dense enough to be useful | [ ] |

**Trigger:** ↑ Priority once V1 spine is in flight — customs without blurbs weaken Will I like / What next / covers. **Parallel OK** with M1.8/M1.71; do not block packaging. Cover URL path already partial via **M1.74.3**.

---

## Later milestones (post-V1 surfaces — specs retained)

Pull **M1.7c** and **M1.94** earlier per priority table (after V1 decide loop / thin capture API). Do not pull Mini App / dashboard / nudges until Telegram V1 is loved.

### M1.94 — Chrome extension *(before Mini App — desktop capture)*

One-click Save from page → capture API. **Higher product value than Mini App** once Telegram core works: reaches desktop browsing Telegram cannot. Needs thin **M1.93.7** capture API (full web UI optional).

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

**Product intent (survey-aligned):** memory compounds over years — re-reads, nostalgia, new takes. Events are append-only with timestamps; this milestone makes **dated perspectives** visible (not only the latest merged `read_note` / `want_note`).

| Sub | Item | Status |
|-----|------|--------|
| M1.7d.1 | Chronological timeline | [ ] |
| M1.7d.2 | Search notes + friend reasons + events | [ ] |
| M1.7d.3 | Memory card format | [ ] |
| M1.7d.4 | Chat and/or dashboard tab | [ ] |
| M1.7d.5 | Per-book multi-note / perspective history (“what I thought then vs now”) | [ ] |

**Depends on:** M1.73 first; M1.7a ✅ · M1.696 · prefer **M1.74.4** for TG surface  

### M2.6 — Automatic insights / nudges

Weekly memory-grounded nudges; `/quiet`; cite real data only. **Only when** capture is weekly **and** WHY works.

| Sub | Item | Status |
|-----|------|--------|
| M2.6.1 | Stale backlog nudge with `want_note` | [ ] |
| M2.6.2 | Friend rec nudge | [ ] |
| M2.6.3 | Pattern insight | [ ] |
| M2.6.4 | Cap 1/week; `/quiet` | [ ] |
| M2.6.5 | **Unread whisper inbox nudge** — if whispers sit unopened ~1–2 weeks, send a light proactive ping pointing at the pinned inbox / Open list (not a full card dump). Design with other proactive features in this milestone; do **not** ship ad-hoc. | [ ] |

**Parked from chat UX (2026-08-11):** weekly/biweekly “you still have whispers waiting” belongs here with `/quiet` + send caps — not in the inbox pin slice.

### M1.696 — Whisper recipient inbox (chat) ✅

Pinned launcher + short delivery ping → durable unread list (friend note + Add / Skip). Warm delivery no longer dumps the full redeem card into chat.

| Sub | Item | Status |
|-----|------|--------|
| M1.696.inbox.1 | Short ping (“X whispered a new title! Tap to open.”) | [x] |
| M1.696.inbox.2 | Pinned “N whispers waiting” + Open | [x] |
| M1.696.inbox.3 | Durable unread list (note + Add / Skip) | [x] |
| M1.696.inbox.4 | Pin count updates on deliver / Add / Skip | [x] |
| M1.696.inbox.5 | Sticky pin self-heal on any inbound update (unpin/delete → restore while unread remain) | [x] |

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

### ▶ Session checkpoint — **2026-08-17** (pause — switch projects; resume here)

**Branch / tree:** working tree has **uncommitted** title-add + cover + capture fixes (see § Files touched). Commit when ready before long break.

**Run bot locally**

```bash
source tomewhisperer/bin/activate
python scripts/run_telegram_polling.py
```

**Demo user:** `tg:5988752925` · DB: `data/tomewhisperer.db` · catalog: `CATALOG_SOURCE=openlibrary`

---

#### What shipped this session (2026-08-15 → 2026-08-17)

| Area | Status | Key files |
|------|--------|-----------|
| Title-add: one “Saved… + note?” message; `skip` → card only (no second confirm) | ✅ | `pending_title_note.py`, `telegram_handlers.py` |
| Defer book card until after note→finished Yes/No | ✅ | `pending_title_note.py`, `telegram_handlers.py` |
| Don’t ask again after No on note-mention | ✅ | `note_mentioned_reads.py` |
| Callback taps logged to `interactions` (`[callback] …`) | ✅ | `telegram_handlers.py` |
| Clean `Title by Author` in entities | ✅ | `ingest_title.py`, `intake.py`, `action_runner.py` |
| Biloxi cover + genre teaser fix | ✅ | DB + `book_card.py` |
| Broker English cover (ISBN guard) | ✅ | `covers.py`, `book_card_access.py`, DB |
| **Cover policy:** ingest may call OL + progress ping; My books uses stored URL only | ✅ | `book_card_access.py` |
| No-cover placeholder on text card | ✅ | `book_card.py` |
| Stale `pending_title_note` must not steal next title capture | ✅ | `telegram_handlers.py` |
| “Im in between Anathem” during title capture → rejected, not custom want | ✅ | `telegram_handlers.py`, `intake.py`, `moment_nav.py` |
| Partner / Whistler / Broker / Sycamore Row English `cover_url` in DB | ✅ | `books_ol` ids 419, 1813, 1015, 3793 |
| Removed bad customs: `Im in between Anathem`, `Scymore Row` | ✅ | `want_list_custom` |

**Automated tests (run before continuing):**

```bash
pytest tests/test_pending_title_note.py tests/test_m174_phase1_book_card.py \
  tests/test_covers_matching.py tests/test_m174_phase2_entry.py \
  tests/test_note_mentioned_reads.py -q
```

**Manual smoke (5 min after restart):** see [tests/POST_PLAYTEST_REGRESSION.md](../tests/POST_PLAYTEST_REGRESSION.md) § Manual Suite PP-E.

---

#### Cover system (how it works — read before debugging)

| When | Behavior |
|------|----------|
| **Add books → title → skip/card** | May call Open Library (`ensure_catalog_cover`), show *Looking for the right match in our catalog…* if slow (~1.5s+), persist `cover_url` on `books_ol` when found |
| **My books → open card** | Uses **stored** `cover_url` only — **no** OL call, **no** progress message |
| **No stored / bad cover** | Text card with placeholder: `[Title by Author — cover image]` |
| **Batch backfill** | **M1.7c.3c** catalog cover sweep (not built yet) |

Covers are **URLs in SQLite** (`books_ol.cover_url`), not hosted image blobs.

---

#### Known gaps (do not forget)

| Gap | Where to fix |
|-----|----------------|
| What next? **rank + because** (not first-15 TBR) | **M1.8** — [READER_STATE.md](./READER_STATE.md) |
| Will I like **golden 2-¶ fit** + honest non-fit | **M1.74.8** — reader state Phase 5 / `REGRESSION_CASES` |
| Simon whisper missing from Angels **Receipts** | Memory/receipts — `friend_recommendations` → `reading_events` timeline |
| Typo / off-catalog title silent success (`Scymore Row`) | **M1.7c.1b** custom-miss UX (provisional save + notify when matched) |
| Catalog cover sweep for all `books_ol` | **M1.7c.3c** |

---

#### ▶ Direct next step — **M1.8 reader state** (What next?)

**Plan:** [READER_STATE.md](./READER_STATE.md)

1. **Phase 1** — `app/reader_state.py` + `profile_json.reader_state_v1` + cache invalidation + `tests/test_reader_state.py`
2. **Phase 2** — rank full TBR → top‑k → wire `_run_backlog_recommend`
3. **Phase 3** — backlog copy/footer/regression (stabilization What next? gate)

**Then:** **M1.74.8** Phase 5 (Will I like + state) → **M1.71** sessions → **M1.72** → latency → **M1.7c** (parallel OK) → CSV/URL → **Chrome** → Mini App later.

**M1.74.8 routing/HITL/cover polish:** ✅ — golden fit waits on state (no duplicate work in prompts).

**Do not start next:** Mini App-as-blocker, WhatsApp, weekly insights, dashboard-as-home, Supabase, life-stage Synthesis without capture.

**Keep green:** `python scripts/verify_photo_ingest_gold.py --locked` on any `app/photo_*.py` change.

---

#### Files touched (2026-08-15 → 2026-08-17)

```
app/telegram_handlers.py      # silent title-add, callback logging, capture routing, card send
app/pending_title_note.py     # collapsed prompt, deferred card
app/note_mentioned_reads.py   # don't ask again, declined ids
app/ingest_title.py           # sanitize Title by Author
app/intake.py                 # entity clean, discuss-not-want guard
app/action_runner.py          # entity clean on add_want
app/moment_nav.py             # Im in between guard
app/book_card.py              # placeholder, send fallback
app/book_card_access.py       # enrich_cover vs reopen policy
app/covers.py                 # English ISBN guard, OL timeouts
app/openlibrary_client.py     # ol_get attempts param
docs/POST_PLAYTEST_ROADMAP.md
tests/test_pending_title_note.py, test_covers_matching.py, test_m174_phase*.py, …
```

---

### ▶ Session checkpoint — **2026-11-11** (M1.8 reader state)

**Shipped:** M1.9 · M1.91 · M1.73 · M1.91b · M1.73b · **M1.74** · **M1.74.9** · **M1.74.8 routing/HITL/polish** · WS-A–E stabilization fixes (Telegram spine).

**▶ Implement next:** [READER_STATE.md](./READER_STATE.md) **Phase 1** (state snapshot + cache).

| Area | Status |
|------|--------|
| V1 card + jobs bar routing | ✅ |
| Will I like **routing** / HITL / title-add | ✅ |
| Will I like **golden fit** | ⬜ after reader state Phase 5 (**M1.74.8**) |
| What next? **reader state + rank TBR** | ⬜ **M1.8** Phases 1–3 |

**Order (PP20 — updated)**

1. ~~M1.74.9~~ ✅  
2. **M1.8** ← **active** — reader state Phases 1–3  
3. **M1.74.8** — golden + non-fit (consumes state)  
4. **M1.71** → **M1.72** → latency → **M1.7c** → CSV/URL → **Chrome** → Mini App  

**Do not start next:** Mini App-as-blocker, WhatsApp, weekly insights, dashboard-as-home, catalog golden-query polish, Supabase, life-stage Synthesis without capture.

**Keep green:** `python scripts/verify_photo_ingest_gold.py --locked` on any `app/photo_*.py` change.

**Live demo QA (after restart):** My books → Partner / Whistler / Broker (covers); Add books → Title → `Im in between Anathem` → must **not** save as want.

---

## Handoff for new chat

> **Where we are (2026-11-11):** **M1.74.9 ✅**. **M1.74.8** routing/HITL ✅. **▶ M1.8** — implement [READER_STATE.md](./READER_STATE.md) Phase **1** (cached snapshot + invalidation).
>
> **Resume doc:** § **Session checkpoint — 2026-11-11** below · Plan: [READER_STATE.md](./READER_STATE.md)
>
> **Then:** M1.8 P2–P3 → **M1.74.8** (state Phase 5) → M1.71 → M1.72 → latency → M1.7c → Chrome.
>
> **Parked:** **M1.91c** · **M1.73c** · Forgotten Why (M1.74.7) · Mini App until V1 loved.
>
> **You are here:** **M1.8 Phase 1 — `reader_state_v1`**
>
> **Stack rule:** SQLite + Ollama stay.

Speak **English** in all user-facing docs and bot copy.
