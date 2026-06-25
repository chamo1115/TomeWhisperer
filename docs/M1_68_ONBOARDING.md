# M1.68 — Onboarding & list import — implementation plan

**Last updated:** 2026-06-18 — Phase 4 ✅ shipped (Notes paste, combined read+want, pagination). Phase 5 ✅ mostly absorbed into Phase 4. Phase 6 (Goodreads CSV) next.

**Related:** [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) § M1.68 (D15, D16, D17); blocks **M1.696 Whisper** and **M1.7** playtest.

**Status:** Phase 4 ✅ · Phase 5 ✅ (inline parser) · Phase 6 open (Goodreads CSV) · Regression: **TW-REG-079–108** / **Suite 4–5**

---

## Locked product decisions (Phase 0 ✅)

| # | Decision |
|---|----------|
| **Q1** | **No child-shopping hint.** Assume adult readers picking for themselves. |
| **Q2** | **Yes** — mixed Goodreads CSV splits read + to-read in one paste. |
| **Q3** | **Short ack** for returning users on `/start` (not full menu again). |
| **Q4** | **Yes** — unmatched titles → `read_list_custom` (save even if not in catalog). |
| **Q5** | **No cap** on `read_note` length. Store full text; condense with AI later if needed. |
| **Q6** | **Import cap = 50** titles per paste for demo/playtest (~100 post-playtest). Chat multi-book cap (`MAX_TITLES=8`) unchanged for non-import paths. |
| **Q7** | **Yes** — Goodreads `My Review` → `read_note`; `My Rating` → `rating`. |
| **Q8** | **Yes** — extract like/dislike signal → `rating` (5/4/2). **Requires manual test pass** after Phase 5 + 7. |
| **Q9** | General import confirmation always; add **"Saved personal notes on N books."** when any `read_note` saved. |
| **Q10** | Welcome copy below — roadmap base + **Whisper** + **brief per-feature explanation**. |

### Returning-user ack (Q3)

> Welcome back — paste a list, ask for a recommendation, or say *help* for more.

### Import confirmation templates (Q9)

| Case | Reply |
|------|-------|
| Read import, titles only | `Added N books to your read list.` |
| Read import + custom (catalog miss) | `Added N books to your read list. M weren't in my catalog but I saved them anyway.` |
| Read import + notes | Above + `Saved personal notes on K books.` |
| Want import | `Added N books to your want list.` |
| Truncated (>50 lines) | `Imported first 50 books — paste again to add more.` |

### Welcome message — new users (Q10)

On `/start` or first message when **no reads and no prior turns**:

> Hi — I'm **TomeWhisperer**, your book confidant. Here's what I can do:
>
> - **Import** — paste your reading history from Notes (titles only or with your notes), comma lists, or a Goodreads CSV. I'll save everything in one reply.
> - **Recommend** — suggest your next read from what you've read, or by mood, genre, and tropes if you're starting fresh.
> - **Discuss** — go deeper on any book: themes, tone, whether it fits you — including picks I just suggested.
> - **Find** — when you're ready to read, get Libby, Kindle, audiobook, and buy links for any title.
> - **Whisper** — after a recommendation, send a pick to a friend with a personal note (*whisper second to a friend* on Telegram).
>
> To get started, paste a few books you've read, or tell me what you're in the mood for. You can also paste a want-to-read list anytime.

**Note:** Whisper routing ships in **M1.696**; welcome advertises it early so playtest cohort knows the feature exists.

### Like/dislike extraction (Q8 — test after Phase 5 + 7)

| Signal in note / chat | `rating` |
|-----------------------|----------|
| loved, amazing, favorite | 5 |
| liked, enjoyed, good | 4 |
| DNF, didn't like, hated, meh, boring | 2 |
| Neutral / no signal | NULL |

Post-implementation manual matrix required — see Phase 5 exit criteria.

---

## Problem

Playtest users arrive with existing read/want queues (Libby holds, **iPhone Notes**, Goodreads exports). Today the bot responds with generic `HELP_TEXT` unless the user already knows what to type. Cold-start recommendations are weak without seeded history.

