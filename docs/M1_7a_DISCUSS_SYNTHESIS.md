# M1.7a Phase 5.1 — Discuss synthesis (conversation quality)

**Status:** Phase **A ✅** + **B ✅** + **C ✅** (Telegram smoke signed off 2026-07-14). **Next:** commit/push Phase C → shelf ingest/enrich → **M1.7 video playtest** → **A.5** (post-playtest).

**Last updated:** 2026-07-14 — Phase C signed off + recommend blurb polish (synthesized paragraphs, English-only, Phase C fit anchors on catalog/backlog recs)

**Related:** [M1_7a_MEMORY_FIRST.md](./M1_7a_MEMORY_FIRST.md) · [M1_696_WHISPER.md](./M1_696_WHISPER.md) · [M1_7_DEMO_SCRIPT.md](./M1_7_DEMO_SCRIPT.md) · [tests/REGRESSION_CASES.md](../tests/REGRESSION_CASES.md) **Suite 10**

**Prerequisite:** M1.696 Phase **4.2 ✅** (friend memory + list footers) on branch `m696-whisper-phases-1-2`.

---

## Session checkpoint — 2026-07-14 (Phase B ✅ signed off)

**Branch:** `m696-whisper-phases-1-2`

| Work | Status |
|------|--------|
| Phase **4.2** friend memory + list footers | ✅ pushed `a85fc3d` |
| Phase **A + A+** unified evidence + justify/TBR routing | ✅ `1c6b2df` |
| Phase **B** prompt rebalance + sub-modes + playtest polish | ✅ **signed off** — commit/push this session |

**Playtest account:** `tg:5988752925` · Runtime: `python scripts/run_telegram_polling.py` · `@TomeWhispererBot`

**Phase B close gate (passed):** why-saved + catalog; no-catalog note-only; tell-me-more vs why-should-I-read differ; ordinal discuss no false finished-reads (Martian); Simon friend-rec deterministic list; compare still routes.

**Phase C close gate (passed):** Preferred fit anchors + soft Martian-cite guards; C1–C5 Telegram smoke cleared; catalog/backlog rec blurbs use synthesized paragraphs with per-pick anchors (not identical Why We Sleep boilerplate).

**Known leftover (do not block playtest — fix in A.5 / M1.7c):**
- Occasional noted-read bias / silent finishes under-represented → **A.5**
- Custom wants still thin until shelf ingest + list→catalog linking
- Optional “save for later” UX (survey) — not a playtest blocker

**Roadmap:**

```
A ✅ → B ✅ → C ✅ → M1.7 playtest → A.5 (post-playtest)
```

**Next:** Commit/push Phase C, run `ingest_shelf_ol.py --all`, then M1.7 video playtest. Do **not** implement A.5 before playtest.

**Key files (Phase B):**

| File | What changed |
|------|----------------|
| `app/prompts.py` | Sub-mode addenda (why-saved / synthesis / why-should-read / dnf / pick / justify); no-hedge no-catalog rules |
| `app/discuss_utils.py` | `DiscussSubmode`, `classify_discuss_submode()` |
| `app/llm.py` | `discuss_submode` wiring + inline hints |
| `app/action_runner.py` | Submode pass-through; deterministic `friend_rec_query` reply |
| `app/memory_retrieve.py` | Friend-rec list formatter; dual-table book lookup; name match polish |
| `app/observability.py` | Guard: cite unlogged title as finished read |
| `app/whisper_redeem.py` | Denormalize title/author on `friend_recommendations` |
| `tests/test_discuss_synthesis.py` | Submode + prompt routing + guards |

**Automated gate:**

```bash
pytest tests/test_discuss_synthesis.py tests/test_memory_discuss.py tests/test_memory_query_routing.py tests/test_whisper_memory.py -q
```

*(Run inside the project env that has a working numpy — system Python 3.12 on this Mac may fail with arch mismatch.)*

---

## Why this milestone exists

User interviews (n≈11) and playtesting show the product **stores** rich memory (notes, read history, friend whispers, catalog blurbs) but **discuss routes do not consistently synthesize it**. Replies can feel note-repetitive or catalog-thin — not the “AI that knows my whole library” magic respondents described.

**Goal:** Every discuss/justify answer feels like:

