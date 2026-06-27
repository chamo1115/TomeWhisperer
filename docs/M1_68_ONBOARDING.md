# M1.68 — Reading memory ingestion — implementation plan

**Last updated:** 2026-06-18 — **Milestone complete** (Phases 1–9 + post-playtest polish).

**Related:** [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) § M1.68 (D15, D16, D17, D21). **Next:** [M1.67 Oracle deploy](./M1_67_ORACLE_DEPLOY.md) → **M1.7a** → **M1.696** → **M1.7** playtest.

**Status:** **✅ Complete** — Phases 1–9 · Regression **TW-REG-079–118** / **Suite 4–7** · Gate: `python scripts/verify_m168_phase89.py`

**Product thesis (D21):** *Unify reading memory from wherever it exists* — Notes, messy paste, chat — not “integrate with Goodreads.”

---

## Locked product decisions (Phase 0 ✅)

| # | Decision |
|---|----------|
| **Q1** | **No child-shopping hint.** Assume adult readers picking for themselves. |
| **Q2** | **Deferred (M1.68b)** — Goodreads CSV splits read + to-read. Not P0; see [M1_68b_GOODREADS_IMPORT.md](./M1_68b_GOODREADS_IMPORT.md). |
| **Q3** | **Short ack** for returning users on `/start` (not full menu again). |
| **Q4** | **Yes** — unmatched titles → `read_list_custom` (save even if not in catalog). |
| **Q5** | **No cap** on `read_note` length. Store full text; condense with AI later if needed. |
| **Q6** | **Import cap = 50** titles per paste for demo/playtest (~100 post-playtest). Chat multi-book cap (`MAX_TITLES=8`) unchanged for non-import paths. |
| **Q7** | **Deferred (M1.68b)** — Goodreads `My Review` → `read_note`; `My Rating` → `rating`. |
| **Q8** | **Yes** — extract like/dislike signal → `rating` (5/4/2). Wire in **Phase 6**; manual test pass after Phase 6 + 7. |
| **Q9** | General import confirmation always; add **"Saved personal notes on N books."** when any `read_note` saved. |
| **Q10** | Welcome copy below — roadmap base + **Whisper** + **brief per-feature explanation**. |

### Returning-user ack (Q3)

> Welcome back — paste a list, ask for a recommendation, or say *help* for more.

### Import confirmation templates (Q9) — shipped format

| Case | Reply pattern |
|------|----------------|
| Read import, titles only | `Added N book(s) to your read list.` |
| Read import + parsed/skipped | `Parsed X titles — added N to your read list.` + skip line with inline titles |
| Skip line | `K title(s) already on your read list (skipped: *Title*, …).` |
| Read import + custom (catalog miss) | `M weren't in my catalog but I saved them anyway: *titles* (+X more).` |
| Read import + notes | `Saved personal notes on K books.` |
| Want import | Same structure for **want list** |
| Combined read + want | **Two paragraphs** (single `\n` within each; `\n\n` between blocks) + one **next steps** block |
| Next steps (after success) | **What would you like to do next?** — rec / paste / discuss / find |
| Truncated (>50 lines) | `Imported first 50 books — paste again to add more.` |

### Welcome message — new users (Q10)

On `/start` or first message when **no reads and no prior turns**:

> Hi — I'm **TomeWhisperer**, your book confidant. Here's what I can do:
>
> - **Import** — paste **anything messy**: iPhone Notes (titles or titles + your notes), comma lists, checklists, combined read/want sections. Messy is fine — I'll turn it into your reading memory in one reply.
> - **Decide** — help you choose what to read next from your backlog and notes *(full backlog-first UX ships in [M1.7a](./M1_7a_MEMORY_FIRST.md))*.
> - **Discuss** — go deeper on any book: themes, tone, why you saved it — including picks I just suggested.
> - **Whisper** — send a pick to a friend with a personal note (*whisper second to a friend* on Telegram).
> - **Find** — when you're ready to read, get Libby, Kindle, audiobook, and buy links for any title.
>
> To get started, **paste a list from Notes** (even messy), or tell me a book you just finished. You can paste a want-to-read list anytime.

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

Playtest users arrive with **fragmented, messy** reading memory (iPhone Notes, mental lists, Kindle backlog, friend recommendations) — not maintained Goodreads exports. Today a cold bot hides the product's value until history is seeded.