Many survey participants (see § Survey alignment) keep lists **with personal notes** — not just title and author. We currently store `rating` (from loved/liked/disliked sentiment) but **no per-book reason text**. That data is valuable for **M2 taste pillars** (D17) even if we do not use it in retrieval during this milestone.

---

## Goal

1. **First contact:** Capability menu on `/start` or first message when profile is empty (no reads, no prior turns).
2. **List import v0:** Paste plain text / comma lists → batch `log_read` or `add_want`.
3. **List import v0a:** Paste **annotated Notes-style lists** (title + optional why liked / why not per line) → same batch ops + **`read_note` persisted**.
4. **List import v0b:** Goodreads library CSV → shelf-aware batch import (+ optional review text → `read_note`).
5. **Single confirmation reply** (D2) — no per-book prompts.
6. **`read_note` storage (D17 v0):** Optional free-text per read — **store only**; do **not** show in `list` replies or feed recommend/retrieve in M1.68.
7. **Reusable welcome module** for M1.696 post-whisper-redeem flow.

---

## Survey alignment (`problem_discovery_questions.xlsx`, n≈11)

| Survey job | Participant signal | What M1.68 must deliver | Covered by phase |
|------------|-------------------|-------------------------|------------------|
| **#2 — Bot remembers what I read** | Lists live in Notes, Libby, Goodreads; cold start hides product value | Welcome + bulk import seeds read/want in one message | Phases 3–4 |
| **#2 — Scattered tracking** | Title-only paste from Notes | Plain multiline / comma import | Phase 4 |
| **#2 — Notes with context** | Elisa-style Notes: title **and** why they loved/DNF'd | Annotated line parser → `read_note` | Phase 5 |
| **#2 — Goodreads history** | Melissa / others export CSV | Goodreads CSV import | Phase 6 |
| **#1 — Vibe match** (partial) | Richer read history → better cold rec | Import enables turn-2 `"recommend from my reads"` | Phase 4+ (rec quality = M1.6, not M1.68) |
| **#1 — Why-user-likes (future)** | D17: capture from natural chat, not a survey | `read_note` column + import/chat capture; **M2 consumes later** | Phases 2, 5, 7 |
| **#3 — Where to get it** | Post-decision friction | Welcome advertises **find book** (already shipped M1.69) | Phase 3 |
| **#5 — Trusted network** | Benny → Brandon | Welcome module reused by M1.696 Whisper | Phase 8 |

**What M1.68 does *not* solve (other milestones):**

| Gap | Milestone |
|-----|-----------|
| Missing catalog titles during import → vibe recs | **M1.65** (post-playtest) |
| Using `read_note` in retrieval / rec blurbs | **M2** (taste pillars, D17) |
| Libby hold placement, Goodreads OAuth | Out of scope (D16) |
| Showing notes when user says `"books I've read"` | **Deferred** — store now, display UX later |

**Verdict:** Phases below **do** address the survey cold-start and Notes-import jobs. Adding **`read_note` storage in M1.68** is the right call — low cost now, avoids re-import later, aligns with D17. **Explicitly out of scope for M1.68:** surfacing notes in list UI and recommend pipeline.

---

## Current state (checkpoint baseline)

| Area | What exists | Gap |
|------|-------------|-----|
| Help copy | `HELP_TEXT` in `app/action_runner.py` | Not a capability menu; no import guidance |
| Multi-book log | `app/multi_book_log.py`, `looks_like_multi_book_log` | Requires read signals; no per-line notes |
| Batch want | `app/want_list_log.py`, `looks_like_batch_add_want` | Requires add/want keywords |
| Title parsing | `app/title_list_parse.py` (`MAX_TITLES=8` chat) | Onboarding import cap **50** (new constant) |
| Read storage | `read_list` (catalog), `read_list_custom` | Has `rating`; **no `read_note`** |
| First-contact detection | None | No `is_new_user` helper |
| `/start` | Telegram passes text to `run_agent` | No dedicated welcome path |
| CSV import | None | Goodreads export not parsed |
| find_book | ✅ Shipped (M1.69) | Welcome should advertise it |

---

## Schema change — `read_note` (storage only)

Add optional **`read_note TEXT`** to both read tables. Nullable; no default. **Not returned in list-formatting code paths in M1.68** (internal/store use only).