> *This is for you because of what you've read and saved — here's the book's substance too.*

Notes are **evidence**, not the whole answer. Catalog and read patterns **enrich** the reply.

---

## Completed foundation (do not re-build)

| Milestone | Status | What shipped |
|-----------|--------|--------------|
| M1.7a Phases 1–3 | ✅ | Backlog-first rec, `reading_events`, memory discuss, compare, DNF reflection |
| M1.696 Phases 1–4.1 | ✅ | Whisper route, delivery, recipient redeem + TBR |
| **M1.696 Phase 4.2** | ✅ | `friend_recommendations` on redeem; “What did [name] recommend?”; friend note attribution; list **Actions / Browse Memory** footers; routing hardening |

---

## Phase A — Unified evidence in discuss (~1–1.5 sessions) ✅

**Problem (solved):** `_discuss_books_prompt` passed read list as **titles only**. Backlog session picks could be **note-only** when catalog blurb exists.

| Step | Task | File(s) | Status |
|------|------|---------|--------|
| A.1 | `build_read_context_*_for_discuss` — note, rating, catalog blurb | `app/memory_retrieve.py` | ✅ |
| A.2 | Wire rich read section into discuss prompts | `app/llm.py`, `app/action_runner.py` | ✅ |
| A.3 | `list_row_to_discuss_book` / backlog picks — `memory + Catalog:` | `discuss_utils.py`, `find_book_context.py` | ✅ |
| A.4 | Payload size caps | same | ✅ |
| A+ | Justify routing, TBR guard, catalog discovery phrases, `justify_prior` | `discuss_utils`, `list_utils`, `prompts`, `observability` | ✅ |

**Playtest signed off** 2026-07-13 (R1b/R2b/R3b): Steppenwolf→Siddhartha fit, PHM justify, “not in my backlog” → catalog.

**Known gap (→ Phase A.5, post-playtest):** Selection still favors **noted** reads; silent finishes under-represented; C&P / TBR-as-read reduced but not eliminated by prompts alone.

---

## Phase A.5 — Tiered read evidence ranking (~0.5–1 session) ← **post-playtest**

> **Deferred until after M1.7 playtest.** Ship C + get external eyes first; implement A.5 from playtest feedback.

See full tier/scoring design below (unchanged). **Do not implement before playtest.**

### Playtest vs post-playtest

| Gate | Need A.5 first? |
|------|-----------------|
| Phase B / C smoke | **No** |
| M1.7 playtest | **No** — playtest on A + B + C + current heuristics |
| Production-quality “whole library” read-fit | **Yes** — after playtest |

### Evidence tiers

| Tier | Who | Role in justify | Prompt label |
|------|-----|-----------------|--------------|
| **A** | Read + `read_note` and/or `rating` | Highest weight | `Read note:` / `Rating:` |
| **B** | Read + catalog metadata, no note | Medium | `Catalog:` |
| **C** | Read only — custom/off-catalog | Low — max 1 slot | Title + author |
| **Exclude** | Want/TBR, DNF/incomplete | Never as finished evidence | TBR guard only |

### Scoring model (justify / fit discuss)

```
score(read, pick) =
    W_A × token_overlap(read_note, pick_text)
  + W_B × token_overlap(catalog_blurb + genres, pick_text)
  + W_C × token_overlap(title + author, pick_text)
  + W_R × normalize(rating)
```

Suggested weights: `W_A=1.0`, `W_B=0.6`, `W_C=0.2`, `W_R=0.1`.

| Step | Task | File(s) |
|------|------|---------|
| A.5.1 | `classify_read_evidence_tier` → A/B/C | `memory_retrieve.py` |
| A.5.2 | Refactor `pick_read_evidence_rows` → tier-weighted scoring | `memory_retrieve.py` |
| A.5.3 | Apply to non-justify discuss (replace `_spread_read_sample`) | `memory_retrieve.py` |
| A.5.4 | Prompt header: Tier A vs B labels | `memory_retrieve.py`, `prompts.py` |
| A.5.5 | Unit tests | `tests/test_discuss_synthesis.py` |

---

## Phase B — Prompt rebalance (~0.5 session) ✅

**Problem (solved):** Old `MEMORY_DISCUSS_ADDENDUM` said “Use ONLY saved notes…” — catalog under-used.

