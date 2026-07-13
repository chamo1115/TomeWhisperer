# M1.7a Phase 5.1 — Discuss synthesis (conversation quality)

**Status:** **Next active work** — Phase **4.2 ✅** signed off (2026-07-13). Phases **A → B → C** below.

**Last updated:** 2026-07-13

**Related:** [M1_7a_MEMORY_FIRST.md](./M1_7a_MEMORY_FIRST.md) · [M1_696_WHISPER.md](./M1_696_WHISPER.md) · [M1_7_DEMO_SCRIPT.md](./M1_7_DEMO_SCRIPT.md) · [tests/REGRESSION_CASES.md](../tests/REGRESSION_CASES.md) **Suite 10**

**Prerequisite:** M1.696 Phase **4.2 ✅** (friend memory + list footers) on branch `m696-whisper-phases-1-2`.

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

## Phase A — Unified evidence in discuss (~1–1.5 sessions)

**Problem today:** `_discuss_books_prompt` passes read list as **titles only**. Backlog session picks may be **note-only** when catalog blurb exists.

| Step | Task | File(s) |
|------|------|---------|
| A.1 | `build_read_context_for_discuss(store, phone)` — read rows with `read_note`, `rating`, optional catalog blurb (cap ~300 chars) | `app/memory_retrieve.py` or `app/discuss_context.py` |
| A.2 | Wire rich read section into `_discuss_books_prompt` (top ~15 reads; prefer rows with notes) | `app/llm.py` |
| A.3 | `list_row_to_discuss_book` / `backlog_picks_to_discuss_books` — always `memory_block + Catalog:` when both exist | `app/discuss_utils.py`, `app/find_book_context.py` |
| A.4 | Payload size caps (avoid prompt bloat) | same |

**Tests:** `tests/test_discuss_synthesis.py` (new) — read context includes notes; discuss prompt contains note text.

**Telegram smoke:** After backlog rec → “Tell me more about #1” cites a **read title you logged with a note**.

**Exit:** Discuss payload carries personal memory + catalog for both pick and read context.

---

## Phase B — Prompt rebalance (~0.5 session)

**Problem today:** `MEMORY_DISCUSS_ADDENDUM` says “Use ONLY saved notes…” — catalog present in payload but under-used.

| Step | Task | File(s) |
|------|------|---------|
| B.1 | Split memory addendum: **why-saved** (note anchor) vs **synthesis** (note + catalog + read fit) | `app/prompts.py` |
| B.2 | Route sub-mode from `discuss_intent` + utterance shape | `app/llm.py`, `app/action_runner.py` |
| B.3 | `JUSTIFY_PRIOR_ADDENDUM` on `last_rec` when read-history cues present | `app/prompts.py` |

**Tests:** Prompt snapshot / intent routing tests; friend attribution tests stay green.

**Telegram smoke:** Friend-whisper “why did I save #N?” → friend attribution + catalog tone (≥3 sentences, not note-only).

**Exit:** Memory Q&A and friend whispers synthesize; “why did I save” still note-anchored.

---

## Phase C — Cross-book reasoning (~1 session)

**Problem today:** “Given my previous read books, why would I like this?” under-powered — no explicit connect pick ↔ reads.

| Step | Task | File(s) |
|------|------|---------|
| C.1 | Prompt: on fit/justify/compare, **name 1–2 read titles** and connect theme/tone/pacing from notes + catalog | `app/prompts.py` |
| C.2 | Optional `pick_read_contrast_titles(pick, read_rows, limit=2)` — lightweight overlap helper | `app/memory_retrieve.py` |
| C.3 | Golden utterances + `scripts/verify_discuss_synthesis.py` | `research/scenarios/`, `scripts/` |

**Tests:** Golden file (5–8 utterances); manual demo script Acts 4–5 alignment.

**Telegram smoke:**

- “Why do you think I'll like #1?” after backlog rec
- “Given my previous read books why do you think I'll like this?”
- “Compare [title A] to [title B]”

**Exit:** Justify and compare feel like a confidant connecting **their** library, not quoting one field.

---

## Implementation order

```
Branch: m7a-discuss-synthesis (from m696-whisper-phases-1-2 after merge or direct)

Session 1 → Phase A + unit tests + Telegram smoke
Session 2 → Phase B + justify smoke
Session 3 → Phase C + Suite 10 + demo script pass
```

**Do not** ship A+B+C as one untested commit. Test after each sub-phase.

**Total effort:** ~2.5–3 focused sessions (~3–4 calendar days with playtesting).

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
| AI chat with personal context / whole library | **A** (read notes in discuss) |
| Not generic / repetitive note echo | **B** (synthesis prompts) |
| Connect books across my reading life | **C** (cross-book reasoning) |
| Vibe + logic together | **A+B** on justify after backlog rec |

---

## Out of scope (this milestone)

- Full highlight RAG / cross-library vector search (future M1.7d-adjacent)
- Concept map UI (survey ask — deferred)
- Kindle/Libby sync (ingest — separate)
- M1.696 Phase 5 whisper polish (welcome/rec footer, token expiry) — parallel or after A–C

---

## Resume checklist

```
[x] M1.696 Phase 4.2 — friend memory + list footers (playtest + push)
[ ] Branch m7a-discuss-synthesis
[ ] Phase A — unified evidence in discuss
[ ] Phase B — prompt rebalance
[ ] Phase C — cross-book reasoning
[ ] Suite 10 green + demo script Acts 4–5
[ ] M1.696 Phase 5 polish (optional before video)
[ ] M1.7 video playtest
```