```sql
-- read_list (catalog-backed reads)
ALTER TABLE read_list ADD COLUMN read_note TEXT;

-- read_list_custom (non-catalog reads)
ALTER TABLE read_list_custom ADD COLUMN read_note TEXT;
```

**Semantics:**

| Source | `read_note` | `rating` |
|--------|-------------|----------|
| Plain title import | `NULL` | `NULL` |
| `"Dune — loved the politics"` | `"loved the politics"` | `5` if sentiment detected, else `NULL` |
| `"The Martian (DNF, too slow)"` | full annotation text | `2` if DNF/disliked keywords |
| `"I finished X because the pacing was perfect"` (chat) | `"the pacing was perfect"` | from existing sentiment |
| Goodreads CSV `My Review` column | review text | from `My Rating` if present |

**Store API changes (Phase 2):**

- `add_to_read_list(..., read_note: str | None = None)`
- `add_custom_read(..., read_note: str | None = None)`
- `get_read_list()` — **may** SELECT `read_note` for internal callers; list formatters **ignore** it in M1.68
- Optional: `get_read_notes_for_user(phone)` for future M2 (not required for M1.68 exit)

**Migration:** Add columns in `Store._migrate_*` with `PRAGMA table_info` guard (same pattern as existing migrations).

---

## Design principles (do not break)

1. **One phase = one PR = full pytest + manual playtest on a fresh phone number** before the next phase.
2. **Intake order is sacred.** Existing early exits (list, find_book, discuss, multi-book log, batch want) keep precedence. Onboarding hooks go at carefully chosen points — never before list/find/discuss guards.
3. **No LLM for import routing in v0.** Rule-based read vs want detection and annotation parsing only.
4. **Reuse batch ops.** Import paths call `batch_log_reads` / `batch_add_wants` — extend signatures for optional `read_note` per title.
5. **Welcome is not help.** Returning users typing `help` still get `HELP_TEXT`. New users get the capability menu once.
6. **`read_note` is write-only in M1.68.** No changes to `retrieve.py`, `recommend.py`, `rec_query_decompose.py`, reranker, or list display formatters.
7. **Do not touch** recommend/retrieve unless a phase explicitly says so.

---

## Architecture (target)

```
                    ┌─────────────────────────────────────┐
                    │  telegram_handlers / chat_cli       │
                    │  (optional /start pre-normalize)    │
                    └─────────────────┬───────────────────┘
                                      │
                    ┌─────────────────▼───────────────────┐
                    │  intake_node                        │
                    │  1. existing fast paths (unchanged) │
                    │  2. NEW: csv import fast path       │
                    │  3. NEW: annotated paste import     │
                    │  4. NEW: plain paste import         │
                    │  5. NEW: first-contact welcome      │
                    │  6. planner (unchanged)             │
                    └─────────────────┬───────────────────┘
                                      │
                    ┌─────────────────▼───────────────────┐
                    │  action_runner (update)             │
                    │  welcome · import batch · log_read  │
                    │  (+ read_note on store write)       │
                    └─────────────────────────────────────┘

app/onboarding.py       — welcome, is_new_user, import detection
app/notes_list_parse.py — NEW: split title + read_note per line
app/goodreads_import.py — CSV + optional My Review → read_note
```

---

## Annotated Notes paste — parsing rules (Phase 5)

**Target formats (rule-based, no LLM):**

```
Dune — loved the worldbuilding
The Martian: couldn't put it down
Project Hail Mary (DNF chapter 3, too much technobabble)
• Sapiens – changed how I think about history
1984 | Orwell | depressing but essential
```

**Parser behavior (`app/notes_list_parse.py`):**

| Step | Rule |
|------|------|
| Split lines | Non-empty lines; strip bullets (`•`, `-`, `*`) |
| Detect title vs note | Separators: ` — `, ` – `, ` - ` (with spaces), `:`, `\|` (pipe), trailing `(…)` |
| Title cleanup | Pass title fragment through existing `clean_title_fragment` / `parse_title_author` |
| Note extraction | Remainder → `read_note`; **no length cap** (Q5) |
| Sentiment hint | Keywords → `rating` 5/4/2 per § Locked decisions Q8; **manual test matrix after impl** |
| Detection gate | `looks_like_annotated_import(msg)`: ≥2 lines OR ≥1 line with clear title/note separator |

