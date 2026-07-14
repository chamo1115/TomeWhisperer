# M1.7a Phase 5.1 — Discuss synthesis (conversation quality)

**Status:** Phase **A ✅** + **A+ ✅** + **B ✅ signed off** (Telegram playtest 2026-07-14). **Next:** **Phase C** → **M1.7 playtest** → **A.5** (post-playtest).

**Last updated:** 2026-07-14 — Phase B sign-off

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

**Known leftover (do not block B — fix in C / A.5):**
- Weak thematic links (e.g. Demon Copperhead ↔ PHM “problem-solving”) — read title present + real note; LLM over-stretched the connection
- Occasional C&P / noted-read bias in justify
- Custom wants still thin until list→catalog linking (M1.7c)

**Roadmap:**

```
A ✅ → B ✅ → C ← next → M1.7 playtest → A.5 (post-playtest)
```

**Next session:** Implement **Phase C** (see § Phase C). Do **not** implement A.5 before playtest.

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

## Phase C — Cross-book reasoning (~1 session) ← **NEXT**

**User value:** Make “why would I like this?” feel like a confidant who connects **specific books you’ve finished** to the pick — with accurate theme/tone links, not stretched analogies (Demon Copperhead ≠ PHM problem-solving).

**Problem today:** Prompt *asks* for 1–2 read citations, but selection is coarse and the LLM invents loose vibes. Phase B surfaces the evidence; Phase C steers **which** reads to use and **how** to argue the fit.

| Step | Task | File(s) |
|------|------|---------|
| C.1 | Prompt: on fit/justify/compare, name 1–2 reads and connect **concrete** theme/tone/pacing from *their* notes + catalog — refuse weak links | `app/prompts.py` |
| C.2 | `pick_read_contrast_titles(pick, read_rows, limit=2)` — inject top thematic matches into the discuss prompt (lightweight overlap; **A.5 upgrades scoring later**) | `app/memory_retrieve.py`, `action_runner` / `llm` |
| C.3 | Golden utterances + `scripts/verify_discuss_synthesis.py` | `research/scenarios/`, `scripts/` |

**Prerequisite:** Phase **A ✅** + **B ✅**.

**Telegram smoke:**

- “Why do you think I'll like #1?” after backlog/catalog rec
- “Given my previous read books why do you think I'll like this?”
- “Compare [title A] to [title B]”
- Regression: PHM justify should prefer sci-fi / problem-solving reads (e.g. Chip War, Lean Startup notes) over unrelated literary “perspective” books when overlap is weak

**Exit:** Justify and compare feel like a confidant connecting **their** library with defensible links.

---

## Implementation order

```
Branch: m696-whisper-phases-1-2 (continue; no new branch required)

Session 1 → Phase A ✅ + A+ ✅ (1c6b2df)
Session 2 → Phase B ✅ signed off 2026-07-14
Session 3 → Phase C (cross-book prompts + contrast picker + golden script) ← START HERE
Session 4 → M1.7 playtest ← eyes on product (A + B + C)
Session 5 → Phase A.5 (tiered read ranking — informed by playtest)
```

**Playtest runs without A.5.** Document known gaps (noted-read bias, silent reads, occasional C&P default) in playtest brief.

---

## Test gate (sign-off)

| Gate | Command / action | Pass |
|------|------------------|------|
| Unit | `pytest tests/test_discuss_synthesis.py tests/test_memory_discuss.py tests/test_memory_query_routing.py tests/test_whisper_memory.py -q` | Green |
| Regression | **Suite 10** in `REGRESSION_CASES.md` | All steps pass |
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
| Connect books across my reading life | **C** (next) → **A.5** (ranking quality) |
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
[x] Phase B — prompt rebalance + playtest sign-off (2026-07-14)
[ ] Commit + push Phase B
[ ] Phase C — cross-book reasoning + golden script  ← NEXT
[ ] M1.7 playtest ← eyes on product (before A.5)
[ ] Phase A.5 — tiered read evidence ranking (post-playtest)
[ ] Suite 10/11 green + demo script Acts 4–5
[ ] M1.696 Phase 5 polish (optional)
```