| Step | Task | File(s) | Status |
|------|------|---------|--------|
| B.1 | Split addenda: **why-saved** vs **synthesis** vs **dnf** vs **pick_synthesis** | `app/prompts.py` | ✅ |
| B.2 | `classify_discuss_submode()` + wire through discuss APIs | `discuss_utils`, `llm`, `action_runner` | ✅ |
| B.3 | `LAST_REC_SYNTHESIS` on ordinals; `JUSTIFY_PRIOR` remains for read-history justify | `prompts.py` | ✅ |

**Sub-modes:**

| Submode | Triggers | Prompt behavior |
|---------|----------|-----------------|
| `why_saved` | “why did I save/add/keep/put…” | Note/friend anchor + catalog (≥3 sentences) |
| `memory_synthesis` | tell me more (default memory depth) | Catalog-led substance + note (≥4) |
| `why_should_read` | “why should I read…” | Decide-now pitch; distinct from tell-me-more |
| `dnf_reflect` | why did I start/stop/quit… | Reflective; no sales pitch |
| `pick_synthesis` | all `last_rec` | Pick description first + 1–2 reads |
| *(none / justify_prior intent)* | “given my previous reads, why #N?” | `JUSTIFY_PRIOR_ADDENDUM` |

**Tests:** Submode + prompt routing (`tests/test_discuss_synthesis.py`); unlogged-read guard; friend-rec list formatter.

**Telegram sign-off (2026-07-14):** Close-B gate passed (catalog why-saved, no-catalog honesty, B4≠B5, Martian false-cite fixed, Simon list, compare). ✅

**Exit:** Memory Q&A and friend whispers synthesize; “why did I save” note-anchored; friend-rec lists titles. ✅

---

## Phase C — Cross-book reasoning (~1 session) ✅

**User value:** Make “why would I like this?” feel like a confidant who connects **specific books you’ve finished** to the pick — with accurate theme/tone links, not stretched analogies (Demon Copperhead ≠ PHM problem-solving).

| Step | Task | File(s) | Status |
|------|------|---------|--------|
| C.1 | `CROSS_BOOK_FIT_RULES` on justify / pick / why-should / compare — concrete traits only; skip weak cites | `app/prompts.py`, `app/llm.py` | ✅ |
| C.2 | `pick_read_contrast_titles` + Preferred fit anchors section; thematic read selection for justify/last_rec/memory | `app/memory_retrieve.py` | ✅ |
| C.3 | Goldens + verify script | `research/scenarios/discuss_synthesis_gold.json`, `scripts/verify_discuss_synthesis.py` | ✅ |

**Verify:**

```bash
pytest tests/test_discuss_synthesis.py -q
python scripts/verify_discuss_synthesis.py
```

**Telegram smoke (sign-off before playtest):**

| # | Setup | Message | Pass if |
|---|--------|---------|---------|
| C1 | After catalog/backlog 3-pick rec | `Why do you think I'll like #1?` | Exact pick; cite ≤2 Preferred anchors with concrete trait — or skip if weak |
| C2 | Same | `Given my previous read books why do you think I'll like #3?` | Justify one pick; no Demon↔PHM-style stretch; prefer tech/problem-solving notes when relevant |
| C3 | Want titles with notes | `Compare East of Eden to Material World` | Side-by-side synthesis |
| C4 | PHM on want | `Why should I read Project Hail Mary?` | Decide-now; optional strong anchor only |
| C5 | Regression | `What did Simon recommend?` | Still deterministic numbered list |

**Exit:** Justify/compare use defensible library links. ✅ code + Telegram smoke C1–C5 cleared (incl. soft “Martian energy” false-cite guard).

### Phase C+ — Recommend blurb polish (same milestone, pre-playtest)

Survey + Telegram feedback: magic is a clear synthesized “why”, not sectioned blurbs or repeated read anchors.