**Want-list annotated paste:** Same parser; if header contains `to read` / `TBR` / `want`, route to want batch (**note stored only on read imports in v0** — want list has no `read_note` column).

---

## Phase 0 — Spec & copy lock ✅ DONE

Locked in § **Locked product decisions** above. No further Phase 0 work.

---

## Phase 1 — Welcome module (isolated, no routing) ✅ DONE

**Shipped:** `app/onboarding.py`, `tests/test_onboarding.py` (18 tests).

**Purpose:** Build and test copy helpers without changing agent behavior.

| Step | Task | File(s) |
|------|------|---------|
| 1.1 | Create `app/onboarding.py` with `render_welcome()`, variants | `app/onboarding.py` |
| 1.2 | `render_welcome("default")` — full copy from § Welcome message (Import/Recommend/Discuss/Find/Whisper + brief explanations) | same |
| 1.3 | `render_welcome("returning")` — short ack (Q3) | same |
| 1.4 | `async def is_new_user(store, phone)` | same |
| 1.5 | `async def mark_welcome_sent(store, phone)` | same |
| 1.6 | Stub variants: `"after_import"`, `"whisper"` (signatures only; copy in Phase 8) | same |
| 1.7 | Unit tests: all five capabilities + Whisper mentioned; returning ack; no child-shopping line | `tests/test_onboarding.py` |

**What NOT to do:** Wire into intake, change `HELP_TEXT`, alter Telegram handlers, schema migrations.

**Exit criteria:**
- [x] `pytest tests/test_onboarding.py` green
- [x] Full suite still green

**Manual playtest:** None.

---

## Phase 2 — `read_note` schema + store layer ✅ DONE

**Shipped:** `read_note` on `read_list` + `read_list_custom`; `rating` on `read_list_custom` (catalog-miss dislike); `BatchReadEntry`; `tests/test_read_note_store.py` (8 tests).

**Purpose:** Database and store API ready before any import writes notes.

| Step | Task | File(s) |
|------|------|---------|
| 2.1 | Migration: add `read_note TEXT` to `read_list` and `read_list_custom` | `app/store.py` |
| 2.2 | Extend `add_to_read_list(..., read_note=None)` | same |
| 2.3 | Extend `add_custom_read(..., read_note=None)` | same |
| 2.4 | Extend batch log helpers to accept `list[tuple[title, read_note\|None]]` or parallel list | `app/multi_book_log.py`, `app/list_sync.py` |
| 2.5 | **Verify** `get_read_list` used by list formatters unchanged (do not append notes to list output) | `app/action_runner.py` |
| 2.6 | pytest: insert/read/update with `read_note`; migration idempotent | `tests/test_read_note_store.py` |

**Exit criteria:**
- [x] New column exists on fresh and migrated DBs
- [x] Existing log_read paths still work with `read_note=None`
- [x] List command output **unchanged** (no notes shown)
- [x] Full pytest green

**Manual playtest:** None (or DB inspection only).

---

## Phase 3 — First-contact welcome routing

**Purpose:** New users see capability menu; returning users unchanged.

| Step | Task | File(s) |
|------|------|---------|
| 3.1 | Add `welcome` action (internal vocabulary) | `app/actions.py` if needed |
| 3.2 | Intake hook **after** list/find/discuss/multi-book guards, **before** planner | `app/nodes/intake.py` |
| 3.3 | Greeting heuristics: `hi`, `hello`, `/start`, etc.; **returning user** → `render_welcome("returning")` | `app/onboarding.py` |
| 3.4 | `action_runner`: handle `welcome` → `render_welcome("default")`, mark sent | `app/action_runner.py` |
| 3.5 | Telegram: normalize `/start` before intake | `app/telegram_handlers.py` |
| 3.6 | Log interaction with intent `welcome` | existing logging |

**Risk mitigations:** Same as before — `"I finished Dune"`, find_book, list must win over welcome.

**Exit criteria:**
- [x] Fresh phone + `hi` → capability menu
- [x] Fresh phone + `I finished Dune` → log_read
- [x] Returning user + `hi` → normal behavior
- [x] Golden routing unchanged