Many survey participants keep lists **with personal notes** — not just title and author. We store `read_note` / `want_note` and optional `rating` (D17, Q8). That data feeds **M1.7a** backlog decisions and later **M2** taste pillars — not catalog retrieve during this milestone.

---

## Goal

1. **First contact:** Capability menu on `/start` or first message when profile is empty (no reads, no prior turns).
2. **Memory ingestion v0 (✅ Phases 4–5):** Messy paste → batch `log_read` / `add_want` + optional notes.
3. **Memory ingestion v1 (Phase 6):** Harden parsers for prose wrappers, numbered lists, inline comma dumps; Q8 `rating`; optional `reading_events` on import.
4. **Chat memory capture (Phase 7):** Single-book `log_read` with because-clause → `read_note`.
5. **Single confirmation reply** (D2) — no per-book prompts.
6. **`read_note` / `want_note` storage (D17 v0):** **Store only** in M1.68 — do **not** show in `list` replies or feed recommend/retrieve until **M1.7a**.
7. **Reusable welcome module** for M1.696 post-whisper-redeem flow.
8. **Goodreads CSV (M1.68b):** Deferred convenience import — not required for M1.68 exit.

---

## Survey alignment (`problem_discovery_questions.xlsx`, n≈11)

| Survey job | Participant signal | What M1.68 must deliver | Covered by phase |
|------------|-------------------|-------------------------|------------------|
| **#1 — Reading memory (capture)** | Lists live in Notes, Libby, scattered tools; not structured Goodreads | Welcome + **messy bulk paste** seeds read/want + notes in one message | Phases 3–5 ✅; Phase 6 hardening |
| **#2 — Scattered tracking** | Title-only paste from Notes | Plain multiline / comma import | Phase 4 ✅ |
| **#2 — Notes with context** | Elisa-style Notes: title **and** why they loved/DNF'd | Annotated line parser → `read_note` / `want_note` | Phase 5 ✅ |
| **#2 — Messy formats** | “Books in my head”, prose dumps, numbered lists | Phase 6 parser hardening | Phase 6 |
| **#2 — Goodreads export** | Melissa-style CSV (minority pattern) | Goodreads CSV | **M1.68b** (deferred) |
| **#1 — Backlog decisions** | Choose from books I already know | Import enables M1.7a backlog-first rec | **M1.7a** (not M1.68) |
| **#1 — Why-user-likes** | D17: capture from natural chat | `read_note` + Q8 `rating`; chat capture Phase 7 | Phases 5–7 |
| **#3 — Where to get it** | Post-decision friction | Welcome advertises **find book** (M1.69 ✅, frozen) | Phase 3 |
| **#5 — Trusted network** | Benny → Brandon | Welcome module + M1.696 Whisper | Phase 8 |

**What M1.68 does *not* solve (other milestones):**

| Gap | Milestone |
|-----|-----------|
| Goodreads CSV import | **M1.68b** (post-retention convenience) |
| Using `read_note` in retrieval / rec blurbs | **M1.7a** (backlog rec) → **M2** (taste pillars) |
| Libby hold placement, Goodreads OAuth | Out of scope (D16) |
| Showing notes when user says `"books I've read"` | **Deferred** — store now, display UX later |

**Verdict:** Phases 4–5 **already deliver** the validated P0 (“paste messy Notes → memory”). Remaining M1.68 work **hardens** ingestion + adds chat capture — not Goodreads integration.

**Engineering rule (D21):** *If a feature assumes users already maintain structured reading data elsewhere, it is not P0.*

---

## Current state (checkpoint baseline)

| Area | What exists | Gap |
|------|-------------|-----|
| Help / welcome | `app/onboarding.py`, welcome routing ✅ | Copy still mentions Goodreads in code — update in Phase 6/9 |
| Messy paste import | `parse_combined_import`, checklists, annotated lines ✅ | Prose wrappers, numbered lists, inline comma sentences |
| `read_note` / `want_note` | Schema + import ✅ | Q8 `rating` extraction not fully wired |
| `reading_events` | Not yet | Optional lightweight write on import (Phase 6) — full table in M1.7a |
| Goodreads CSV | `looks_like_goodreads_csv()` stub only | **Deferred** → M1.68b |
| Chat note capture | `log_read` without note extract | Phase 7 |
| Stale copy | `annotated_paste_reply()` says “can't import notes yet” | Remove in Phase 6 code pass (doc tracks) |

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
| Goodreads CSV `My Review` (M1.68b) | review text | from `My Rating` if present |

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
                    └─────────────────┬───────────────────┘
                                      │
                    ┌─────────────────▼───────────────────┐
                    │  intake_node                        │
                    │  1. existing fast paths (unchanged) │
                    │  2. NEW: messy paste import         │
                    │  3. NEW: first-contact welcome      │
                    │  4. planner (unchanged)             │
                    │  (Goodreads CSV → M1.68b, later)    │
                    └─────────────────┬───────────────────┘
                                      │
                    ┌─────────────────▼───────────────────┐
                    │  action_runner (update)             │
                    │  welcome · import batch · log_read  │
                    │  (+ read_note / want_note / events) │
                    └─────────────────────────────────────┘