| Step | Task | File(s) | Status |
|------|------|---------|--------|
| C+.1 | Synthesized single-paragraph blurbs (no Why/About headers) for catalog + backlog | `prompts.py`, `recommend_notes.py`, `formatting.py` | ✅ |
| C+.2 | English-only copy; prefer `llm_pitch_snippet` over mis-tagged FR/ES OL blurbs | `catalog_pitches.py`, `llm.py`, `CHAT_VOICE` | ✅ |
| C+.3 | Per-pick Preferred fit anchors on catalog explain/fallback (Phase C in rec path) | `memory_retrieve.fetch_read_fit_rows`, `recommend_notes`, `llm.py` | ✅ |
| C+.4 | Ban capability-doubt intros (“tough to decide”); Telegram HTML for `*Title*` | `recommend_notes`, `action_runner`, `formatting` | ✅ |
| C+.5 | `outside of my backlog` → catalog (optional “of”) | `memory_retrieve.looks_like_explicit_catalog_request` | ✅ |

**Regression:** Suite **11** + TW-REG-152+ in `tests/REGRESSION_CASES.md`.

---

## Implementation order

```
Branch: m696-whisper-phases-1-2 (continue; no new branch required)

Session 1 → Phase A ✅ + A+ ✅ (1c6b2df)
Session 2 → Phase B ✅ signed off 2026-07-14 (afae5ec)
Session 3 → Phase C ✅ + C+ blurb polish — commit/push, then
Session 4 → Shelf ingest/enrich (playtest account) → M1.7 video playtest
Session 5 → Phase A.5 (tiered read ranking — informed by playtest)
```

**Playtest runs without A.5.** Document known gaps (noted-read bias, silent reads) in playtest brief.

---

## Test gate (sign-off)

| Gate | Command / action | Pass |
|------|------------------|------|
| Unit | `pytest tests/test_discuss_synthesis.py tests/test_memory_discuss.py tests/test_memory_query_routing.py tests/test_whisper_memory.py tests/test_recommend_notes.py tests/test_observability.py -q` | Green |
| Goldens | `python scripts/verify_discuss_synthesis.py` | Green |
| Regression | **Suite 10** (whisper) + **Suite 11** (Phase A/B/C) in `REGRESSION_CASES.md` | All steps pass |
| Demo script | [M1_7_DEMO_SCRIPT.md](./M1_7_DEMO_SCRIPT.md) Acts 4–5, 9.2 | No misroute to rec/list |
| Quality rubric | 3 utterances scored 1–5 | ≥4 on personal fit, catalog depth, synthesis |

**Quality rubric (manual):**

1. **Personal** — names their read or saved context correctly?
2. **Substance** — catalog tone/subject, not just “you noted…”?
3. **Synthesis** — connects pick ↔ reads in one argument?
4. **No hallucination** — no plot spoilers or invented history?
5. **Actionable** — confidant tone, not FAQ?

---

## Survey alignment

| Interview signal | Phase that addresses it |
|------------------|------------------------|
| AI chat with personal context / whole library | **A** (playtest) → **A.5** (post-playtest quality) |
| Not generic / repetitive note echo | **B** (synthesis prompts) ✅ |
| Connect books across my reading life | **C** ✅ → **A.5** (ranking quality) |
| Vibe + logic together | **A+B+C** on justify |
| “I read it but didn’t write a note” | **A.5** Tier B (post-playtest) |

---

## Out of scope (this milestone)

- Full highlight RAG / cross-library vector search (future M1.7d-adjacent)
- Concept map UI (survey ask — deferred)
- Kindle/Libby sync (ingest — separate)
- M1.7c lazy catalog enrich for custom reads (improves Tier B — parallel track)

---

## Resume checklist

```
[x] M1.696 Phase 4.2 — friend memory + list footers (pushed a85fc3d)
[x] Phase A + A+ — unified discuss evidence + justify/TBR fixes (1c6b2df)
[x] Phase B — prompt rebalance + playtest sign-off (2026-07-14) — pushed `afae5ec`
[x] Phase C — cross-book contrast + golden script + C+ blurb polish (2026-07-14)
[x] Telegram smoke C1–C5 (Martian soft-cite cleared)
[ ] Commit + push Phase C / C+
[ ] Shelf ingest + enrich for `tg:5988752925` (`scripts/ingest_shelf_ol.py --all`)
[ ] M1.7 video playtest ← eyes on product (before A.5)
[ ] Phase A.5 — tiered read evidence ranking (post-playtest)
[ ] Suite 10/11 green + demo script Acts 4–5
[ ] M1.696 Phase 5 polish (optional)
```