**Manual playtest matrix:** Full playbook → **Suite 5** in `tests/REGRESSION_CASES.md` (TW-REG-094–103).

| Input | Expected |
|-------|----------|
| `hi` | Welcome menu |
| `/start` | Welcome menu |
| `I finished The Martian` | Single log confirmation |
| `help me find Dune` | find_book links |
| `what should I read next?` | recommend (cold start) |
| `books I've read` | empty list (no notes in output) |

---

## Phase 4 — Plain paste import (titles + Notes checklists)

**Purpose:** Seed read or want list from pasted blocks (plain titles, iPhone Notes checklists, annotated lines, combined sections).

**Status:** ✅ **Shipped** (2026-06-18) — expanded beyond title-only; see regression **TW-REG-079–108** / **Suite 4** in `tests/REGRESSION_CASES.md`.

| Step | Task | File(s) |
|------|------|---------|
| 4.1 | `looks_like_paste_import(msg)` — multiline or 3+ comma titles, no rec/discuss/list verbs | `app/onboarding.py` |
| 4.2 | `infer_import_target(msg)` + `parse_combined_import` — section headers, `[x]`/`[ ]` per line | same |
| 4.3 | Intake fast path → `import_reads` / `import_wants` / `import_both` | `app/nodes/intake.py` |
| 4.4 | Reuse `batch_log_reads` / `batch_add_wants` with `entries` + notes | `multi_book_log.py`, `want_list_log.py` |
| 4.5 | Single confirmation reply (D2) with parsed/skipped/notes counts | `action_runner`, `onboarding.py` |
| 4.6 | `MAX_IMPORT_TITLES = 50`; truncate with message | `app/onboarding.py` |
| 4.7 | Unmatched titles → `read_list_custom` / `want_list_custom` | `store.py`, `multi_book_log.py`, `want_list_log.py` |
| 4.8 | List pagination (100/page) — titles only in output | `app/list_display.py`, `action_runner.py` |
| 4.9 | Tests | `tests/test_onboarding_import.py`, `tests/test_list_display.py`, `tests/test_chat_cli_input.py` |

**Exit criteria:**
- [x] Paste 5 titles → count confirmation, books on read list
- [x] Want-keyword paste → want list (catalog + custom)
- [x] iPhone `[x]`/`[ ]` checklists; section headers not saved as titles
- [x] Combined `HAVE READ` + `WANT TO READ` in one paste → both lists
- [x] Annotated lines save `read_note` / `want_note`; list command shows titles only
- [x] No regression on compound log+rec
- [ ] Turn 2 `"recommend from my reads"` — **manual gate before Phase 6** (see below)

**Manual playtest (Suite 4 — full matrix in `tests/REGRESSION_CASES.md`):**

| Input | Expected |
|-------|----------|
| `Dune\nThe Martian\nProject Hail Mary` | 3 books logged to read |
| `To read: Dune, Hyperion` | want list |
| `HAVE READ` + `[x]` lines + `WANT TO READ` + `[ ]` lines | `import_both` |
| `I finished Dune. What should I read next?` | compound log + rec |
| `list my read books` (40+ rows) | all books via pagination + total count |

---

## Phase 5 — Annotated Notes import (`read_note` capture)

**Purpose:** Parse iPhone Notes-style lists with per-book comments; persist `read_note`.

**Status:** ✅ **Mostly shipped inside Phase 4** (2026-06-18) — parsing lives in `app/onboarding.py` (`parse_combined_import`, `_split_line_title_and_note`); no separate `notes_list_parse.py` module yet.

| Step | Task | File(s) |
|------|------|---------|
| 5.1 | ~~Create `app/notes_list_parse.py`~~ → inline in `onboarding.py` | `app/onboarding.py` |
| 5.2 | Annotated detection + import (not block) | `onboarding.py`, `intake.py` |
| 5.3 | Wire intake → batch log with `read_note` / `want_note` per entry | `intake.py`, `multi_book_log.py`, `want_list_log.py` |
| 5.4 | Confirmation: count + notes saved — **do not echo notes back** | `action_runner` |
| 5.5 | Confirmation per § Import confirmation templates (Q9) | `onboarding.py` |
| 5.6 | Tests: em-dash, ASCII dash, paren, checklist | `tests/test_onboarding_import.py`, `tests/test_read_note_store.py` |
| 5.7 | **Manual sentiment test matrix** (Q8) — run after merge | see below |