app/onboarding.py       — welcome, import detection, parsing (inline)
app/memory_retrieve.py  — M1.7a (not M1.68)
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

**Parser behavior:** Inline in `app/onboarding.py` (`_split_line_title_and_note`, `parse_import_entries`).

| Step | Rule |
|------|------|
| Split lines | Non-empty lines; strip bullets (`•`, `-`, `*`) |
| Detect title vs note | Separators: ` — `, ` – `, ` - ` (with spaces), `:`, `\|` (pipe), trailing `(…)` |
| Title cleanup | Pass title fragment through existing `clean_title_fragment` / `parse_title_author` |
| Note extraction | Remainder → `read_note`; **no length cap** (Q5) |
| Sentiment hint | Keywords → `rating` 5/4/2 per § Locked decisions Q8; **manual test matrix after impl** |
| Detection gate | `looks_like_annotated_import(msg)`: ≥2 lines OR ≥1 line with clear title/note separator |

**Want-list annotated paste:** Same parser; `want_note` on `want_list` / `want_list_custom` ✅.

**Phase 5 closeout (remaining):**

| Step | Task |
|------|------|
| 5.8 | Remove stale `annotated_paste_reply()` (“can't import notes yet”) — **code** in Phase 6 |
| 5.7 | Q8 manual matrix — run after Phase 6 wires `rating` |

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
- [ ] Turn 2 `"recommend from my reads"` — **manual gate** (TW-REG-107); full backlog-first UX → **M1.7a**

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

## Phase 6 — Universal messy import (hardening)

**Purpose:** “Paste anything” — turn unstructured text into books + context. **Replaces** former Goodreads CSV phase; see [M1_68b_GOODREADS_IMPORT.md](./M1_68b_GOODREADS_IMPORT.md) for deferred CSV work.

| Step | Task | File(s) |
|------|------|---------|
| 6.1 | **Prose wrappers** — strip leading “books I've read:”, “here's my list”, “recently finished”, etc. | `app/onboarding.py` |
| 6.2 | **Numbered lists** — `1. Dune`, `2) The Martian` | same |
| 6.3 | **Inline multi-title lines** — extend comma / trailing `and` split for one-sentence dumps | `title_list_parse.py` or `onboarding.py` |
| 6.4 | **Q8 rating extraction** on import — loved/DNF keywords → `rating` 5/4/2 per § Q8 | `onboarding.py`, `multi_book_log.py` |
| 6.5 | **Import coaching copy** — welcome + `after_import` nudge: messy Notes OK; demote Goodreads | `onboarding.py`, `action_runner.py` |
| 6.6 | **Remove stale** `annotated_paste_reply()` | `onboarding.py` |
| 6.7 | **Optional:** `reading_events` write on import (`imported` + `note`) — bridge to M1.7a | `store.py`, `action_runner.py` |
| 6.8 | Tests + TW-REG for new formats | `tests/test_onboarding_import.py`, `REGRESSION_CASES.md` |

**Out of scope:** Goodreads CSV (M1.68b), Notion API, StoryGraph, screenshot OCR.

**Exit criteria:**

- [x] Prose + numbered + inline-comma pastes import correctly
- [x] Q8 unambiguous signals set `rating` on import
- [x] No regression on Suite 4 formats (TW-REG-079–108)
- [x] Welcome copy leads with messy Notes paste, not Goodreads
- [x] `annotated_paste_reply()` removed; parser in `app/paste_import.py`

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
- [x] `"I loved Project Hail Mary because the humor"` → logged + `read_note` in DB
- [x] `"I finished Dune"` → logged, `read_note` NULL
- [x] Recommend still does not read `read_note`

---

## Phase 8 — M1.696 handoff interface

| Step | Task | File(s) |
|------|------|---------|
| 8.1 | `render_welcome(variant="whisper", sender_name=..., book_title=..., book_author=..., sender_note=...)` | `app/onboarding.py` |
| 8.2 | `render_welcome(variant="after_import", count=..., list_type=..., notes_count=...)` | `app/onboarding.py` |
| 8.3 | Update [M1_696_WHISPER.md](./M1_696_WHISPER.md) § Phase 0 API | docs |
| 8.4 | Snapshot tests for whisper variant | `tests/test_onboarding.py` |

**Exit criteria:**
- [x] Stable `render_welcome()` API documented for M1.696
- [x] Whisper variant: sender, title, optional **author**, optional **sender reason** (`sender_note`)
- [x] Memory-first next steps in whisper welcome
- [x] No Telegram whisper code in this phase

---

## Phase 9 — Polish, docs, playtest gate

| Step | Task |
|------|------|
| 9.1 | Update welcome copy in code to match § Welcome message (messy paste first, **Decide**) |
| 9.2 | TW-REG rows in `tests/REGRESSION_CASES.md` | ✅ TW-REG-079–118 + Suite 4–7 |
| 9.3 | M1.7 demo script + verify gate | [M1_7_DEMO_SCRIPT.md](./M1_7_DEMO_SCRIPT.md) · `scripts/verify_m168_phase89.py` |
| 9.4 | Roadmap + M1.7a dependency sync |
| 9.5 | Full `pytest -q` |

**Exit criteria (M1.68 done):**

- [x] New Telegram user → welcome within first reply (memory-first copy)
- [x] Plain + annotated + Phase 6 messy formats → count confirmation; notes in DB
- [x] Chat `log_read` with because-clause → `read_note` (Phase 7)
- [x] `read_note` / `want_note` stored; **not** shown in list; **not** in catalog rec pipeline (M1.7a consumes)
- [x] Welcome reusable by M1.696
- [x] **Goodreads CSV not required** — tracked in M1.68b

### Post-milestone polish (2026-06-18, same release)

- [x] Import confirmation: grouped read/want paragraphs; inline skipped titles; structured next steps
- [x] Duplicate detection fix: `Deep Learning` ≠ `Understanding Deep Learning` (`app/list_match_utils.py`)
- [x] `scripts/verify_m168_phase89.py` — phased regression gate (175+ tests + whisper smoke)

---

## Regression suite (run after every phase)

```bash
pytest -q
python scripts/verify_m168_phase89.py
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
| PR6 | Phase 6 — messy import hardening + Q8 rating | Medium |
| PR7 | Phase 7 — chat log_read notes | Low |
| PR8 | Phase 8–9 — whisper API + polish | Low |
| — | **M1.68b** — Goodreads CSV (deferred) | Low — post-retention |

**Do not merge PR3+PR4+PR5.** Intake changes need isolated bisection.

---

## Files touched (by phase)

| Phase | New | Modified |
|-------|-----|----------|
| 1 | `app/onboarding.py`, `tests/test_onboarding.py` | — |
| 2 | `tests/test_read_note_store.py` | `app/store.py`, `app/multi_book_log.py` |
| 3 | — | `app/nodes/intake.py`, `app/action_runner.py`, `app/telegram_handlers.py` |
| 4 | `tests/test_onboarding_import.py` | `app/onboarding.py`, `intake.py`, `action_runner.py` |
| 5 | — | `onboarding.py` (inline parser) |
| 6 | `tests/test_onboarding_import.py` (extend) | `onboarding.py`, optional `store.py` for events |
| 7 | `tests/test_read_note_capture.py` | `read_log.py` or `onboarding.py`, `action_runner.py` |
| 8–9 | — | `docs/M1_696_WHISPER.md`, `REGRESSION_CASES.md`, `PRODUCT_ROADMAP.md` |
| M1.68b | `app/goodreads_import.py`, `tests/test_goodreads_import.py` | `intake.py` — **deferred** |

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

Finish **Phase 6** (messy import hardening) → **Phase 7** (chat notes) → **M1.67** deploy → **M1.7a**.

---

## Appendix A — M1.68b Goodreads CSV (deferred)

Full spec: **[M1_68b_GOODREADS_IMPORT.md](./M1_68b_GOODREADS_IMPORT.md)**. Convenience onboarding for users who happen to have an export — not P0.

---

## Appendix B — superseded open questions (archived)

All Q1–Q10 resolved — see § Locked product decisions.