**Exit criteria:**
- [x] Annotated Notes paste → titles on read list + `read_note` in DB
- [x] `list my read books` → titles only (no notes leaked)
- [x] Plain paste (Phase 4) still works
- [ ] Recommend path unchanged (no note text in prompts yet) — verify manually
- [ ] Optional refactor: extract `notes_list_parse.py` if module grows

**Manual playtest (Elisa-style):** TW-REG-105 in `tests/REGRESSION_CASES.md`.

```
Dune — loved the worldbuilding
The Martian: gripping survival story
Siddhartha (beautiful but slow)
```

→ 3 on read list; DB has 3 `read_note` values; list command shows titles only.

**Q8 manual sentiment matrix (after Phase 5 + 7):**

| Paste / chat | Expected `rating` |
|--------------|-------------------|
| `Dune — loved it` | 5 |
| `The Martian: pretty good` | 4 |
| `Neuromancer (DNF)` | 2 |
| `Siddhartha — beautiful but slow` | NULL (ambiguous) |
| `I hated Ready Player One` | 2 |

---

## Phase 6 — Goodreads CSV import

**Purpose:** Goodreads library export for Melissa-style users.

| Step | Task | File(s) |
|------|------|---------|
| 6.1 | `looks_like_goodreads_csv(msg)` | `app/goodreads_import.py` |
| 6.2 | Parse CSV (quoted fields, UTF-8 BOM) | same |
| 6.3 | Map `Exclusive Shelf`: `read` → log; `to-read` → want | same |
| 6.4 | Map `My Review` (if column present) → `read_note`; `My Rating` → `rating` | same |
| 6.5 | Intake fast path **before** annotated/plain paste | `intake.py` |
| 6.6 | Cap at `MAX_IMPORT_TITLES` (50) with truncation message | `onboarding.py` |
| 6.7 | Tests with fixture CSV | `tests/test_goodreads_import.py` |

**Out of scope:** OAuth, date read, exclusive shelf edge cases beyond read/to-read.

**Exit criteria:**
- [ ] Fixture CSV → correct shelf split + reviews stored
- [ ] Malformed CSV → friendly error
- [ ] Full pytest green

---

## Phase 7 — Chat `log_read` note capture (D17 natural chat)

**Purpose:** When user logs a single book **with a because-clause**, store `read_note` — not only on bulk import.

| Step | Task | File(s) |
|------|------|---------|
| 7.1 | Extract trailing reason from `"I loved X because …"`, `"finished X — …"`, `"DNF'd X, too slow"` | `app/read_log.py` or `app/notes_list_parse.py` |
| 7.2 | Pass `read_note` through single-book `log_read` in `action_runner` | `app/action_runner.py` |
| 7.3 | Planner entities: optional `read_note` field (planner may already emit free text — prefer rule extract over planner dependency) | `app/prompts.py` (optional) |
| 7.4 | Tests: loved/because, DNF, plain finish (no note) | `tests/test_read_note_capture.py` |

**Exit criteria:**
- [ ] `"I loved Project Hail Mary because the humor"` → logged + `read_note` in DB
- [ ] `"I finished Dune"` → logged, `read_note` NULL
- [ ] Recommend still does not read `read_note`

---

## Phase 8 — M1.696 handoff interface

| Step | Task |
|------|------|
| 8.1 | `render_welcome(variant="whisper", sender_name=..., book_title=...)` |
| 8.2 | `render_welcome(variant="after_import", count=..., list_type=..., notes_count=...)` |
| 8.3 | Update [M1_696_WHISPER.md](./M1_696_WHISPER.md) § Phase 0 API |
| 8.4 | Snapshot tests for whisper variant |

**Exit:** Stable welcome API for Whisper; no Telegram whisper code yet.

---

## Phase 9 — Polish, docs, playtest gate

| Step | Task |
|------|------|
| 9.1 | Update welcome copy: invite annotated paste example |
| 9.2 | TW-REG rows in `tests/REGRESSION_CASES.md` | ✅ TW-REG-079–108 + Suite 4–5 (2026-06-18) |
| 9.3 | M1.7 demo script step 1: `/start` → annotated paste → rec |
| 9.4 | Roadmap M1.68 exit criteria checkbox sync |
| 9.5 | Full `pytest -q` |

**Exit criteria (M1.68 done):**
- [ ] New Telegram user → welcome within first reply
- [ ] Plain + annotated paste → count confirmation; notes in DB
- [ ] Goodreads CSV import works
- [ ] Turn 2 rec from reads works
- [ ] `read_note` stored; **not** shown in list; **not** in rec pipeline
- [ ] Welcome reusable by M1.696

---

## Regression suite (run after every phase)

```bash
pytest -q
pytest tests/test_golden_transcripts.py tests/test_e2e.py tests/test_find_book.py tests/test_discuss_utils.py -q
```

| # | Scenario | Must still work |
|---|----------|-----------------|
| R1 | Compound log + rec | `"I finished X. What should I read next?"` |
| R2 | Discuss after rec | `"Why the first one?"` |
| R3 | find_book | `"help me find The Martian"` |
| R4 | add_want ordinal | rec → `"add first"` |
| R5 | List commands | `"want list"`, `"books I've read"` — **no notes in output** |
| R6 | Pending log_read | ambiguous title → author pick |
| R7 | remove read/want | `"remove Dune from read list"` |

---

## Suggested PR sequence

| PR | Phase | Risk |
|----|-------|------|
| PR1 | Phase 1 — welcome module | Low |
| PR2 | Phase 2 — `read_note` schema + store | Low |
| PR3 | Phase 3 — welcome routing | Medium |
| PR4 | Phase 4 — plain paste import | Medium |
| PR5 | Phase 5 — annotated Notes import | Medium |
| PR6 | Phase 6 — Goodreads CSV | Low–medium |
| PR7 | Phase 7 — chat log_read notes | Low |
| PR8 | Phase 8–9 — whisper API + polish | Low |

**Do not merge PR3+PR4+PR5.** Intake changes need isolated bisection.

---

## Files touched (by phase)

| Phase | New | Modified |
|-------|-----|----------|
| 1 | `app/onboarding.py`, `tests/test_onboarding.py` | — |
| 2 | `tests/test_read_note_store.py` | `app/store.py`, `app/multi_book_log.py` |
| 3 | — | `app/nodes/intake.py`, `app/action_runner.py`, `app/telegram_handlers.py` |
| 4 | `tests/test_onboarding_import.py` | `app/onboarding.py`, `intake.py`, `action_runner.py` |
| 5 | `app/notes_list_parse.py`, `tests/test_notes_list_parse.py` | `onboarding.py`, `intake.py`, `multi_book_log.py` |
| 6 | `app/goodreads_import.py`, `tests/test_goodreads_import.py` | `intake.py` |
| 7 | `tests/test_read_note_capture.py` | `read_log.py`, `action_runner.py` |
| 8–9 | — | `docs/M1_696_WHISPER.md`, `REGRESSION_CASES.md`, `PRODUCT_ROADMAP.md` |

**Explicitly out of scope:** `retrieve.py`, `recommend.py`, `reranker.py`, list display formatters (except ensuring they ignore `read_note`).

---

## Recommendation: include `read_note` in M1.68?

**Yes.** Reasons:

1. **Survey fit:** Elisa-style Notes imports are a first-class cohort pattern — title-only import leaves value on the table.
2. **D17 alignment:** Roadmap already locks “capture from natural chat”; import is the highest-volume capture moment at onboarding.
3. **Low risk if scoped:** Store-only avoids rec regressions and list UX churn.
4. **M2-ready:** Taste pillars and experiential matching (P1.5) consume per-read signals later — no re-import needed.

**Defer to M2:** Using `read_note` in BM25 tokens, reranker query, or rec blurbs.

---

## Next step

Say **“go Phase 1”** to start the first implementation batch (welcome module only).

---

## Appendix — superseded open questions (archived)

All Q1–Q10 resolved — see § Locked product decisions.
