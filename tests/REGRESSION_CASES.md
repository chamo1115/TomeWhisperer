# TomeWhisperer Regression Case Catalog

Living catalog of **real** inputs and expected outcomes from beta sessions, CLI debugging, and automated tests. **Do not add fabricated scenarios** — only cases we have actually hit or encoded in `tests/`.

**Purpose:** Review before releases; drive future golden/e2e tests; track open vs fixed bugs aligned with `docs/PRODUCT_ROADMAP.md`.

**Post-playtest catalog (photo ingest, memory beta, capture family):** see [`POST_PLAYTEST_REGRESSION.md`](./POST_PLAYTEST_REGRESSION.md) (`PP-PHOTO-###`, Telegram fixtures, locked gold pack).

**How to run automated guards today:**

```bash
pytest tests/test_retrieve_pipeline.py tests/test_rec_dedupe.py tests/test_golden_transcripts.py tests/test_discuss_utils.py tests/test_taste.py \
  tests/test_observability.py tests/test_rec_constraints.py tests/test_list_remove.py \
  tests/test_p0.py tests/test_e2e.py tests/test_find_book.py tests/test_find_book_context.py \
  tests/test_rec_query_decompose.py tests/test_recommend_notes.py tests/test_reranker.py \
  tests/test_onboarding_import.py tests/test_onboarding.py tests/test_list_display.py tests/test_chat_cli_input.py tests/test_read_note_store.py tests/test_read_note_capture.py tests/test_welcome_routing.py \
  tests/test_memory_recommend.py tests/test_paste_import_continuation.py tests/test_list_utils.py tests/test_discuss_guard.py tests/test_telegram_format.py \
  tests/test_whisper_memory.py tests/test_memory_query_routing.py \
  tests/test_discuss_synthesis.py tests/test_recommend_notes.py -q
```

**Discuss synthesis goldens (Phase 5.1C, no live LLM):**

```bash
python scripts/verify_discuss_synthesis.py
```

**CLI routing smoke (Suite 1 heuristics, no Ollama):**

```bash
python scripts/verify_suite1_routing.py
```

**Full suite (all automated guards + M1.68):**

```bash
pytest -q
```

---

## Milestone index (master map)

Use this table for end-to-end replays. Each row links to `TW-REG-###` cases below and/or a **Suite** playbook.

| Milestone | Scope | TW-REG IDs | Manual suite |
|-----------|--------|------------|--------------|
| **M1** — Core graph (log, rec, list, want) | P0 routing, compound actions, list CRUD | 001–006, 020–031, 032–036 | README acceptance |
| **M1.5** — Rec engine | Work dedupe, read-list filter, top-10 pool | 037–039c, 046–049 | — |
| **M1.6** — Hybrid retrieval + query-led rec | Decomposer, why-blurbs, session recs | 062–065, 067–068, 070–078 | **Suite 1–3** |
| **M1.69** — `find_book` + acquisition links | On-demand Libby/Kindle/Audible links | 069 | Suite 1 (pronoun find) |
| **M1.68 P1** — Welcome module | Copy variants (`default`, `returning`, `after_import`) | 094, 101 | — |
| **M1.68 P2** — `read_note` / `want_note` schema | DB columns, batch import persistence | 084, 090, 100 | — |
| **M1.68 P3** — Welcome routing | `hi` / `/start` vs log/find/rec/list | 094–099, 102–103 | **Suite 5** |
| **M1.68 P4–5** — Paste import | Notes checklists, annotated lines, combined sections | 079–093, 104–108 | **Suite 4** |
| **M1.68 P6** — Messy hardening | Prose/numbered paste, Q8 rating, friend provenance, uncertain titles | `tests/test_paste_import_phase6.py` (40 cases) | — |
| **M1.68 P7** — Chat `log_read` notes | Single-line log with because/em-dash/comma/DNF; planner misroute guards | 109–116 | **Suite 7** |
| **M1.68 P8–9** — Whisper API + polish | `render_welcome` variants; memory-first copy; demo script; verify gate | 094, 101, 117, 118 | — |
| **M1.7a P1** — Backlog-first rec + Telegram fixes | Split-paste continuation, HTML welcome, list/discuss/compound routing | 119–127 | **Suite 8** |
| **M1.7a P2** — `reading_events` | Dual-write on log/import; event history in discuss | 128–129 | — |
| **M1.7a P3** — Memory-aware discuss | Saved-list Q&A, compare, DNF reflection, discuss guards | 130–139 | **Suite 9** |
| **M1.696 P4.2** — Friend memory + list footers | Friend rec on redeem, memory queries, routing, list footers | 140–151 | **Suite 10** |
| **M1.7a P5.1** — Discuss synthesis A/B/C | Rich read context, prompt sub-modes, cross-book fit, rec blurb polish | 152–172 | **Suite 11** |
| **M1.9+** — Photo / screenshot ingest (post-playtest) | OCR → preview → Telegram confirm; locked gold + Telegram variants | **[POST_PLAYTEST_REGRESSION.md](./POST_PLAYTEST_REGRESSION.md)** (`PP-PHOTO-###`) | **Suite PP-A** |
| **M1.67** — Oracle deploy | 24/7 Telegram; systemd; VM smoke | — | [M1_67_ORACLE_DEPLOY.md](../docs/M1_67_ORACLE_DEPLOY.md) |
| **M1.68b** — Goodreads CSV | Deferred convenience import | — | — |
| **M1.68 gate** — Cross-milestone regression | Must not break after import work | R1–R8 (below) | Suite 4 step 4H–4I; **Suite 7** |

**Open / deferred (documented, not yet implemented):** TW-REG-008/009 (multi-book log), **M1.68b Goodreads CSV**.

---

## Field glossary

| Field | Meaning |
|-------|---------|
| **id** | Stable case id (`TW-REG-###`) |
| **category** | Bucket for filtering |
| **source** | Where we first saw it |
| **status** | `open` \| `partial` \| `fixed` \| `guard` (pytest/heuristic only, no full e2e) |
| **user_input** | Exact or canonical user message |
| **conversation_context** | Prior turns / last recs (if required) |
| **prerequisites** | DB or env setup |
| **routing_decision** | Expected `action_plan` (+ key `entities`) after intake/heuristics |
| **graph_path** | LangGraph nodes executed |
| **agent_outputs** | Post-routing state (not exact LLM prose unless pinned) |
| **bot_response** | Expected user-visible patterns |
| **observed_failure** | What went wrong (historical; empty if guard-only) |
| **automated_test** | Pytest or script reference |

**Graph paths (canonical):**

- `feedback` — `run_agent` short-circuit; no `intake` graph
- `intake → update` — list, help, log-only, discuss-only (no retrieve)
- `intake → retrieve → recommend → update` — new recommendations
- **Action run order** (in `update`): user-facing `recommend` → `discuss` → `list` → `add_want` → `help`, then backend `log_read`

---

## Category A — Graph routing & action plan

### TW-REG-001 — Single book log (happy path)

| Field | Value |
|-------|-------|
| **source** | README acceptance test; `tests/test_e2e.py::test_us1_add_read_martian` |
| **status** | `fixed` |
| **user_input** | `I finished The Martian, loved it` |
| **routing_decision** | `action_plan`: `["log_read"]`; `entities.title`: The Martian |
| **graph_path** | `intake → update` |
| **agent_outputs** | `read_list` +1; `intent`: add_read |
| **bot_response** | Mentions *Martian*; asks about rec type / genre (e.g. sci-fi) |
| **automated_test** | `test_us1_add_read_martian`, `test_golden_routing` |

---

### TW-REG-002 — Compound read + recommend (ordering)

| Field | Value |
|-------|-------|
| **source** | CLI beta; `tests/test_e2e.py::test_compound_recommend_before_log_read` |
| **status** | `fixed` |
| **user_input** | `I finished The Martian, recommend similar sci-fi` |
| **routing_decision** | `["log_read", "recommend"]` → prioritized `["recommend", "log_read"]` |
| **graph_path** | `intake → retrieve → recommend → update` |
| **agent_outputs** | Rec block before read confirmation in reply; Martian on read_list |
| **bot_response** | Recommendations appear **before** read-list confirmation text |
| **observed_failure** | Earlier: `read_logged_msg` dropped from state — log note missing |
| **automated_test** | `test_compound_recommend_before_log_read`, `test_infer_ishmael_compound_message` |

---

### TW-REG-003 — Read + rec in one message (“recently read Crime and Punishment”)

| Field | Value |
|-------|-------|
| **source** | Terminal curl session (transcript); `app/read_log.py` |
| **status** | `fixed` (routing); `partial` if title not in catalog |
| **user_input** | `I recently read Crime and Punishment and want modern psychological fiction` (or similar compound) |
| **routing_decision** | `["recommend", "log_read"]` or rec-only with heuristic `finished_book` extraction |
| **graph_path** | `intake → retrieve → recommend → update` |
| **agent_outputs** | `finished_book` / regex title → catalog search or custom read note |
| **bot_response** | Prepends logged/read note when matched; then recs |
| **observed_failure** | Was classified **rec only** — Crime and Punishment never hit `read_list` |
| **automated_test** | Heuristic coverage in `read_log`; no dedicated e2e |

---

### TW-REG-004 — Recommend from read history

| Field | Value |
|-------|-------|
| **source** | Telegram beta thread; `tests/test_golden_transcripts.py` |
| **status** | `fixed` |
| **user_input** | `Use my list of read books to recommend new ones.` |
| **conversation_context** | Optional: prior rec thread |
| **routing_decision** | `["recommend"]` — **not** `list` |
| **graph_path** | `intake → retrieve → recommend → update` |
| **agent_outputs** | `wants_rec_from_reading_history` true; taste context from read_list |
| **bot_response** | 1–3 catalog-grounded recs |
| **observed_failure** | Routed to **help** or **list** when planner failed |
| **automated_test** | `test_golden_routing`, `test_use_read_list_to_recommend_*` |

---

### TW-REG-005 — Fresh rec request (not discuss)

| Field | Value |
|-------|-------|
| **source** | `tests/test_golden_transcripts.py` |
| **status** | `guard` |
| **user_input** | `Can you recommend something like Dune?` |
| **routing_decision** | `["recommend"]` |
| **graph_path** | `intake → retrieve → recommend → update` |
| **automated_test** | `test_golden_routing`, `test_fresh_rec_request_still_works` |

---

### TW-REG-006 — Help

| Field | Value |
|-------|-------|
| **source** | `tests/test_golden_transcripts.py`, `test_us5_help` |
| **status** | `fixed` |
| **user_input** | `help` |
| **routing_decision** | `["help"]` |
| **graph_path** | `intake → update` |
| **bot_response** | Contains `TomeWhisperer`; mentions logging finished books |
| **automated_test** | `test_golden_routing`, `test_us5_help` |

---

### TW-REG-007 — Planner malformed JSON (`options` list)

| Field | Value |
|-------|-------|
| **source** | CLI session when 7b planner returned book titles as JSON |
| **status** | `partial` |
| **user_input** | (various rec asks) |
| **routing_decision** | Heuristic fallback → `["recommend", "log_read"]` etc.; **not** empty → help |
| **agent_outputs** | `coerce_plan_payload` marks malformed; `infer_actions_from_message` recovers |
| **observed_failure** | Empty `actions` → default **help** blurb |
| **automated_test** | `test_coerce_malformed_book_list_response`, `test_coerce_legacy_intent_field` |

---

### TW-REG-008 — Multi-book log rejection (Telegram beta) — **OPEN**

| Field | Value |
|-------|-------|
| **source** | Telegram `tg:5988752925`; roadmap P0.1; `test_us6_multi_book_rejected` |
| **status** | `open` (target: P0.1 + D2) |
| **user_input** | Long list logging many reads at once (e.g. Dostoevsky, Camus, Hesse, … in one message) |
| **routing_decision** | **Current:** `multiple_books: true` → help. **Target:** `log_read` batch, no help wall |
| **graph_path** | **Current:** `intake → update` (early help). **Target:** `intake → update` with N× log_read |
| **bot_response** | **Current:** “one book at a time”. **Target:** `All {N} books were added to your read list.` |
| **observed_failure** | Blocks onboarding for power users |
| **automated_test** | `test_us6_multi_book_rejected` (documents **current** behavior) |

---

### TW-REG-009 — Multi-book heuristic (two titles)

| Field | Value |
|-------|-------|
| **source** | `tests/test_e2e.py::test_us6_multi_book_rejected` |
| **status** | `open` (same as TW-REG-008) |
| **user_input** | `I read Dune and The Martian` |
| **routing_decision** | `entities.multiple_books: true` |
| **bot_response** | `one book at a time` (substring) |
| **automated_test** | `test_us6_multi_book_rejected` |

---

## Category B — Discuss vs recommend

### TW-REG-010 — Discuss: philosophical depth on last pick

| Field | Value |
|-------|-------|
| **source** | Greek myths thread; `tests/test_discuss_utils.py` |
| **status** | `fixed` |
| **user_input** | `Does this book dive into the philosophical aspects of the stories or does it just tell them?` |
| **conversation_context** | Last recommendations include *The Greek Myths* |
| **routing_decision** | `["discuss"]` only |
| **graph_path** | `intake → update` (discuss LLM, no retrieve) |
| **automated_test** | `test_philosophical_question_is_discuss_not_help` |

---

### TW-REG-011 — Discuss: “still applicable” (not new rec)

| Field | Value |
|-------|-------|
| **source** | *To a God Unknown* thread; transcript line ~176 |
| **status** | `fixed` |
| **user_input** | `Is this recommendation still applicable for Daoism and Buddhism?` |
| **conversation_context** | Recent bot recs in context |
| **routing_decision** | `["discuss"]` — must **not** trigger `looks_like_new_rec_request` |
| **graph_path** | `intake → update` |
| **observed_failure** | Word “recommendation” matched REC_PHRASES → **new recommend** (wrong book) |
| **automated_test** | `test_still_applicable_is_discuss_not_new_rec`, `test_discuss_about_recommendation_is_not_history_rec` |

---

### TW-REG-012 — Discuss: pages on ordinal pick

| Field | Value |
|-------|-------|
| **source** | `tests/test_golden_transcripts.py`, `test_discuss_utils.py` |
| **status** | `fixed` |
| **user_input** | `The second one. How many pages does it have?` |
| **conversation_context** | `CTX_REC` / `CTX_WITH_RECS` with numbered last recommendations |
| **routing_decision** | `["discuss"]` |
| **automated_test** | `test_golden_routing`, `test_pages_question_about_second_pick_stays_discuss` |

---

### TW-REG-013 — New topic after rejection → recommend (energy evolution)

| Field | Value |
|-------|-------|
| **source** | Hunting Apes thread; transcript ~226; `tests/test_observability.py` |
| **status** | `fixed` |
| **user_input** | `hmm not super interesting. Are there any books that talk about how energy sources shaped human evolution?` |
| **conversation_context** | Last rec: *The Hunting Apes* |
| **routing_decision** | `["recommend"]`; `looks_like_alternate_rec_request` true |
| **graph_path** | `intake → retrieve → recommend → update` |
| **entities** | `rec_want` contains energy / evolution topic (`test_rec_constraints`) |
| **observed_failure** | Routed to **discuss**; bot invented Lieberman / Wrangham titles |
| **automated_test** | `test_energy_followup_routes_recommend`, `test_new_topic_after_rejection_is_recommend_not_discuss`, `test_extract_energy_evolution_topic` |

---

### TW-REG-014 — Golden: energy topic phrasing (routing)

| Field | Value |
|-------|-------|
| **source** | `tests/test_golden_transcripts.py` |
| **status** | `guard` |
| **user_input** | `Are there any books that talk about how energy sources shaped human evolution?` |
| **routing_decision** | `["recommend"]`; not discuss follow-up |
| **automated_test** | `test_golden_routing` |

---

### TW-REG-015 — “More options” / alternate rec after Latin America thread — **OPEN**

| Field | Value |
|-------|-------|
| **source** | Telegram beta (`tg:5988752925`); roadmap P0.2 |
| **status** | `open` |
| **user_input** | Variants: `Can you give me more options?`, `give me another rec`, `something else` after *Early Latin America* (or similar) rec thread |
| **conversation_context** | Recent recommendations on Latin America / narrative history |
| **routing_decision** | **Target:** `["recommend"]`; exclude prior `book_ids_recommended`; carry `rec_want` from thread |
| **graph_path** | **Target:** `intake → retrieve → recommend → update` |
| **observed_failure** | Routed to **help** or wrong mode — breaks natural follow-up |
| **automated_test** | Partial overlap with `looks_like_alternate_rec_request` (energy case only); **no exact “more options” pytest yet** |

---

### TW-REG-016 — Discuss guard: foreign catalog titles

| Field | Value |
|-------|-------|
| **source** | Energy mis-route aftermath; `tests/test_observability.py` |
| **status** | `fixed` (guard); discuss quality still depends on LLM |
| **user_input** | (discuss turn that produced bad reply) |
| **agent_outputs** | `discuss_guard_triggered: true`; foreign titles stripped/replaced |
| **bot_response** | Replacement mentions **catalog** / offers recommend — no Lieberman/Wrangham as facts |
| **observed_failure** | Discuss invented **"The Story of the Human Body"** (Lieberman), **"Catching Fire"** (Wrangham) |
| **automated_test** | `test_discuss_guard_foreign_titles`, `test_apply_discuss_guard_replaces` |

---

## Category C — List management (read / want)

### TW-REG-020 — List read books only

| Field | Value |
|-------|-------|
| **source** | CLI list fix; Telegram beta TW-REG-021; `tests/test_golden_transcripts.py` |
| **status** | `fixed` |
| **user_input** | `List my read books` |
| **routing_decision** | `["list"]`; `list_target`: read |
| **graph_path** | `intake → update` |
| **bot_response** | `*Books You've Read*`; `title by author` lines only — **no** `read_note` text; footer `N books total` (or `Showing 1–100 of N` when >100); say `next read books` for page 2 |
| **automated_test** | `test_golden_routing`, `test_plain_list_still_works`, `tests/test_list_display.py` |

---

### TW-REG-021 — “List books I’ve read” → discuss (Telegram) — **OPEN**

| Field | Value |
|-------|-------|
| **source** | Telegram beta; roadmap P0.3 |
| **status** | `open` |
| **user_input** | `Can you list books I've read?` / `books I've read` |
| **routing_decision** | **Target:** `["list"]` with read target — never discuss-only |
| **observed_failure** | **Discuss** answered from chat memory instead of SQLite read_list |
| **automated_test** | Heuristics overlap TW-REG-020; **no failing e2e for discuss mis-route** |

---

### TW-REG-022 — List want list

| Field | Value |
|-------|-------|
| **source** | README acceptance; CLI `+15559999022`–`+15559999025`; `test_us4_list_want` |
| **status** | `fixed` |
| **user_input** | `list my want list` / `list my want to read books` |
| **routing_decision** | `["list"]`; `list_target`: want or both |
| **bot_response** | `*Your Want List*`; `title by author` only — **no** `want_note` text; pagination same as TW-REG-020 |
| **observed_failure** | `name 'resolve_list_page' is not defined` when listing wants (missing import in `intake.py`) — fixed 2026-06-18 |
| **automated_test** | `test_us4_list_want`, `tests/test_list_display.py` |

---

### TW-REG-023 — Add want by ordinal

| Field | Value |
|-------|-------|
| **source** | README acceptance; `test_us3_add_first_to_want` |
| **status** | `fixed` |
| **user_input** | `add first` |
| **prerequisites** | Prior turn with `book_ids_recommended` logged |
| **routing_decision** | `["add_want"]`; `ordinal`: 1 |
| **graph_path** | `intake → update` |
| **bot_response** | Confirms first book from **last recommendations** added to want list |
| **automated_test** | `test_us3_add_first_to_want`, `test_golden_routing` |

---

### TW-REG-024 — Delete from want list (single + batch)

| Field | Value |
|-------|-------|
| **source** | CLI beta; `app/action_runner.py`, `app/list_remove_utils.py` |
| **status** | `fixed` |
| **user_input** | `remove first from want list` / `delete The Outsider from my want list` / `delete Dune, Siddhartha from my want list` |
| **routing_decision** | `["remove_want"]`; `title` or `book_titles` |
| **graph_path** | `intake → update` |
| **bot_response** | Confirms removal; batch replies list each title removed |
| **automated_test** | `tests/test_list_remove.py`, `tests/test_p0.py` |

---

### TW-REG-025 — Add by title routed to list instead of want — **fixed**

| Field | Value |
|-------|-------|
| **source** | CLI `+15559998888` session: `add The Martian to my wants list` showed empty want + read lists |
| **status** | `fixed` |
| **user_input** | `add The Martian to my wants list` |
| **routing_decision** | `["add_want"]` only — never `["list"]` |
| **graph_path** | `intake → update` |
| **observed_failure** | `ADD_WANT_PHRASES` included `"want list"`; list heuristics won over add |
| **bot_response** | `I've saved *The Martian* to your want list.` |
| **automated_test** | `tests/test_list_remove.py::test_add_martian_to_wants_list_not_list` |

---

### TW-REG-026 — Batch add to want list + duplicate skip

| Field | Value |
|-------|-------|
| **source** | CLI beta parity with read-list batch log |
| **status** | `fixed` |
| **user_input** | `add The Martian, Crime and Punishment to my want list` (comma) OR `add The Martian and Crime and Punishment to my want list` |
| **routing_decision** | `["add_want"]`; exactly **2** titles — not 3 |
| **observed_failure** | Splitting on every `and` broke *Crime and Punishment* into *Crime* + *Punishment* |
| **bot_response** | `All 2 books were added to your want list.` with correct catalog matches |
| **automated_test** | `tests/test_title_list_parse.py` |

---

### TW-REG-026b — Compound title "Crime and Punishment" must not split

| Field | Value |
|-------|-------|
| **source** | CLI: `now add the book Crime and Punishment by Dosetoevsky` → 2 garbage read entries |
| **status** | `fixed` |
| **user_input** | `now add the book Crime and Punishment by Dostoevsky` |
| **routing_decision** | `log_read` or `add_want` with **one** title — never 2-book batch from internal `and` |
| **bot_response** | One *Crime and Punishment* entry (catalog match when possible) |
| **automated_test** | `tests/test_title_list_parse.py::test_crime_and_punishment_stays_one_title` |

---

### TW-REG-027 — Case-insensitive delete from read list

| Field | Value |
|-------|-------|
| **source** | CLI: `delete call me Ishmael` failed when catalog title is `Call Me Ishmael` |
| **status** | `fixed` |
| **user_input** | `delete call me ishmal, Crime and Punishment from my read list` (any casing) |
| **routing_decision** | `["remove_read"]` |
| **bot_response** | Matches normalized title keys; small typos tolerated (~88% similarity) |
| **automated_test** | `tests/test_list_remove.py::test_case_insensitive_delete_match` |

---

### TW-REG-028 — Batch delete must not trigger log_read

| Field | Value |
|-------|-------|
| **source** | CLI: multi-title delete misrouted to batch log |
| **status** | `fixed` |
| **user_input** | `delete Dune, God Emperor of Dune, and The Martian from my read list` |
| **routing_decision** | `["remove_read"]` — not `log_read` |
| **automated_test** | `tests/test_list_remove.py::test_batch_delete_not_multi_book_log` |

---

### TW-REG-029 — Read/want list: no duplicate adds

| Field | Value |
|-------|-------|
| **source** | CLI: misrouted add re-logged God Emperor of Dune |
| **status** | `fixed` |
| **user_input** | Re-log or re-add a title already on read or want list |
| **bot_response** | `*Title* is already on your read/want list.` — no DB duplicate |
| **automated_test** | `store.add_to_read_list` / `add_to_want_list` return bool; batch paths skip |

---

### TW-REG-030 — Implicit rec: no weak-match apology for taste-based ask

| Field | Value |
|-------|-------|
| **source** | CLI: `What should I read next?` opened with “I didn't find a strong match…” |
| **status** | `fixed` |
| **user_input** | `What book should I read next based on my completed list?` |
| **agent_outputs** | `weak_match: false` when `rec_want` is generic read-history/taste |
| **bot_response** | Intro ties to reading history directly — no catalog apology |
| **automated_test** | `tests/test_list_remove.py::test_generic_rec_want_not_weak_match` |

---

### TW-REG-031 — “Why …?” after recommendations → discuss

| Field | Value |
|-------|-------|
| **source** | CLI beta round 2 |
| **status** | `fixed` |
| **user_input** | `Why did you recommend the first book? What specific skill might I learn?` |
| **prerequisites** | Recent recommendations in `conversation_context` |
| **routing_decision** | `["discuss"]` — not `recommend` |
| **graph_path** | `intake → update` (discuss stream, no retrieve) |
| **bot_response** | Explains prior pick from catalog blurbs; no new book search |
| **automated_test** | `tests/test_list_remove.py::test_why_routes_to_discuss` |

---

## Category D — Read logging & personalization

### TW-REG-032 — Also read Sapiens (log_read heuristic)

| Field | Value |
|-------|-------|
| **source** | `tests/test_discuss_utils.py` |
| **status** | `guard` |
| **user_input** | `I have also read Sapiens` |
| **routing_decision** | `["log_read"]`; title Sapiens |
| **automated_test** | `test_also_read_sapiens_triggers_log_read` |

---

### TW-REG-033 — Sapiens + recommend (custom read + rec note)

| Field | Value |
|-------|-------|
| **source** | 500-book sample session; transcript ~107 |
| **status** | `fixed` |
| **user_input** | Compound: finished Sapiens + ask for similar (exact wording from session) |
| **prerequisites** | Sapiens may be **absent** from catalog → `read_list_custom` |
| **agent_outputs** | `read_logged_msg` prepended to rec reply |
| **observed_failure** | State dropped `read_logged_msg`; silent fail when not in catalog |
| **automated_test** | Partial via e2e patterns; custom read in `store` |

---

### TW-REG-034 — Pending author disambiguation

| Field | Value |
|-------|-------|
| **source** | `tests/test_pending.py` |
| **status** | `fixed` |
| **user_input** | `Yuval Noah Harari` (while `pending_log_read` for Sapiens) |
| **prerequisites** | `profile_json.pending_log_read` with candidates |
| **routing_decision** | Resolves pending → `log_read` even if planner returns parse_fail |
| **bot_response** | Mentions Sapiens; not generic help |
| **automated_test** | `test_pending_author_completes_log_read`, `test_resolve_author_name` |

---

### TW-REG-035 — Similar sci-fi from read taste

| Field | Value |
|-------|-------|
| **source** | `tests/test_e2e.py::test_us2_similar_scifi_rec` |
| **status** | `fixed` |
| **user_input** | `similar sci-fi` |
| **prerequisites** | *The Martian* on read_list |
| **graph_path** | `intake → retrieve → recommend → update` |
| **agent_outputs** | `book_ids` from catalog; valid IDs only |
| **bot_response** | Names known sample titles; no raw Amazon spam unless requested |
| **automated_test** | `test_us2_similar_scifi_rec` |

---

### TW-REG-036 — Vector search excludes read books

| Field | Value |
|-------|-------|
| **source** | `tests/test_e2e.py::test_us8_vector_search_excludes_read` |
| **status** | `fixed` |
| **prerequisites** | Books 1–2 on read_list |
| **agent_outputs** | retrieve `exclude_ids` includes read ids |
| **automated_test** | `test_us8_vector_search_excludes_read` |

---

### TW-REG-037 — Open-ended rec from read history (M1.5)

| Field | Value |
|-------|-------|
| **source** | CLI beta `+15559998888`; M1.5 retrieve pipeline |
| **status** | `fixed` |
| **user_input** | `Give me my next best book recommendation` |
| **prerequisites** | Read list with 3+ catalog books (e.g. Book Thief, Crime and Punishment, Siddhartha) |
| **graph_path** | `intake → retrieve → recommend → update` |
| **agent_outputs** | `candidate_books` non-empty; `book_ids_recommended` length 1–3; all ids from top-10 pool |
| **bot_response** | 1–3 book picks with blurbs; **not** “not finding good matches”; **no** read-list titles |
| **observed_failure** | Pre-M1.5: empty candidates when all top-10 were read-book editions |
| **automated_test** | `tests/test_retrieve_pipeline.py::test_pipeline_never_empty_when_unread_matches_exist` |

---

### TW-REG-038 — No duplicate work in one recommendation (M1.5)

| Field | Value |
|-------|-------|
| **source** | CLI beta; duplicate Book Thief picks |
| **status** | `fixed` |
| **user_input** | Open-ended or topic rec |
| **graph_path** | `intake → retrieve → recommend → update` |
| **agent_outputs** | At most one catalog row per normalized work title in reply |
| **bot_response** | No two picks with same title/work (e.g. two Book Thief editions) |
| **automated_test** | `tests/test_rec_dedupe.py`, `tests/test_retrieve_pipeline.py::test_dedupe_pool_by_work_keeps_best_rated` |

---

### TW-REG-039 — Read-list book never recommended (any edition) (M1.5)

| Field | Value |
|-------|-------|
| **source** | CLI beta; Book Thief on read list still recommended |
| **status** | `fixed` |
| **prerequisites** | *The Book Thief* on read_list |
| **user_input** | `recommend my next read` |
| **graph_path** | `intake → retrieve → recommend → update` |
| **agent_outputs** | No recommended id matches read work by title or id |
| **bot_response** | Reply titles do not include any edition of read-list works |
| **automated_test** | `tests/test_retrieve_pipeline.py::test_pipeline_excludes_read_works_before_top_k` |

---

### TW-REG-039b — Search query omits read titles (M1.5)

| Field | Value |
|-------|-------|
| **source** | M1.5 P1.4b design |
| **status** | `fixed` |
| **agent_outputs** | `build_retrieve_query` uses genres/authors only in `search_summary`; titles remain in LLM `read_taste_summary` |
| **automated_test** | `tests/test_retrieve_pipeline.py::test_build_retrieve_query_omits_read_titles` |

---

### TW-REG-039c — LLM picks only from pruned top 10 (M1.5)

| Field | Value |
|-------|-------|
| **source** | M1.5 P1.4d |
| **status** | `fixed` |
| **agent_outputs** | Recommend LLM `valid_ids` = retrieve `candidate_books` (max 10); invalid ids rejected |
| **bot_response** | LLM may pick 1–3 diverse ids from pool (not deterministic top 3) |
| **automated_test** | `app/llm.py` validate_ids; manual CLI rec |

---

## Category E — Content quality & grounding

### TW-REG-040 — Weak match: energy ask vs cooking/evolution mismatch

| Field | Value |
|-------|-------|
| **source** | `tests/test_observability.py` |
| **status** | `guard` |
| **user_input** | (recommend turn) `Books about how energy sources shaped human evolution` |
| **agent_outputs** | `weak_match: true` when top candidate is weak (e.g. Wrangham / cooking) |
| **bot_response** | **Target:** honest disclaimer that catalog match is weak |
| **automated_test** | `test_weak_match_energy_topic` |

---

### TW-REG-041 — Strong match: energy civilization

| Field | Value |
|-------|-------|
| **source** | `tests/test_observability.py` |
| **status** | `guard` |
| **agent_outputs** | `weak_match: false` when candidate clearly on-topic |
| **automated_test** | `test_weak_match_strong_hit` |

---

### TW-REG-042 — Intro paragraph vs book_ids mismatch (Fifth Business / Behódolás)

| Field | Value |
|-------|-------|
| **source** | CLI terminal session; transcript ~115 |
| **status** | `partial` |
| **user_input** | (biographical / historical fiction rec request) |
| **agent_outputs** | **Failure mode:** `reasoning`/`intro` names title A; `book_ids` lists title B |
| **bot_response** | Numbered list must match **book_ids** only; prose must not contradict list |
| **observed_failure** | Paragraph praised *Fifth Business*; list showed *Behódolás* |
| **automated_test** | None (LLM format drift) |

---

### TW-REG-043 — Duplicate Camus rec (*Stranger* / *Outsider*) — **OPEN**

| Field | Value |
|-------|-------|
| **source** | Telegram beta; roadmap quality |
| **status** | `open` |
| **user_input** | Follow-up rec thread after Camus-related picks |
| **agent_outputs** | **Target:** dedupe by work/author; exclude last `book_ids_recommended` |
| **observed_failure** | Repeated essentially same Camus title in consecutive recs |
| **automated_test** | None |

---

### TW-REG-044 — Discuss: Bolivar / off-list named book — **OPEN**

| Field | Value |
|-------|-------|
| **source** | Telegram beta; roadmap P0.5 |
| **status** | `open` |
| **user_input** | Compare or ask about **Bolivar** (or other title **not** in last rec set) during discuss |
| **routing_decision** | **Target:** redirect to `recommend` with `rec_want` (search-like picks), not free-form invent |
| **observed_failure** | Thin discuss or hallucination; Bolivar not in catalog hurts rec quality |
| **automated_test** | None |

---

### TW-REG-045 — Catalog miss: custom read only

| Field | Value |
|-------|-------|
| **source** | Telegram beta; Crime and Punishment / Bolivar not in catalog |
| **status** | `partial` |
| **user_input** | Log or mention title absent from `books` table |
| **agent_outputs** | `read_list_custom` entry; weaker retrieve signal |
| **bot_response** | Acknowledges not in catalog / noted for taste |
| **observed_failure** | Rec quality suffers for off-catalog anchors |
| **automated_test** | `test_us7_unknown_book_fallback` (generic obscure title) |

---

## Category F — Feedback & observability

### TW-REG-050 — User feedback: wrong / bad rec

| Field | Value |
|-------|-------|
| **source** | `tests/test_observability.py`; README observability |
| **status** | `fixed` |
| **user_input** | `wrong` or `bad rec` |
| **routing_decision** | `action_plan`: `["feedback"]` — early exit |
| **graph_path** | `feedback` (no full graph) |
| **agent_outputs** | `user_feedback` on previous interaction row |
| **bot_response** | Short acknowledgment |
| **automated_test** | `test_detect_feedback_wrong` |

---

## Category G — Performance & infra (smoke)

### TW-REG-060 — Per-turn latency logged

| Field | Value |
|-------|-------|
| **source** | `app/graph.py`; README metrics |
| **status** | `fixed` |
| **agent_outputs** | `interactions.latency_ms`, `node_timings_ms` (context, intake, retrieve, recommend, update) |
| **automated_test** | Manual: `sqlite3` / `scripts/review_interactions.py` / dashboard |

---

### TW-REG-061 — Telegram user id namespace

| Field | Value |
|-------|-------|
| **source** | Telegram migration |
| **status** | `fixed` |
| **prerequisites** | `phone` = `tg:{chat_id}` |
| **automated_test** | `tests/test_telegram.py` |

---

## Summary matrix

| Status | Count | Action |
|--------|-------|--------|
| **open** | 5 | TW-REG-008/009, 015, 021, 043, 044 |
| **partial** | 5+ | TW-REG-003, 007, 042, 045, 075 (catalog) |
| **fixed** | 60+ | Includes TW-REG-070–078 (Suite 1/2), TW-REG-079–116 (M1.68 Phases 1–7) |
| **guard** | 15+ | Heuristic/unit only — add e2e where marked |

---

## Planned cases (do NOT add until observed)

These are in `docs/PRODUCT_ROADMAP.md` but **not** yet real test rows:

- Taste pillar auto-extract — after P1.1  
- Full regression YAML runner — after cases stabilize  
- Catalog backfill auto vs manual queue — after P1.2  
- **Decomposer region extraction hygiene** — `setting_regions` blob duplicates full query text (noisy BM25); post–friend-test — see `docs/PRODUCT_ROADMAP.md` § M1.6 validation backlog  
- **Niche catalog coverage gaps** — thin Asia rom-com / Latin America thriller in 15k OL; expand catalog after friend testing validates use cases (M1.75d+ / `missing_books`)  

- **Q8 sentiment→rating matrix** — implemented M1.68 Phase 6 (`app/paste_import.py`); chat path Phase 7 (`app/read_log.py`)

When implemented, add a new `TW-REG-###` with `source: post-implementation verification` and link the pytest.

---

## Changelog

| Date | Change |
|------|--------|
| 2026-05-26 | Initial catalog from Telegram beta (`tg:5988752925`), CLI transcripts, and `tests/*` |
| 2026-05-26 | Added TW-REG-024–031: batch remove/add, want-list routing fix, case-insensitive delete, duplicates, weak-match intro, why→discuss |
| 2026-05-26 | **M1.5 shipped:** TW-REG-037–039c retrieve pipeline (work dedupe, filter-before-top-k, diverse top 10, LLM locked to pool) |
| 2026-05-26 | **Session rec layer:** TW-REG-046–049 refined rec routing, session prior exclusion, work_match anthology dedupe, min 2 picks |
| 2026-06-18 | **CLI playtest fixes:** TW-REG-062–065 (title split, rec refinement routing, follow-up voice, why+named-title discuss) |
| 2026-06-18 | **Suite 1/2 playtest:** TW-REG-070–078 — discuss ordinal focus → pronoun find_book; pick format Q→discuss; book N→discuss; query-led explain; my-reads anchor fix; rec streaming; manual suites in Category H |
| 2026-06-18 | **M1.68 Phase 4 playtest:** TW-REG-079–093 + Suite 4 — iPhone Notes import (read/want/combined), checklist parsing, custom want rows, notes capture, list pagination, intake routing fixes; CLI `+15559999020`–`+15559999025` |
| 2026-06-25 | **M1.68 restructure:** Phase 6 = messy import hardening (not Goodreads); Goodreads → **M1.68b** deferred; welcome copy memory-first; aligns with D21 |
| 2026-06-29 | **M1.7a Phase 1 + Telegram:** TW-REG-119–127 + **Suite 8** — split-paste section memory, HTML welcome bold, want-only list, compound mood rec, discuss guard, backlog-first rec; `scripts/wipe_user_data.py` |
| 2026-07-02 | **M1.7a Phase 2–3:** TW-REG-128–139 + **Suite 9** — `reading_events`, memory discuss, compare bare titles, DNF reflection, want-paste intro, discuss guard hardening; `tests/test_playtest_regressions.py`, `tests/test_memory_discuss.py` |
| 2026-06-18 | **M1.68 post-polish:** import paragraph formatting; TW-REG-118 duplicate-title fix (`Deep Learning` vs `Understanding Deep Learning`); `verify_m168_phase89.py` |
| 2026-06-18 | **M1.67 plan:** [M1_67_ORACLE_DEPLOY.md](../docs/M1_67_ORACLE_DEPLOY.md) — Oracle 24/7 Telegram |
| 2026-06-18 | **M1.68 Phases 8–9:** memory-first welcome/help; whisper API docs; Suite 6; TW-REG-117; [M1_7_DEMO_SCRIPT.md](../docs/M1_7_DEMO_SCRIPT.md) |
| 2026-06-18 | **M1.68 Phase 7 playtest:** TW-REG-109–116 + Suite 7 — chat `log_read` `read_note` capture |

---

### TW-REG-046 — Refined rec routes to recommend + retrieve

| Field | Value |
|-------|-------|
| **source** | CLI: Alchemist/Siddhartha narrative approach follow-up |
| **status** | `fixed` |
| **input** | `Can you recommend something closer to The Alchemist's and Siddhartha's narrative approach…` |
| **expected** | `recommend` action, fresh retrieve, 2–3 picks — NOT discuss-only |
| **automated_test** | `tests/test_refined_rec_routing.py` |

---

### TW-REG-047 — Session excludes all prior recommended works

| Field | Value |
|-------|-------|
| **source** | CLI: "give me more options" after Chekhov repeat |
| **status** | `fixed` |
| **expected** | All prior `book_ids_recommended` excluded by work/title, not just last turn |
| **automated_test** | `tests/test_rec_dedupe.py::test_finalize_excludes_prior_session_recs`, `tests/test_retrieve_pipeline.py::test_pipeline_excludes_prior_recommended_works` |

---

### TW-REG-048 — Anthology title variants = one work

| Field | Value |
|-------|-------|
| **source** | CLI: Selected Stories vs Selected Stories of Anton Chekhov |
| **status** | `fixed` |
| **expected** | `normalize_work_key` / `titles_refer_to_same_work` merge collection stems + `of Author` |
| **automated_test** | `tests/test_work_match.py` |

---

### TW-REG-049 — Recommend path targets 2–3 picks

| Field | Value |
|-------|-------|
| **source** | CLI: refined rec returned only 1 book via discuss path |
| **status** | `fixed` |
| **expected** | `finalize_recommendation_ids` backfills to min 2 when candidates allow |
| **automated_test** | `tests/test_rec_dedupe.py::test_backfill_min_two_picks` |

---

### TW-REG-062 — Comma list splits trailing "X and Y" into two books

| Field | Value |
|-------|-------|
| **source** | CLI playtest 2026-06-18: batch read log |
| **status** | `fixed` |
| **user_input** | `…Inferno and Ishmael. What should I read next?` (after comma-separated titles) |
| **routing_decision** | `log_read` with two titles: *Inferno*, *Ishmael* — not one combined title |
| **bot_response** | Read list shows two separate entries |
| **automated_test** | `tests/test_title_list_parse.py::test_comma_list_splits_trailing_and_pair` |

---

### TW-REG-063 — Rec refinement ("more psychologically driven") → recommend, not discuss

| Field | Value |
|-------|-------|
| **source** | CLI playtest 2026-06-18 |
| **status** | `fixed` |
| **user_input** | `Can you give me a recommendation that is more psychologically driven?` |
| **prerequisites** | Prior recommendations in context |
| **routing_decision** | `["recommend"]`; `exclude_prior_recommendations: true` |
| **graph_path** | `intake → retrieve → recommend → update` |
| **bot_response** | Shows "Searching the catalog…"; new catalog picks — NOT discuss of read-list books |
| **automated_test** | `tests/test_refined_rec_routing.py::test_rec_refinement_*` |

---

### TW-REG-064 — Recommendation follow-up uses second-person voice

| Field | Value |
|-------|-------|
| **source** | CLI playtest 2026-06-18 |
| **status** | `fixed` |
| **user_input** | (any recommend turn) |
| **bot_response** | Ends with second-person invite, e.g. *"If you want me to tell you more about a specific pick, just say which number…"* — NOT *"Tell me more about #1?"* |
| **automated_test** | `tests/test_capabilities.py::test_default_follow_up_second_person` |

---

### TW-REG-065 — "Why do you think I'll like [title]?" → discuss (named pick)

| Field | Value |
|-------|-------|
| **source** | CLI playtest 2026-06-18 |
| **status** | `fixed` |
| **user_input** | `Why do you think I'll like The Time Traveler's Wife?` |
| **prerequisites** | Title may or may not be in last rec set |
| **routing_decision** | `["discuss"]` — never redirect to `recommend` via `like (title)` extraction |
| **graph_path** | `intake → update` (no retrieve) |
| **bot_response** | Explains reasoning about the named pick; 2–3 picks only if user asked for new recs |
| **automated_test** | `tests/test_refined_rec_routing.py::test_why_like_named_book_*` |

---

### TW-REG-066 — "list my read books" must not log reads (planner flake)

| Field | Value |
|-------|-------|
| **source** | CLI playtest 2026-06-18 (`+15559999991`) |
| **status** | `fixed` |
| **user_input** | `list my read books` |
| **prerequisites** | Read list already populated; optional pending author disambiguation |
| **routing_decision** | `["list"]` only — never `log_read` |
| **bot_response** | `*Books You've Read*` list — not "Added 1 book(s)…" |
| **observed_failure** | Ollama planner sometimes returned `log_read` for *The Midnight Library* from context |
| **automated_test** | intake early-return for `looks_like_list_request` |

---

### TW-REG-067 — Adult read list must not surface juvenile picks

| Field | Value |
|-------|-------|
| **source** | CLI playtest 2026-06-18; Gemini review |
| **status** | `fixed` (retrieve gate); catalog re-tag ongoing |
| **user_input** | Compound log + `What should I read next?` after dystopian/literary reads |
| **bot_response** | No picture books / early chapter books (e.g. *What Grandmas Do Best*, *My Weird School*) |
| **automated_test** | `tests/test_audience_filter.py` |

---

### TW-REG-068 — Every rec pick MUST include personalized why-section (P0)

| Field | Value |
|-------|-------|
| **source** | CLI playtest 2026-06-18; user feedback |
| **status** | `fixed` |
| **user_input** | Any recommend turn with read history |
| **bot_response** | Each numbered pick includes `**Why I think you'll like this:**` tied to read list/taste, plus `**About this book:**` from catalog |
| **observed_failure** | Rerank-locked explain stream returned catalog-only descriptions |
| **automated_test** | `tests/test_recommend_notes.py`; stream rerenders when why-section missing (`test_reranker.py`) |
| **do_not_regress** | `app/recommend_notes.py` module docstring + `ensure_why_blurb()` |

---

### TW-REG-069 — `find_book` route returns grouped acquisition links (P0)

| Field | Value |
|-------|-------|
| **source** | M1.69 implementation 2026-06-18 |
| **status** | `fixed` |
| **user_input** | `help me find The Martian` / `where can I get #2?` |
| **bot_response** | Grouped links: Free/library · Buy/ebooks · Audiobooks; prototype disclaimer; **no** links auto-appended on recommend replies |
| **automated_test** | `tests/test_find_book.py`, `tests/test_acquisition_links.py` |

---

## Category I — M1.68 onboarding & import (Phases 1–7)

Covers welcome (P1/P3), `read_note`/`want_note` store (P2), paste import (P4–6), and chat `log_read` note capture (P7). **TW-REG-094–116** + **TW-REG-079–093**; cross-refs **TW-REG-004**, **020**, **022**. CLI playtest phones: `+15559999020`–`+15559999025` (2026-06-18); `+15559999311`–`+15559999325` (2026-06-18 Phase 7).

### Suite 5 — Welcome & first contact (M1.68 Phase 3)

**Setup:** Fresh phone (no prior interactions, no reads).

| Step | User says | Expected route | Pass criteria |
|------|-----------|----------------|---------------|
| 5A | `hi` | `welcome` | Full capability menu (Import, **Decide**, Discuss, Find, Whisper) |
| 5B | `/start` or `/start@TomeWhispererBot` | `welcome` | Same as 5A; `onboarding_welcome_sent_at` set in profile |
| 5C | `I finished The Martian` (same session, fresh phone) | `log_read` | **Not** welcome — book logged |
| 5D | `help me find Dune` (fresh phone) | `find_book` | Acquisition links — **not** welcome |
| 5E | `what should I read next?` (cold start, empty reads) | `recommend` | Rec picks — **not** welcome or discuss |
| 5F | `books I've read` (empty DB) | `list` | Empty read list; titles only — no notes |
| 5G | `/start` (returning user, welcome already sent) | `welcome` (`returning`) | Short ack: `Welcome back — paste a list…` |
| 5H | `hi` (returning user) | planner path | **Not** welcome again — normal planner |

**Automated guards:** `tests/test_welcome_routing.py`, `tests/test_onboarding.py`

---

### M1.68 cross-milestone regression gate (run after any import change)

From `docs/M1_68_ONBOARDING.md` § Regression suite — maps to existing TW-REG cases:

| # | Scenario | User input | Expected | TW-REG |
|---|----------|------------|----------|--------|
| R1 | Compound log + rec | `I finished Dune. What should I read next?` | `log_read` + `recommend`; Dune `read_note` NULL | 002, 091, 114 |
| R2 | Discuss after rec | `Why the first one?` | `discuss` | 031, 010 |
| R3 | find_book | `help me find The Martian` | Grouped acquisition links | 069, 098 |
| R4 | add_want ordinal | After rec → `add first` | Want list +1 | 023 |
| R5 | List commands | `want list`, `books I've read` | Titles only — **no notes** | 020, 022, 084 |
| R6 | Pending log_read | Ambiguous title → author reply | Completes `log_read` | 034 |
| R7 | remove read/want | `remove Dune from read list` | Row removed | 024, 027 |
| R8 | Chat log_read notes | Single-line log with reason (Suite 7) | `read_note` in DB; not in list reply | 109–116 |

---

### TW-REG-094 — Fresh user `hi` → welcome capability menu (M1.68 P3)

| Field | Value |
|-------|-------|
| **category** | Onboarding · welcome |
| **source** | M1.68 Phase 3 matrix; CLI `+15559999025`; `tests/test_welcome_routing.py` |
| **status** | `fixed` |
| **user_input** | `hi` |
| **prerequisites** | Fresh phone; no prior interactions |
| **routing_decision** | `["welcome"]`; `welcome_variant`: `default` |
| **graph_path** | `intake → update` |
| **bot_response** | Menu lists **Import**, **Decide**, Discuss, Find, **Whisper**; mentions **reading memory** |
| **agent_outputs** | `onboarding_welcome_sent_at` set after reply |
| **automated_test** | `test_intake_routes_hi_to_welcome`, `test_run_welcome_default_marks_sent` |

---

### TW-REG-095 — `/start` on Telegram normalizes to welcome (M1.68 P3)

| Field | Value |
|-------|-------|
| **category** | Onboarding · welcome |
| **source** | M1.68 Phase 3; `tests/test_welcome_routing.py` |
| **status** | `fixed` |
| **user_input** | `/start` or `/start@TomeWhispererBot` |
| **routing_decision** | `["welcome"]` on fresh user |
| **bot_response** | Full capability menu (same as TW-REG-094) |
| **automated_test** | `test_is_start_command`, `test_normalize_telegram_start` |

---

### TW-REG-096 — Returning user `/start` → short welcome ack (M1.68 P3)

| Field | Value |
|-------|-------|
| **category** | Onboarding · welcome |
| **source** | M1.68 Phase 3; `tests/test_welcome_routing.py` |
| **status** | `fixed` |
| **user_input** | `/start` |
| **prerequisites** | `onboarding_welcome_sent_at` already in profile |
| **routing_decision** | `["welcome"]`; `welcome_variant`: `returning` |
| **bot_response** | `Welcome back — paste a list, ask for a recommendation, or say *help* for more.` |
| **automated_test** | `test_intake_returning_start_short_ack`, `test_run_welcome_returning_is_short` |

---

### TW-REG-097 — Returning user `hi` does not re-show welcome (M1.68 P3)

| Field | Value |
|-------|-------|
| **category** | Onboarding · welcome |
| **source** | M1.68 Phase 3 exit criteria |
| **status** | `fixed` |
| **user_input** | `hi` |
| **prerequisites** | Returning user (`welcome_sent` flag set) |
| **routing_decision** | Planner path — **not** `welcome` |
| **automated_test** | `test_resolve_welcome_returning_hi_falls_through`, `test_intake_returning_hi_uses_planner` |

---

### TW-REG-098 — `help me find Dune` beats welcome on fresh phone (M1.68 P3)

| Field | Value |
|-------|-------|
| **category** | Onboarding · routing priority |
| **source** | M1.68 Phase 3; `tests/test_welcome_routing.py` |
| **status** | `fixed` |
| **user_input** | `help me find Dune` |
| **prerequisites** | Fresh phone |
| **routing_decision** | `["find_book"]` — **not** `welcome` |
| **automated_test** | `test_intake_find_book_not_welcome` |

---

### TW-REG-099 — `I finished The Martian` beats welcome on fresh phone (M1.68 P3)

| Field | Value |
|-------|-------|
| **category** | Onboarding · routing priority |
| **source** | M1.68 Phase 3; `tests/test_welcome_routing.py` |
| **status** | `fixed` |
| **user_input** | `I finished The Martian` |
| **prerequisites** | Fresh phone |
| **routing_decision** | `["log_read"]` — **not** `welcome` |
| **automated_test** | `test_intake_finished_book_not_welcome` |

---

### TW-REG-100 — `read_note` / `want_note` persisted on catalog + custom rows (M1.68 P2)

| Field | Value |
|-------|-------|
| **category** | Onboarding · store |
| **source** | M1.68 Phase 2; annotated import playtest |
| **status** | `fixed` |
| **user_input** | Import paste with per-line notes |
| **agent_outputs** | `read_note` / `want_note` columns populated on catalog + custom rows |
| **bot_response** | List commands show **titles only** |
| **automated_test** | `tests/test_read_note_store.py` |

---

### TW-REG-101 — `after_import` confirmation template (M1.68 P1)

| Field | Value |
|-------|-------|
| **category** | Onboarding · copy |
| **source** | M1.68 Phase 1; live import sessions `+15559999022`–`+15559999025` |
| **status** | `fixed` |
| **bot_response** | `Added N book(s)…`; optional custom-catalog line; `Saved personal notes on N books.`; optional parsed/skipped counts |
| **automated_test** | `tests/test_onboarding.py::test_after_import_delegates_to_confirmation` |

---

### Suite 4 — Import & list (M1.68 Phases 4–5)

**Setup:** Fresh phone per session or clear lists between major paste tests.

| Step | User says / pastes | Expected route | Pass criteria |
|------|-------------------|----------------|---------------|
| 4A | `Dune`<br>`The Martian`<br>`Project Hail Mary` | `import_reads` | 3 on read list; count confirmation |
| 4B | `To read: Dune, Hyperion, Foundation` | `import_wants` | 3 on want list (catalog or custom) |
| 4C | `WANT TO READ` + 5× `- [ ] Title by Author` | `import_wants` | 5 want rows; **no** spurious `TO READ` title |
| 4D | `HAVE READ` + 5× `- [x] Title by Author` (some with `- note`) | `import_reads` | Titles clean; notes saved; not shown on list |
| 4E | `HAVE READ` + `[x]` lines + `WANT TO READ` + `[ ]` lines in **one message** | `import_both` | Both lists updated; dual confirmation in one reply |
| 4F | `list my read books` after 40+ reads | `list` | Pagination footer; `N books total` |
| 4G | `list my want list` / `list my want to read books` | `list` | Want titles only; no `resolve_list_page` error |
| 4H | `I finished Dune. What should I read next?` | `log_read` + `recommend` | **Not** paste import |
| 4I | `Use my list of read books to recommend new ones` | `recommend` | Recs grounded in imported reads (TW-REG-004) |
| 4J | `What should I read next?` after 40+ reads imported | `recommend` | History-based picks (CLI `+15559999025` after import) |
| 4K | `import_both` then list read + want | `list` | Counts match import; titles only |

**Automated guards:** `tests/test_onboarding_import.py`, `tests/test_list_display.py`, `tests/test_chat_cli_input.py`, `tests/test_read_note_store.py`, `tests/test_welcome_routing.py`

---

### TW-REG-079 — Plain multiline read paste (titles only)

| Field | Value |
|-------|-------|
| **category** | Import · onboarding |
| **source** | M1.68 Phase 4 spec; `tests/test_onboarding_import.py` |
| **status** | `fixed` |
| **user_input** | `Dune`<br>`The Martian`<br>`Project Hail Mary` |
| **routing_decision** | `["import_reads"]` |
| **graph_path** | `intake → update` |
| **bot_response** | `Added 3 book(s) to your read list.` |
| **automated_test** | `test_intake_routes_multiline_paste_to_import_reads`, `test_run_import_reads_logs_catalog_books` |

---

### TW-REG-080 — Want-keyword comma paste

| Field | Value |
|-------|-------|
| **category** | Import · onboarding |
| **source** | M1.68 Phase 4; `tests/test_onboarding_import.py` |
| **status** | `fixed` |
| **user_input** | `To read: Dune, Hyperion, Foundation` |
| **routing_decision** | `["import_wants"]`; `import_target`: want |
| **bot_response** | Books on want list; count confirmation |
| **automated_test** | `test_intake_routes_want_paste_to_import_wants` |

---

### TW-REG-081 — iPhone checklist `[x]` strips prefix from title

| Field | Value |
|-------|-------|
| **category** | Import · parsing |
| **source** | CLI `+15559999020`–`+15559999022`: `- [x] Fahrenheit 451 by Ray Bradbury` saved as `*[x] Fahrenheit 451*` |
| **status** | `fixed` |
| **user_input** | `- [x] Fahrenheit 451 by Ray Bradbury`<br>`- [x] Dune by Frank Herbert` |
| **routing_decision** | `["import_reads"]` |
| **bot_response** | Titles stored **without** `- [x]` / checkbox cruft |
| **observed_failure** | Checkbox text included in `read_list_custom.title` |
| **automated_test** | `test_parse_plain_import_strips_iphone_checklist` |

---

### TW-REG-082 — Want list accepts non-catalog titles (`want_list_custom`)

| Field | Value |
|-------|-------|
| **category** | Import · want list |
| **source** | CLI `+15559999020`: want paste returned `I couldn't match those titles in my catalog` |
| **status** | `fixed` |
| **user_input** | `Want to read:` + multiline custom titles (e.g. `Obscure Indie Novel XYZ`) |
| **routing_decision** | `["import_wants"]` |
| **bot_response** | `weren't in my catalog but I saved them anyway` |
| **observed_failure** | `batch_add_wants` only added catalog matches |
| **automated_test** | `test_run_import_wants_adds_custom_titles` |

---

### TW-REG-083 — Section headers not imported as book titles

| Field | Value |
|-------|-------|
| **category** | Import · parsing |
| **source** | CLI `+15559999021`–`+15559999022`: `WANT TO READ` header became book `TO READ` |
| **status** | `fixed` |
| **user_input** | `WANT TO READ` + checklist lines |
| **routing_decision** | `["import_wants"]` |
| **bot_response** | No row titled `TO READ` or `Want to read` on want list |
| **observed_failure** | `_WANT_IMPORT_PREFIX_RE` stripped only `WANT ` leaving `TO READ` as a title |
| **automated_test** | `test_parse_plain_import_skips_want_to_read_section_header`, `test_parse_plain_import_skips_to_read_checklist_subheader` |

---

### TW-REG-084 — Annotated read paste saves `read_note` (not shown in list)

| Field | Value |
|-------|-------|
| **category** | Import · notes |
| **source** | CLI `+15559999022`–`+15559999025`: `HAVE READ` + `- [x] Title by Author - long note` |
| **status** | `fixed` |
| **user_input** | Multiline checklist with per-line notes after em-dash or `Title by Author - note` |
| **routing_decision** | `["import_reads"]` or `["import_both"]` |
| **bot_response** | `Saved personal notes on N books.`; `list my read books` shows **title by author only** |
| **observed_failure** | Annotated paste blocked or routed to `find_book`; notes echoed in list view |
| **automated_test** | `test_intake_annotated_paste_routes_to_import_reads`, `test_read_note_store.py`, `tests/test_list_display.py` |

---

### TW-REG-085 — Import confirmation reports parsed / skipped / notes counts

| Field | Value |
|-------|-------|
| **category** | Import · UX |
| **source** | CLI `+15559999022`: 34 pasted → `Added 33` with no skip or notes explanation |
| **status** | `fixed` |
| **user_input** | Large annotated read paste (30+ lines) |
| **bot_response** | When counts differ: `Parsed N titles — added M…`; `K already on your read list (skipped)`; `Saved personal notes on J books` |
| **observed_failure** | Silent off-by-one; notes count omitted |
| **automated_test** | `test_format_import_confirmation_*` in `tests/test_onboarding.py`; `BatchLogResult.notes_saved` in `tests/test_read_note_store.py` |

---

### TW-REG-086 — Annotated multiline paste must not route to `find_book`

| Field | Value |
|-------|-------|
| **category** | Import · routing |
| **source** | CLI `+15559999020`: long Notes paste returned `find_book` links for one title |
| **status** | `fixed` |
| **user_input** | 20+ line read checklist with notes (no explicit rec/find verbs) |
| **routing_decision** | `import_reads` / `import_both` — **before** `find_book` in intake |
| **observed_failure** | `find_book` ran before paste import; `\bi read\b` in note text blocked paste detector |
| **automated_test** | `test_intake_compound_not_paste_import`; intake order in `app/nodes/intake.py` |

---

### TW-REG-087 — Mixed `[x]` + `[ ]` paste splits read vs want (not all-read)

| Field | Value |
|-------|-------|
| **category** | Import · routing |
| **source** | CLI `+15559999022`: second read batch (all `[x]`) imported to **want** list |
| **status** | `fixed` |
| **user_input** | Paste with only `[x]` lines but no section header (or combined with `[ ]` lines) |
| **routing_decision** | Per-line: `[x]` → read, `[ ]` → want; not majority-vote to one list |
| **observed_failure** | `_checklist_import_target` picked read when `checked > unchecked` for entire message |
| **automated_test** | `test_infer_import_target_checked_checklist_is_read`, `test_infer_import_target_unchecked_checklist_is_want` |

---

### TW-REG-088 — Combined `HAVE READ` + `WANT TO READ` in one paste

| Field | Value |
|-------|-------|
| **category** | Import · routing |
| **source** | CLI `+15559999025`: single Notes export with both sections |
| **status** | `fixed` |
| **user_input** | `HAVE READ` + `[x]` lines + `WANT TO READ` + `[ ]` lines in one message |
| **routing_decision** | `["import_both"]` |
| **bot_response** | Separate read + want confirmations in one reply |
| **automated_test** | `test_parse_combined_import_splits_read_and_want_sections`, `test_intake_routes_combined_paste_to_import_both` |

---

### TW-REG-089 — Read list pagination (100 per page)

| Field | Value |
|-------|-------|
| **category** | List display |
| **source** | CLI `+15559999022`: `list my read books` showed only first 13 after 47+ imported |
| **status** | `fixed` |
| **user_input** | `list my read books` (40+ books in DB) |
| **routing_decision** | `["list"]`; `list_page`: 1 |
| **bot_response** | Up to 100 titles; `_N books total._`; `Say *next read books* to see the next …` when >100 |
| **observed_failure** | Hard cap at 30 titles; missing books when misrouted import landed on wrong list |
| **automated_test** | `tests/test_list_display.py` |

---

### TW-REG-090 — Want list notes stored (`want_note` column)

| Field | Value |
|-------|-------|
| **category** | Import · notes |
| **source** | M1.68 scope expansion; user request for annotated want pastes |
| **status** | `fixed` |
| **user_input** | `WANT TO READ` + `- [ ] Title by Author - why I want this` |
| **routing_decision** | `["import_wants"]` or `["import_both"]` |
| **agent_outputs** | `want_note` persisted on `want_list` / `want_list_custom` |
| **bot_response** | Optional `Saved personal notes on N books.`; list output **titles only** |
| **automated_test** | `want_list_log.BatchWantEntry`; store migration `_migrate_want_note` |

---

### TW-REG-091 — Paste import must not hijack compound log + rec

| Field | Value |
|-------|-------|
| **category** | Import · routing |
| **source** | M1.68 Phase 4 exit criteria |
| **status** | `fixed` |
| **user_input** | `I finished Dune. What should I read next?` |
| **routing_decision** | `["log_read", "recommend"]` — **not** `import_reads` |
| **automated_test** | `test_intake_compound_not_paste_import`, `test_looks_like_paste_import_rejects_compound_log_rec` |

---

### TW-REG-092 — CLI multiline paste arrives intact

| Field | Value |
|-------|-------|
| **category** | CLI harness |
| **source** | CLI debugging: `DuneThe Martian`, missing lines, asyncio errors |
| **status** | `fixed` |
| **prerequisites** | `prompt_toolkit` in `scripts/chat_cli.py` |
| **user_input** | Paste 5+ lines then single Enter |
| **agent_outputs** | Full multiline string reaches `intake_node` |
| **automated_test** | `tests/test_chat_cli_input.py` |

---

### TW-REG-093 — Truncation at 50 titles per import batch

| Field | Value |
|-------|-------|
| **category** | Import · limits |
| **source** | M1.68 `MAX_IMPORT_TITLES=50` |
| **status** | `fixed` |
| **user_input** | Paste >50 title lines |
| **bot_response** | `Imported first 50 books — paste again to add more.` |
| **automated_test** | `test_parse_plain_import_truncates_at_max`, `test_run_import_reads_truncation_message` |

---

### TW-REG-102 — Cold-start `what should I read next?` → recommend (M1.68 P3)

| Field | Value |
|-------|-------|
| **category** | Onboarding · routing priority |
| **source** | M1.68 Phase 3 matrix (Suite 5E); `tests/test_welcome_routing.py` |
| **status** | `fixed` |
| **user_input** | `what should I read next?` |
| **prerequisites** | Fresh phone; empty read list |
| **routing_decision** | `["recommend"]` — **not** `welcome` or `discuss` |
| **graph_path** | `intake → retrieve → recommend → update` |
| **bot_response** | Catalog picks with why-sections (cold-start / thin history OK) |
| **automated_test** | `test_intake_what_should_i_read_next_is_recommend_not_discuss` |

---

### TW-REG-103 — Empty read list command (M1.68 P3)

| Field | Value |
|-------|-------|
| **category** | List display · onboarding |
| **source** | M1.68 Phase 3 matrix (Suite 5F) |
| **status** | `guard` |
| **user_input** | `books I've read` |
| **prerequisites** | Fresh phone; no reads logged |
| **routing_decision** | `["list"]`; `list_target`: read |
| **bot_response** | Empty read list message — titles only format; **no** notes |
| **automated_test** | Manual Suite 5F; heuristics overlap TW-REG-020 |

---

### TW-REG-104 — Full-scale combined Notes paste (`import_both`, 47+13)

| Field | Value |
|-------|-------|
| **category** | Import · onboarding |
| **source** | CLI `+15559999025` (2026-06-18): real iPhone Notes export with `HAVE READ` + `WANT TO READ` |
| **status** | `fixed` |
| **user_input** | Single paste: `HAVE READ` + 47× `- [x] Title by Author` (many with `- note`) + `WANT TO READ` + 13× `- [ ]` lines |
| **routing_decision** | `["import_both"]` |
| **bot_response** | `Added 47 book(s) to your read list.` + custom-catalog line; `Saved personal notes on 29 books.`; `Added 13 book(s) to your want list.` + custom line — **one reply** |
| **agent_outputs** | `list my read books` → `_47 books total._`; `list my want to read books` → `_13 books total._` |
| **automated_test** | `test_parse_combined_import_splits_read_and_want_sections`, `test_intake_routes_combined_paste_to_import_both`; manual golden in Suite 4E |

---

### TW-REG-105 — Elisa-style annotated line formats (em-dash, colon, paren)

| Field | Value |
|-------|-------|
| **category** | Import · parsing (Phase 5) |
| **source** | `docs/M1_68_ONBOARDING.md` Phase 5 manual matrix |
| **status** | `fixed` |
| **user_input** | `Dune — loved the worldbuilding`<br>`The Martian: gripping survival story`<br>`Siddhartha (beautiful but slow)` |
| **routing_decision** | `["import_reads"]` |
| **agent_outputs** | 3 titles on read list; 3 `read_note` values in DB |
| **bot_response** | Count confirmation + optional `Saved personal notes on 3 books.`; `list my read books` shows **titles only** |
| **automated_test** | `test_looks_like_annotated_paste_em_dash`, `test_looks_like_annotated_paste_paren_note`, `test_parse_plain_import_splits_title_author_note` |

---

### TW-REG-106 — `What should I read next?` after bulk import

| Field | Value |
|-------|-------|
| **category** | Recommend · post-import |
| **source** | CLI `+15559999020` (5 sci-fi reads) and `+15559999025` (47 reads) |
| **status** | `fixed` |
| **user_input** | `What should I read next?` |
| **prerequisites** | Prior turn: multiline or `import_both` paste (5–47 books on read list) |
| **routing_decision** | `["recommend"]` — **not** `import_reads` |
| **graph_path** | `intake → retrieve → recommend → update` |
| **bot_response** | Picks cite imported reads (e.g. *Dune*, *The Martian*) in why-sections |
| **automated_test** | Suite 4J manual; routing guard `test_intake_compound_not_paste_import` |

---

### TW-REG-107 — Post-import `"recommend from my reads"` gate (Phase 6 manual gate)

| Field | Value |
|-------|-------|
| **category** | Recommend · post-import |
| **source** | M1.68 Phase 4 exit criteria; Suite 4I; extends TW-REG-004 |
| **status** | `guard` |
| **user_input** | `Use my list of read books to recommend new ones` |
| **prerequisites** | Turn 1: large paste import (40+ reads); turn 2: explicit read-history rec ask |
| **routing_decision** | `["recommend"]`; `wants_rec_from_reading_history`: true |
| **graph_path** | `intake → retrieve → recommend → update` |
| **bot_response** | Recs grounded in imported read list — not cold-start generic picks |
| **automated_test** | `test_use_read_list_to_recommend_*` (routing); **manual gate** before M1.7a backlog-first UX |

---

### TW-REG-108 — Re-paste import skips duplicates

| Field | Value |
|-------|-------|
| **category** | Import · UX |
| **source** | M1.68 import confirmation spec; re-paste during playtest |
| **status** | `fixed` |
| **user_input** | Paste same titles again after successful import |
| **routing_decision** | `["import_reads"]` or `["import_wants"]` |
| **bot_response** | `K already on your read list (skipped)` (or want equivalent); no duplicate rows |
| **automated_test** | `test_run_import_reads_skips_duplicates` |

---

### Suite 6 — Messy paste formats (M1.68 Phase 6)

**Automated guards:** `tests/test_paste_import_phase6.py` (40 cases)

| Step | User pastes | Expected route | Pass criteria |
|------|-------------|----------------|---------------|
| 6A | Gold standard dump (read + want + Martin provenance) | `import_both` | Ratings + notes in DB; uncertain held back |
| 6B | `Loved Dune.\nDidn't really enjoy Foundation.\nNeed to read Hyperion.` | `import_reads` + `import_wants` | Prose split; notes on read rows |
| 6C | `lol here's everything…` sectioned messy dump | `import_both` | Lowercase titles normalized; Fabio provenance |
| 6D | `Dune, Hyperion, Foundation` (3+ titles, no chat log opener) | `import_reads` | Three catalog/custom rows — **not** chat `log_read` |

**Do not confuse with Suite 7:** single-line `I did not finish The Martian, too slow` → `log_read`, not paste comma-split.

---

### Suite 7 — Chat `log_read` note capture (M1.68 Phase 7)

**Setup:** Fresh phone per row. Notes and ratings are **stored in DB only** — `list read books` shows titles/authors, not `read_note`.

**DB verify (after each step):**

```bash
sqlite3 data/tomewhisperer.db "
SELECT b.title, r.rating, r.read_note FROM read_list r
JOIN books_ol b ON b.id = r.book_id WHERE r.user_phone = '+PHONE'
UNION ALL
SELECT title, rating, read_note FROM read_list_custom WHERE user_phone = '+PHONE';"
```

| Step | User says | Expected route | Pass criteria (chat) | Pass criteria (DB) |
|------|-----------|----------------|----------------------|---------------------|
| 7A | `I loved Project Hail Mary because the humor` | `log_read` — **not** `recommend` | `I've logged *Project Hail Mary*` | `read_note` = `the humor`; `rating` = 5 |
| 7B | `I finished Dune` | `log_read` | Book logged confirmation | `read_note` NULL; `rating` NULL |
| 7C | `I finished Obscure Indie Novel — unforgettable ending` | `log_read` | Custom / not-in-catalog message | 1 custom row; `read_note` = `unforgettable ending` |
| 7D | `I did not finish The Martian, too slow for me` | `log_read` — **not** `import_reads` | Single book logged — **not** “Added 2 book(s)” | 1 catalog row *The Martian*; `read_note` = `too slow for me`; `rating` = 2 |
| 7E | `I finished The Martian, loved it` | `log_read` | Martian logged | `read_note` = `loved it`; `rating` = 5 |
| 7F | `I finished Dune. What should I read next?` | `log_read` + `recommend` | Rec picks **and** `I've added *Dune*` | Dune `read_note` NULL (rec question not stored as note) |
| 7G | `I finished Dune — incredible worldbuilding` | `log_read` | Catalog *Dune* logged — **not** custom title with em-dash | `read_note` = `incredible worldbuilding`; `rating` = 5 |

**Playtest phones (2026-06-18):** 7A `+15559999311` · 7C `+15559999301` · 7D `+15559999313` · 7E `+15559999322` · 7F `+15559999323` · 7G `+15559999325` (post-fix; `+15559999324` was pre-fix failure)

**Automated guards:** `tests/test_read_note_capture.py`, `tests/test_e2e.py::test_us1_add_read_martian`

---

### TW-REG-109 — `I loved X because …` → `log_read` with note (planner misroute guard)

| Field | Value |
|-------|-------|
| **category** | Chat log · notes · routing |
| **source** | M1.68 Phase 7; CLI `+15559999311`; pre-fix failure `+15559999301` (routed to `recommend`) |
| **status** | `fixed` |
| **user_input** | `I loved Project Hail Mary because the humor` |
| **prerequisites** | Fresh phone |
| **routing_decision** | `["log_read"]` — **not** `["recommend"]` |
| **graph_path** | `intake → update` (no retrieve/recommend) |
| **bot_response** | `I've logged *Project Hail Mary* by Andy Weir for you.` |
| **agent_outputs** | Catalog row: `read_note` = `the humor`; `rating` = 5 |
| **observed_failure** | Planner returned `recommend` with full message as title; book not logged |
| **automated_test** | `test_log_read_because_clause_planner_misroute`, `test_apply_chat_log_read_routing_overrides_wrong_recommend` |

---

### TW-REG-110 — Plain `I finished Dune` → no `read_note`

| Field | Value |
|-------|-------|
| **category** | Chat log · notes |
| **source** | M1.68 Phase 7 exit criteria |
| **status** | `fixed` |
| **user_input** | `I finished Dune` |
| **routing_decision** | `["log_read"]` |
| **bot_response** | Dune added to read list |
| **agent_outputs** | `read_note` NULL; `rating` NULL |
| **automated_test** | `test_log_read_plain_finish_no_note` |

---

### TW-REG-111 — Em-dash note on custom (uncatalogued) title

| Field | Value |
|-------|-------|
| **category** | Chat log · notes |
| **source** | M1.68 Phase 7; CLI `+15559999301` |
| **status** | `fixed` |
| **user_input** | `I finished Obscure Indie Novel — unforgettable ending` |
| **routing_decision** | `["log_read"]` |
| **bot_response** | `not in my catalog yet, but I've saved it to your read list` |
| **agent_outputs** | `read_list_custom`: title = `Obscure Indie Novel`; `read_note` = `unforgettable ending` |
| **automated_test** | `test_log_read_em_dash_note_custom_book` |

---

### TW-REG-112 — `I did not finish Title, note` must not comma-split as paste import

| Field | Value |
|-------|-------|
| **category** | Chat log · notes · routing |
| **source** | M1.68 Phase 7; CLI `+15559999313` (fixed); pre-fix `+15559999312` |
| **status** | `fixed` |
| **user_input** | `I did not finish The Martian, too slow for me` |
| **routing_decision** | `["log_read"]` via `looks_like_chat_single_log_read` — **not** `import_reads` |
| **bot_response** | `I've logged *The Martian*` — **not** `Added 2 book(s)` |
| **agent_outputs** | 1 catalog row; `read_note` = `too slow for me`; `rating` = 2 |
| **observed_failure** | Paste import split comma → custom rows `I did not finish The Martian` + `Too Slow For Me` |
| **automated_test** | `test_dnf_martian_comma_note_not_paste_split`, `test_looks_like_paste_import_rejects_dnf_chat_log` |

---

### TW-REG-113 — Comma sentiment `, loved it` → `read_note` + rating

| Field | Value |
|-------|-------|
| **category** | Chat log · notes |
| **source** | M1.68 Phase 7; CLI `+15559999322` |
| **status** | `fixed` |
| **user_input** | `I finished The Martian, loved it` |
| **routing_decision** | `["log_read"]` |
| **bot_response** | Martian logged |
| **agent_outputs** | `read_note` = `loved it`; `rating` = 5 |
| **automated_test** | `test_log_read_comma_sentiment_persisted`, `test_us1_add_read_martian` |

---

### TW-REG-114 — Compound log + rec: log clause note not polluted by rec ask

| Field | Value |
|-------|-------|
| **category** | Chat log · compound |
| **source** | M1.68 Phase 7; CLI `+15559999323`; extends TW-REG-002 / R1 |
| **status** | `fixed` |
| **user_input** | `I finished Dune. What should I read next?` |
| **routing_decision** | `["recommend", "log_read"]` (prioritized order) |
| **graph_path** | `intake → retrieve → recommend → update` (log_read backend) |
| **bot_response** | Rec picks **and** `I've added *Dune* to your read list` |
| **agent_outputs** | Dune on read list; `read_note` NULL |
| **automated_test** | `test_compound_recommend_before_log_read` (routing); note NULL — manual gate Suite 7F |

---

### TW-REG-115 — Em-dash note on catalog title (title stops before `—`)

| Field | Value |
|-------|-------|
| **category** | Chat log · notes |
| **source** | M1.68 Phase 7; CLI `+15559999325` (fixed); pre-fix `+15559999324` |
| **status** | `fixed` |
| **user_input** | `I finished Dune — incredible worldbuilding` |
| **routing_decision** | `["log_read"]` |
| **bot_response** | `I've logged *Dune* by Frank Herbert` — **not** custom `Dune — incredible worldbuilding` |
| **agent_outputs** | Catalog Dune; `read_note` = `incredible worldbuilding`; `rating` = 5 |
| **observed_failure** | `infer_finished_title` captured full string past em-dash → bogus custom title |
| **automated_test** | `test_log_read_em_dash_catalog_book`, `test_infer_finished_title_loved_and_dnf` |

---

### TW-REG-116 — Chat single-line log beats paste-import comma detector

| Field | Value |
|-------|-------|
| **category** | Chat log · routing guard |
| **source** | M1.68 Phase 7; intake order + `looks_like_paste_import` exclusion |
| **status** | `fixed` |
| **user_input** | Any Suite 7 single-line log with comma or em-dash (7D, 7E, 7G) |
| **routing_decision** | `log_read` before `import_reads` in `intake_node` |
| **observed_failure** | `looks_like_paste_import` true on 2-part comma split; 4ms intake batch import |
| **automated_test** | `test_looks_like_paste_import_rejects_dnf_chat_log`; `looks_like_chat_single_log_read` in `app/read_log.py` |

---

### TW-REG-117 — Memory-first welcome + help copy (M1.68 Phases 8–9)

| Field | Value |
|-------|-------|
| **category** | Onboarding · positioning |
| **source** | M1.68 Phase 9; D21 reading memory first |
| **status** | `fixed` |
| **user_input** | `hi` / `/start` on fresh phone; `help` |
| **bot_response** | Welcome lists **Import**, **Decide** (not Recommend), **reading memory**; help groups capture / decide / discuss / find |
| **agent_outputs** | `after_import` confirmation includes nudge: *what should I read next?* |
| **automated_test** | `test_default_welcome_memory_first_framing`, `test_whisper_variant_snapshot`, `test_format_import_confirmation_nudge_after_success` |

---

### TW-REG-118 — Distinct titles must not fuzzy-dedupe on import (Deep Learning pair)

| Field | Value |
|-------|-------|
| **category** | Import · duplicate detection |
| **source** | CLI `+15559999404` playtest; `app/list_match_utils.py` |
| **status** | `fixed` |
| **user_input** | Combined paste with **Deep Learning** and **Understanding Deep Learning** on HAVE READ |
| **routing_decision** | `import_both` or `import_reads` |
| **bot_response** | `added 10` to read list — **not** `added 9` with false skip |
| **observed_failure** | Substring match `deep learning` ⊂ `understanding deep learning` skipped second book |
| **automated_test** | `test_batch_log_reads_distinct_deep_learning_titles`, `test_title_match_rejects_distinct_subtitle_books` |

---

## Category I — M1.7a Phase 1 + Telegram playtest (2026-06-29)

Telegram playtest `tg:5988752925` (+19047581115 CLI). **Suite 8** is the manual replay checklist after a fresh user wipe.

### Suite 8 — M1.7a Phase 1 Telegram smoke

**Setup:** Wipe user (`python scripts/wipe_user_data.py tg:<chat_id>`); restart polling with ZionLadder proxy; Ollama running.

| Step | User says / does | Expected route | Pass criteria |
|------|------------------|----------------|---------------|
| 8A | `/start` | `welcome` | **Bold** renders (not literal `**`); lists Import, Decide, reading memory |
| 8B | Paste messy Notes (read + want sections, annotated lines) — **one Send if possible** | `import_both` or split `import_reads` + `import_wants` | Notes in DB; want rows on want list only; if Telegram splits within 90s, chunk 2 uses prior section (TW-REG-119) |
| 8C | `list my want to read books` | `list` | **Want list only** — no read list section |
| 8D | `What should I read next?` (≥3 want titles) | `recommend`; `recommend_mode=backlog` | Picks from **want list**; intro mentions unread count; cites want notes |
| 8E | `I just finished X. It's very long — I want a short skill-building read. Update my recommendations based on this mood.` | `recommend` + `log_read` | **No** catalog edition picker; logs + backlog re-rec in one turn |
| 8F | After 8D: `Why do you think [pick from rec] fits my mood?` | `discuss` | Explains pick — **not** “already on your read list” guard |
| 8G | `Recommend something new in sci-fi I haven't heard of` | `recommend`; catalog | New catalog titles, not want-list re-rank |
| 8H | `Use my list of read books to recommend new ones` | `recommend`; read_history | Catalog picks grounded in read list |

**Automated guards:** `tests/test_paste_import_continuation.py`, `tests/test_memory_recommend.py`, `tests/test_list_utils.py`, `tests/test_discuss_guard.py`, `tests/test_telegram_format.py`

---

### TW-REG-119 — Split Telegram paste carries section context (90s window)

| Field | Value |
|-------|-------|
| **category** | Import · Telegram split paste |
| **source** | Telegram `tg:5988752925` playtest 2026-06-29; chunk 2 lost `WANT TO READ` header |
| **status** | `fixed` |
| **user_input** | Chunk 1: `HAVE READ` + read rows + `WANT TO READ` header; chunk 2 (within 90s): want rows only |
| **routing_decision** | Chunk 1: `import_both` or `import_reads`; chunk 2: `import_wants` |
| **agent_outputs** | Chunk 2 rows land on **want_list** / **want_list_custom** — not read |
| **observed_failure** | Second Telegram message defaulted to read shelf; East of Eden on both lists |
| **automated_test** | `test_final_section_after_want_header_only`, `test_initial_section_routes_continuation_to_want`, `test_resolve_continuation_after_read_block_heuristic` |

---

### TW-REG-120 — Telegram welcome markdown bold (HTML parse mode)

| Field | Value |
|-------|-------|
| **category** | Telegram · formatting |
| **source** | `/start` on Telegram 2026-06-29 |
| **status** | `fixed` |
| **user_input** | `/start` |
| **bot_response** | `TomeWhisperer`, `Import`, etc. render **bold** — not literal `**` markers |
| **automated_test** | `test_markdown_bold_to_html`, `test_parse_mode_for_welcome_markdown` |

---

### TW-REG-121 — `list my want to read books` shows want only

| Field | Value |
|-------|-------|
| **category** | List · routing |
| **source** | Telegram playtest 2026-06-29 |
| **status** | `fixed` |
| **user_input** | `List my want to read books` |
| **routing_decision** | `["list"]`; `list_target=want` |
| **bot_response** | *Your Want List* section only — no *Books You've Read* |
| **observed_failure** | `"read books"` substring matched read list |
| **automated_test** | `test_want_to_read_books_resolves_want_not_both` |

---

### TW-REG-122 — Compound log + mood rec update (no catalog disambiguation)

| Field | Value |
|-------|-------|
| **category** | Compound · backlog rec |
| **source** | Telegram playtest 2026-06-29 (`brothers karamazov` + update recommendation list) |
| **status** | `fixed` |
| **user_input** | `I just finished reading brothers karamazov… Can you update the recommendation list based on this mood?` |
| **routing_decision** | `["recommend", "log_read"]` — not log-only |
| **bot_response** | Logs finish + backlog re-rec; **no** “I found a few matches: … Which author?” |
| **automated_test** | `test_compound_log_and_mood_rec_update` |

---

### TW-REG-123 — Discuss “why fits my mood” on backlog pick (guard bypass)

| Field | Value |
|-------|-------|
| **category** | Discuss · backlog rec |
| **source** | Telegram playtest 2026-06-29 (`Why do you think East of Eden fits my mood?`) |
| **status** | `fixed` |
| **user_input** | After backlog rec: `Why do you think East of Eden fits my mood?` |
| **routing_decision** | `["discuss"]` |
| **bot_response** | Discusses the pick — **not** “Those are already on your read list…” |
| **observed_failure** | `apply_discuss_guard` fired because title also on read list |
| **automated_test** | `test_discuss_guard_skips_read_list_for_named_pick_question`, `looks_like_memory_discuss_query` |

---

### TW-REG-124 — Backlog-first default after want list import (M1.7a)

| Field | Value |
|-------|-------|
| **category** | Recommend · M1.7a |
| **source** | [M1_7a_MEMORY_FIRST.md](../docs/M1_7a_MEMORY_FIRST.md) Phase 1; Telegram Suite 8D |
| **status** | `fixed` |
| **user_input** | `What should I read next?` |
| **prerequisites** | ≥3 want-list titles with notes |
| **routing_decision** | `["recommend"]`; skips `retrieve_node` |
| **graph_path** | `intake → recommend → update` (backlog branch) |
| **bot_response** | 1–3 picks from want list; cites want notes; intro mentions unread count |
| **automated_test** | `test_r001_backlog_mode_with_want_count`, `test_route_after_intake_backlog_skips_retrieve`, E1 `post_phase1` |

---

### TW-REG-125 — Standalone log_read author prompt (simple, not catalog picker)

| Field | Value |
|-------|-------|
| **category** | log_read · UX |
| **source** | Telegram playtest 2026-06-29 |
| **status** | `fixed` |
| **user_input** | `I finished brothers karamazov` (log-only turn) |
| **bot_response** | `Which author did you read? (Any name is fine, or say unknown.)` — not a catalog match list |
| **automated_test** | manual; compound path skips prompt (`compound_turn` in `action_runner.py`) |

---

### TW-REG-126 — Telegram handler imports (`user_id_from_chat`, send_message)

| Field | Value |
|-------|-------|
| **category** | Telegram · runtime |
| **source** | Polling crash 2026-06-29 |
| **status** | `fixed` |
| **user_input** | Any message after polling start |
| **observed_failure** | `NameError: user_id_from_chat is not defined` — bot silent |
| **automated_test** | `tests/test_telegram.py` (import smoke) |

---

### TW-REG-127 — Backlog rec ties picks to read history (not note echo only)

| Field | Value |
|-------|-------|
| **category** | Recommend · M1.7a prompt |
| **source** | Telegram playtest 2026-06-29; quality follow-up |
| **status** | `guard` |
| **user_input** | `What should I read next?` with populated read + want lists |
| **bot_response** | Why-blurbs connect to **read-list persona** + want notes — not verbatim note repeat |
| **automated_test** | prompt guard in `BACKLOG_RECOMMEND_*`; manual Suite 8D |

---

## Category J — M1.7a Phase 2–3 memory discuss (2026-07-02)

Telegram playtest `tg:5988752925`. **Suite 9** replays Phase 3 after Phase 2 `reading_events` ship. Does **not** duplicate Suite 8 (Phase 1 backlog) or TW-REG-123 (backlog pick mood guard).

### Suite 9 — M1.7a Phase 3 memory discuss smoke

**Setup:** Wipe user; import or log read + want lists with notes; restart polling.

| Step | User says | Expected route | Pass criteria |
|------|-----------|----------------|---------------|
| 9A | `Add the below books to my want list:` + multiline titles | `import_wants` | All titles on **want list** — not read |
| 9B | `Why should I read The Art of War?` (on want list) | `discuss` | Answers from want note — **not** logged to read list |
| 9C | After backlog/catalog rec: `Why do you think I'll like #1?` | `discuss` | Discusses pick #1 — not read-list guard |
| 9D | `Compare East of Eden to Material World` (both saved) | `discuss` | Cites both notes + synthesis — not foreign-title guard |
| 9E | DNF log then `why did I even start it?` | `discuss` | Uses read/DNF note for last logged title |
| 9E | `Why did I stop reading Angela's Ashes?` | `discuss` | Cites DNF/read note — not read-list guard |
| 9F | `Compare East of Eden and Brothers K from my want list` | `discuss` | Two-book compare from want notes (TW-REG-123 overlap: mood-on-pick only) |

**Automated guards:** `tests/test_playtest_regressions.py`, `tests/test_memory_discuss.py`, `tests/test_reading_events.py`, `tests/test_discuss_guard.py`

---

### TW-REG-128 — `reading_events` appended on chat `log_read`

| Field | Value |
|-------|-------|
| **category** | Memory · M1.7a Phase 2 |
| **source** | [M1_7a_MEMORY_FIRST.md](../docs/M1_7a_MEMORY_FIRST.md) Phase 2 |
| **status** | `fixed` |
| **user_input** | `I didn't finish Angela's Ashes — couldn't relate to the author` |
| **agent_outputs** | Row in `reading_events` with `event_type=abandoned` or `finished` + note text |
| **automated_test** | `tests/test_reading_events.py`, `test_discuss_book_includes_reading_events` |

---

### TW-REG-129 — Want-list paste intro `Add the below books to my want list`

| Field | Value |
|-------|-------|
| **category** | Import · M1.7a Phase 3 |
| **source** | Telegram playtest 2026-07-02 |
| **status** | `fixed` |
| **user_input** | `Add the below books to my want list:` + title lines |
| **routing_decision** | `import_wants` |
| **observed_failure** | `parse_combined_import` defaulted unnamed section to read shelf |
| **automated_test** | `test_want_list_paste_add_below_books_intro` |

---

### TW-REG-130 — `Why should I read X?` is discuss, not `log_read`

| Field | Value |
|-------|-------|
| **category** | Discuss · routing |
| **source** | Telegram playtest 2026-07-02 |
| **status** | `fixed` |
| **user_input** | `Why should I read The Art of War?` |
| **routing_decision** | `["discuss"]` — not `log_read` |
| **observed_failure** | `should I read` matched `i read` read-log pattern |
| **automated_test** | `test_why_should_i_read_is_not_read_log`, `test_why_should_i_read_routes_to_discuss` |

---

### TW-REG-131 — Ordinal discuss `#N` after recommendations

| Field | Value |
|-------|-------|
| **category** | Discuss · last rec |
| **source** | Telegram playtest 2026-07-02 |
| **status** | `fixed` |
| **user_input** | `Why do you think I'll like #1?` / `Tell me more about #3` |
| **routing_decision** | `["discuss"]`; resolves single pick from last rec session |
| **observed_failure** | `#1` not parsed; or read-list guard replaced reply |
| **automated_test** | `test_parse_discuss_pick_ordinal_hash_only`, `test_resolve_discuss_pick_three_from_last_rec`, `test_discuss_guard_allows_ordinal_pick_question` |

---

### TW-REG-132 — Compare bare titles (no `from my want list`)

| Field | Value |
|-------|-------|
| **category** | Discuss · compare |
| **source** | Telegram playtest 2026-07-02 |
| **status** | `fixed` |
| **user_input** | `Compare East of Eden to Material World` |
| **routing_decision** | `discuss`; `compare_backlog` intent |
| **bot_response** | Uses both saved notes + synthesis — not “I can only discuss books from your last picks…” |
| **automated_test** | `test_classify_discuss_intent_compare_bare_titles`, `test_resolve_compare_bare_titles_from_want_list`, `test_discuss_guard_skips_for_compare_backlog_intent` |

---

### TW-REG-133 — DNF reflection pronoun `why did I even start it?`

| Field | Value |
|-------|-------|
| **category** | Discuss · read memory |
| **source** | M1.7a Suite 9E; Telegram playtest |
| **status** | `fixed` |
| **user_input** | After DNF log: `why did I even start it?` |
| **routing_decision** | `["discuss"]`; `memory_query` |
| **bot_response** | Answers from read note / `reading_events` on last logged title |
| **automated_test** | `test_resolve_memory_discuss_pronoun_after_read_log`, `test_discuss_guard_skips_for_memory_query_intent` |

---

### TW-REG-134 — DNF named title `Why did I stop reading [title]?`

| Field | Value |
|-------|-------|
| **category** | Discuss · read memory |
| **source** | Telegram playtest 2026-07-02 (`Angela's Ashes`) |
| **status** | `fixed` |
| **user_input** | `Why did I stop reading Angela's Ashes?` |
| **routing_decision** | `["discuss"]`; saved read row beats stale last-rec session |
| **bot_response** | Cites DNF/read note — **not** “Those are already on your read list…” |
| **observed_failure** | Stale `last_rec_books` context + read-list discuss guard |
| **automated_test** | `test_stop_reading_angela_dnf_discuss` |

---

### TW-REG-135 — Backlog rec returns 3 picks when want ≥ 3

| Field | Value |
|-------|-------|
| **category** | Recommend · M1.7a |
| **source** | Telegram playtest 2026-07-02 |
| **status** | `fixed` |
| **user_input** | `What should I read next?` (≥3 want titles) |
| **bot_response** | Exactly **3** numbered picks when ≥3 candidates (unless user asks for 2) |
| **automated_test** | `_run_backlog_recommend` pick_min/max in `app/nodes/recommend.py`; manual Suite 8D |

---

### TW-REG-136 — Unicode apostrophe DNF title parse

| Field | Value |
|-------|-------|
| **category** | log_read · import |
| **source** | Telegram mobile keyboard playtest |
| **status** | `fixed` |
| **user_input** | `I didn't finish The last Book in the Universe because it was too boring` (curly apostrophe) |
| **routing_decision** | `log_read`; title = `The last Book in the Universe` — not full sentence |
| **automated_test** | `test_unicode_apostrophe_dnf_extracts_title` |

---

### TW-REG-137 — `add … to my want to read list` is add_want, not list

| Field | Value |
|-------|-------|
| **category** | add_want · routing |
| **source** | Telegram playtest 2026-07-02 (re-add after misroute) |
| **status** | `fixed` |
| **user_input** | `add Art of War to my want to read list` |
| **routing_decision** | `["add_want"]` — not `list` |
| **observed_failure** | Substring `read list` inside `want to read list` triggered list display |
| **automated_test** | `test_add_want_not_list_when_readding_to_want_phrase` |

---

### TW-REG-138 — Discuss want-list title by name (`East of Eden`)

| Field | Value |
|-------|-------|
| **category** | Discuss · memory |
| **source** | Telegram playtest 2026-07-02 |
| **status** | `fixed` |
| **user_input** | `Why do you think I'll like East of Eden?` (on want list) |
| **routing_decision** | `discuss`; resolves want row + note |
| **automated_test** | `test_resolve_discuss_east_of_eden_from_want_list` |

---

### TW-REG-139 — Leading article title match (`The Art of War` vs `Art of War`)

| Field | Value |
|-------|-------|
| **category** | Discuss · list match |
| **source** | Telegram playtest 2026-07-02 |
| **status** | `fixed` |
| **user_input** | `Why did I save The Art of War?` |
| **routing_decision** | Matches want row `Art of War`; discuss from note |
| **automated_test** | `test_art_of_war_title_matches_with_leading_the` |

---

## Category K — M1.696 Phase 4.2 friend memory + list footers (2026-07-13)

Telegram playtest `tg:5988752925`. **Suite 10** replays friend memory, list footers, and routing fixes from Phase 4.2 playtest.

### Suite 10 — M1.696 Phase 4.2 smoke

**Setup:** Seeded friend whispers (Simon/Elena) or live whisper redeem; read + want lists populated; restart polling.

| Step | User says | Expected route | Pass criteria |
|------|-----------|----------------|---------------|
| 10A | `list my TBR` | `list` | Want list + **Actions** + **Browse Memory** footer on page 1 |
| 10B | `list read books` | `list` | Read list + same footer block |
| 10C | `What did Simon recommend?` | `discuss` | Titles from `friend_recommendations` + friend notes |
| 10D | `why did I save #N?` (friend-whispered want row) | `discuss` | Attributes to **friend** — not “you noted…” |
| 10E | `Tell me more about Klara and the Sun` (on want list) | `discuss` | Discuss saved book — **not** catalog `recommend` |
| 10F | `why did I save klara and the sun?` | `discuss` | Memory query — **not** batch `add_want` |
| 10G | `Compare East of Eden to Material World` | `discuss` | `compare_backlog`; uses both saved titles |
| 10H | After backlog rec: `Given my previous read books why do you think I'll like this?` | `discuss` | Justify prior pick — **deferred quality** to M1.7a Phase 5.1 |

**Automated guards:** `tests/test_whisper_memory.py`, `tests/test_memory_query_routing.py`, `tests/test_memory_discuss.py`, `tests/test_list_display.py`

**Note:** `Compare #1 to #3` is **not** supported — use title compare only (footer documents title form).

---

### TW-REG-140 — Friend memory rows after whisper redeem

| Field | Value |
|-------|-------|
| **category** | Whisper · M1.696 Phase 4.2 |
| **source** | Phase 4.2 implementation; `tests/test_whisper_memory.py` |
| **status** | `fixed` |
| **user_input** | Recipient taps **Add to TBR** on whisper card |
| **agent_outputs** | Row in `friend_recommendations`; `reading_events` with `recommended_by_friend` |
| **automated_test** | `test_redeem_writes_friend_recommendation_and_event` |

---

### TW-REG-141 — `What did [name] recommend?` friend-rec discuss

| Field | Value |
|-------|-------|
| **category** | Discuss · friend memory |
| **source** | Telegram playtest 2026-07-13; M1.7 demo Act 9.2 |
| **status** | `fixed` |
| **user_input** | `What did Simon recommend?` |
| **routing_decision** | `discuss`; `friend_rec_query` intent |
| **bot_response** | Whispered titles + friend notes from memory — not catalog rec |
| **automated_test** | `test_resolve_discuss_books_friend_rec_query`, `test_friend_rec_query_detection` |

---

### TW-REG-142 — Friend name resolution from profile / whisper row

| Field | Value |
|-------|-------|
| **category** | Memory · friend rec |
| **source** | Playtest bug — “What did Simon recommend?” returned empty |
| **status** | `fixed` |
| **observed_failure** | `resolve_sender_display_name` received profile dict instead of user → always “A friend” |
| **automated_test** | `test_resolve_sender_display_name_from_user_profile`, `test_resolve_sender_display_name_falls_back_to_whisper` |

---

### TW-REG-143 — Friend whisper note attributed to friend, not user

| Field | Value |
|-------|-------|
| **category** | Discuss · attribution |
| **source** | Telegram playtest 2026-07-13 |
| **status** | `fixed` |
| **user_input** | `why did I save the Kite Runner?` (friend whisper on want list) |
| **observed_failure** | Reply said “you noted…” instead of friend name |
| **automated_test** | `test_apply_friend_whisper_attribution_rewrites_you_noted` |

---

### TW-REG-144 — `why did I save [title]` must not trigger batch add_want

| Field | Value |
|-------|-------|
| **category** | Routing · memory vs want |
| **source** | Playtest bug — Klara query created bogus want rows |
| **status** | `fixed` |
| **user_input** | `why did I save klara and the sun?` |
| **routing_decision** | `discuss` — not `add_want` |
| **automated_test** | `test_why_did_i_save_klara_not_batch_add_want` |

---

### TW-REG-145 — Saved-book discuss before catalog recommend

| Field | Value |
|-------|-------|
| **category** | Routing · discuss vs rec |
| **source** | Telegram playtest 2026-07-13 |
| **status** | `fixed` |
| **user_input** | `Tell me more about Klara and the Sun. Why is this a good next book for me?` |
| **routing_decision** | `discuss` / `memory_query` — not `recommend` |
| **automated_test** | `test_tell_me_more_about_saved_book_routes_to_discuss_not_rec` |

---

### TW-REG-146 — List footers show Actions / Browse Memory

| Field | Value |
|-------|-------|
| **category** | List · UX |
| **source** | Phase 4.2.6; Telegram playtest 2026-07-13 |
| **status** | `fixed` |
| **user_input** | `list my TBR` / `list read books` |
| **bot_response** | Footer includes **Actions** (whisper, backlog rec, discuss, find) and **Browse Memory** (friend rec, why saved, compare titles) |
| **observed_failure** | `list_try_next_*_shown` profile flags suppressed footer before fix; later changed to always show on page 1 |
| **automated_test** | `test_format_paginated_list_try_next_footer` |

---

### TW-REG-147 — List TBR RecursionError (memory ↔ justify guard cycle)

| Field | Value |
|-------|-------|
| **category** | Routing · crash |
| **source** | Telegram playtest 2026-07-13 |
| **status** | `fixed` |
| **user_input** | `list my TBR` |
| **observed_failure** | `RecursionError`: `looks_like_memory_discuss_query` ↔ `looks_like_justify_prior_pick` ↔ `looks_like_alternate_rec_request` |
| **automated_test** | `test_list_tbr_does_not_recursion_error` |

---

### TW-REG-148 — Compare bare titles in list footer (ordinal compare unsupported)

| Field | Value |
|-------|-------|
| **category** | List · UX · compare |
| **source** | Phase 4.2.6 footer copy |
| **status** | `fixed` (title form); `open` (ordinal `#N to #M`) |
| **user_input** | Footer shows `Compare [title A] to [title B]`; `Compare #1 to #3` does not resolve |
| **automated_test** | `test_classify_discuss_intent_compare_bare_titles`; manual only for ordinal |

---

### TW-REG-149 — Justify prior pick with read-history phrasing

| Field | Value |
|-------|-------|
| **category** | Discuss · last rec |
| **source** | Telegram edge case 2026-07-13; quality raised in Phase 5.1C |
| **status** | `fixed` (routing + Preferred fit anchors); stretch analogies still monitored |
| **user_input** | `Given my previous read books why do you think I'll like this?` |
| **routing_decision** | `discuss` / `justify_prior` with Preferred fit anchors + catalog synthesis |
| **automated_test** | `test_justify_prior_pick_with_read_history_routes_to_last_rec`, Suite 11C |

---

### TW-REG-150 — Intake discuss before rec for memory-shaped queries

| Field | Value |
|-------|-------|
| **category** | Routing · intake order |
| **source** | Phase 4.2 routing hardening |
| **status** | `fixed` |
| **observed_failure** | `looks_like_rec_request` won over memory discuss on saved-book queries |
| **automated_test** | `tests/test_memory_query_routing.py`, `tests/test_playtest_routing.py` |

---

### TW-REG-151 — Already-on-want redeem still records friend memory

| Field | Value |
|-------|-------|
| **category** | Whisper · memory |
| **source** | Phase 4.2.1 |
| **status** | `fixed` |
| **user_input** | Redeem whisper for title already on want list |
| **agent_outputs** | `friend_recommendations` row still written |
| **automated_test** | `test_redeem_already_want_still_records_friend_memory` |

---

## Category L — M1.7a Phase 5.1 Discuss synthesis A / B / C (2026-07-14)

Telegram playtest `tg:5988752925`. **Suite 11** replays Phase A (unified evidence), B (prompt sub-modes), and C (cross-book fit + recommend blurb polish). Source of truth: [docs/M1_7a_DISCUSS_SYNTHESIS.md](../docs/M1_7a_DISCUSS_SYNTHESIS.md).

### Suite 11 — M1.7a Phase 5.1 smoke (A / B / C)

**Setup:** Want list with notes + friend whispers (Simon/Elena); finished reads with notes; restart `python scripts/run_telegram_polling.py`. Prefer enriched catalog rows (run shelf ingest when possible).

#### 11A — Phase A (unified evidence)

| Step | User says | Expected route | Pass criteria |
|------|-----------|----------------|---------------|
| 11A1 | `Recommend reads not in my backlog` / `Recommend books outside of my backlog` | `recommend` **catalog** | Not want-list footer; discovery outside TBR |
| 11A2 | After backlog/catalog 3-pick: `Given my previous read books why do you think I'll like #2?` | `discuss` / `justify_prior` | Rich read context (notes/ratings/catalog); **no** TBR title cited as finished |
| 11A3 | `Why did I save Steppenwolf?` (catalog-linked want) | `discuss` / `why_saved` | Note or friend attribution **plus** catalog substance |

#### 11B — Phase B (prompt sub-modes)

| Step | User says | Expected route | Pass criteria |
|------|-----------|----------------|---------------|
| 11B1 | `Why did I save Klara and the Sun?` | `discuss` / `why_saved` | Note-first + catalog (≥3 sentences when catalog exists) |
| 11B2 | Custom want with no catalog | `discuss` / `why_saved` | Honest no-catalog; does **not** invent plot |
| 11B3 | `Tell me more about Klara and the Sun` | `discuss` / `memory_synthesis` | Catalog-led depth — distinct from decide-now |
| 11B4 | `Why should I read Project Hail Mary?` | `discuss` / `why_should_read` | Decide-now pitch — distinct from tell-me-more |
| 11B5 | `What did Simon recommend?` | `discuss` / `friend_rec_query` | Deterministic numbered list + friend notes |
| 11B6 | After PHM pick: `Why do you think I'll like #2?` | `discuss` | Does **not** claim user finished *The Martian* from “Martian energy” friend note |

#### 11C — Phase C (cross-book fit + blurb polish)

| Step | User says | Expected route | Pass criteria |
|------|-----------|----------------|---------------|
| 11C1 | `Why do you think I'll like #1?` | `discuss` / `pick_synthesis` | Exact pick; ≤2 Preferred anchors with **concrete** trait — or skip if weak |
| 11C2 | `Given my previous read books why do you think I'll like #3?` | `discuss` / `justify_prior` | No Demon Copperhead↔PHM-style stretch |
| 11C3 | `Compare East of Eden to Material World` | `discuss` / `compare_backlog` | Flowing paragraph synthesis (not labeled mini-sections) |
| 11C4 | `Why should I read Project Hail Mary?` | `discuss` / `why_should_read` | Optional strong anchor only |
| 11C5 | `What did Simon recommend?` | `discuss` | Still deterministic numbered list (regression) |
| 11C6 | `What should I read next?` | `recommend` **backlog** | Confident intro (no “tough to decide”); synthesized paragraphs; English only; catalog substance when available; `*Title*` italics on Telegram |
| 11C7 | `Recommend a book from the catalog` | `recommend` **catalog** | Unique fit anchors per pick (not identical Why We Sleep boilerplate on all three) |

**Automated guards:**

```bash
pytest tests/test_discuss_synthesis.py tests/test_memory_query_routing.py tests/test_observability.py tests/test_recommend_notes.py -q
python scripts/verify_discuss_synthesis.py
```

---

## Category M1.73b — Meaning-recovery Synthesis (2026-08-07)

Full TC table + gold shapes: **Suite PP-D** in [POST_PLAYTEST_REGRESSION.md](./POST_PLAYTEST_REGRESSION.md).

### Suite 12 — M1.73b Phase 4 replay

**Setup:** Anathem (note + Maya/Jordan/Priya); Klara (Elena only); Circe (Lex note); Educated (empty). Restart polling.

| Step | User says | Pass criteria |
|------|-----------|---------------|
| 12A | `Why did I save Anathem?` | Denseness + all 3 friends; no N-friends filler |
| 12B | `Who recommended Anathem?` | All 3 friends + **user note** acknowledgment |
| 12C | `Why did I save Klara and the Sun?` | Rich 2-sentence Synthesis naming Elena (not dry template) |
| 12D | `Why did I save Circe?` | Lex / slow-gorgeous; **no** mythology-as-reason in Synthesis |
| 12E | `Why did I save Educated?` | Honest empty; no invented diary |
| 12F | `Why should I read Anathem now?` | Job 2 pitch — not Why Memory/Synthesis layout |

```bash
./tomewhisperer/bin/python -m pytest \
  tests/test_m173b_phase1_prompts.py \
  tests/test_m173b_phase2_facts.py \
  tests/test_m173b_phase3_postprocess.py -q
```

---

### TW-REG-152 — Rich read context in discuss prompts (Phase A)

| Field | Value |
|-------|-------|
| **category** | Discuss · Phase 5.1A |
| **source** | Phase A implementation 2026-07-13; Telegram smoke |
| **status** | `fixed` |
| **user_input** | Justify / tell-me-more on a prior pick |
| **agent_outputs** | Read context includes note, rating, English catalog blurb — not titles-only |
| **automated_test** | `tests/test_discuss_synthesis.py::test_build_read_context_includes_note_rating_and_catalog` |

---

### TW-REG-153 — Backlog pick discuss merges note + catalog (Phase A)

| Field | Value |
|-------|-------|
| **category** | Discuss · Phase 5.1A |
| **source** | Phase A A.3 |
| **status** | `fixed` |
| **user_input** | Discuss a want-list / backlog session pick with catalog link |
| **bot_response** | Memory note **and** Catalog block — not note-only when blurb exists |
| **automated_test** | `tests/test_discuss_synthesis.py` (list_row / backlog pick helpers) |

---

### TW-REG-154 — TBR never cited as finished read (Phase A+)

| Field | Value |
|-------|-------|
| **category** | Discuss · guard · Phase 5.1A+ |
| **source** | Telegram playtest — want titles spoken as “you finished…” |
| **status** | `fixed` |
| **user_input** | Justify prior pick while title is on want/TBR only |
| **bot_response** | Must not claim TBR titles as finished reads |
| **automated_test** | `tests/test_observability.py`, discuss synthesis TBR guards |

---

### TW-REG-155 — Catalog discovery: not in / outside backlog (Phase A+)

| Field | Value |
|-------|-------|
| **category** | Routing · recommend mode · Phase 5.1A+ |
| **source** | Telegram 2026-07-14 — `outside of my backlog` wrongly hit backlog |
| **status** | `fixed` |
| **user_input** | `Recommend books not in my backlog` · `Recommend books outside of my backlog` |
| **routing_decision** | `recommend_mode=catalog` |
| **observed_failure** | “outside **of** my backlog” missed phrase list (optional “of”) |
| **automated_test** | `test_recommend_not_in_backlog_is_catalog_not_backlog`, `test_recommend_outside_of_my_backlog_is_catalog` |

---

### TW-REG-156 — Discuss sub-modes: why_saved vs memory_synthesis vs why_should_read (Phase B)

| Field | Value |
|-------|-------|
| **category** | Discuss · Phase 5.1B |
| **source** | Phase B prompt rebalance 2026-07-14 |
| **status** | `fixed` |
| **user_input** | `Why did I save X?` vs `Tell me more about X` vs `Why should I read X?` |
| **agent_outputs** | Distinct `discuss_submode`; prompts differ (note-first vs catalog-led vs decide-now) |
| **automated_test** | `tests/test_discuss_synthesis.py` submode classification + prompt routing |

---

### TW-REG-157 — No-catalog why-saved honesty (Phase B)

| Field | Value |
|-------|-------|
| **category** | Discuss · Phase 5.1B |
| **source** | Telegram B smoke — custom want without catalog |
| **status** | `fixed` |
| **user_input** | `Why did I save [custom title]?` |
| **bot_response** | Uses note only; says no catalog blurb on file — no invented plot hedges |
| **automated_test** | Prompt addendum `NO_CATALOG_MEMORY_NOTE`; Suite 11B2 manual |

---

### TW-REG-158 — Friend-rec list is deterministic (Phase B)

| Field | Value |
|-------|-------|
| **category** | Discuss · friend memory · Phase 5.1B |
| **source** | Telegram — LLM enumeration drift on “What did Simon recommend?” |
| **status** | `fixed` |
| **user_input** | `What did Simon recommend?` |
| **bot_response** | Numbered list from `friend_recommendations` only (formatter, not free LLM list) |
| **automated_test** | `format_friend_rec_list_reply` / whisper memory tests; Suite 11B5 |

---

### TW-REG-159 — Soft Martian-energy must not become finished read (Phase B/C)

| Field | Value |
|-------|-------|
| **category** | Discuss · guard · Phase 5.1B/C |
| **source** | Telegram — PHM friend note “very Martian energy” leaked into ordinal why |
| **status** | `fixed` |
| **user_input** | `Why do you think I'll like number 2?` (PHM pick; user has not logged *The Martian*) |
| **observed_failure** | Reply implied finished *The Martian* from vibe metaphor + want note re-injection |
| **bot_response** | No unfinished Martian finished-read claim; may neutralize “Martian energy” metaphor |
| **automated_test** | `tests/test_observability.py` soft-cite guards; Suite 11B6 / 11C1 |

---

### TW-REG-160 — Preferred fit anchors / contrast picker (Phase C)

| Field | Value |
|-------|-------|
| **category** | Discuss · Phase 5.1C |
| **source** | Phase C implementation 2026-07-14 |
| **status** | `fixed` |
| **agent_outputs** | `pick_read_contrast_titles` ranks note/catalog overlap; weak scores → empty anchors |
| **bot_response** | Justify cites Preferred anchors with concrete trait or skips analogy |
| **automated_test** | `tests/test_discuss_synthesis.py` contrast scoring; `scripts/verify_discuss_synthesis.py` |

---

### TW-REG-161 — Justify / pick synthesis: no stretched cross-book analogies (Phase C)

| Field | Value |
|-------|-------|
| **category** | Discuss · Phase 5.1C |
| **source** | Telegram C smoke — Demon Copperhead ↔ PHM “problem-solving” |
| **status** | `fixed` (prompt + anchors); residual risk → A.5 |
| **user_input** | `Given my previous read books why do you think I'll like #3?` |
| **bot_response** | Concrete shared trait only; no vague “perspective / depth” bridges |
| **automated_test** | Suite 11C2; `CROSS_BOOK_FIT_RULES` in prompts |

---

### TW-REG-162 — Compare backlog uses flowing synthesis paragraphs (Phase C)

| Field | Value |
|-------|-------|
| **category** | Discuss · Phase 5.1C |
| **source** | User preference — compare format as blurb gold standard |
| **status** | `fixed` |
| **user_input** | `Compare East of Eden to Material World` |
| **bot_response** | 1–2 flowing paragraphs — not labeled mini-sections / Title A: Title B: fragments |
| **automated_test** | `MEMORY_COMPARE_ADDENDUM`; Suite 11C3 |

---

### TW-REG-163 — Discuss synthesis goldens route correctly (Phase C)

| Field | Value |
|-------|-------|
| **category** | Routing · Phase 5.1C |
| **source** | `research/scenarios/discuss_synthesis_gold.json` |
| **status** | `guard` |
| **user_input** | DS001–DS00x justify / ordinal / compare / why-should / friend-rec messages |
| **automated_test** | `python scripts/verify_discuss_synthesis.py` |

---

### TW-REG-164 — Recommend blurbs are synthesized paragraphs (Phase C+)

| Field | Value |
|-------|-------|
| **category** | Recommend UX · Phase 5.1C+ |
| **source** | Telegram 2026-07-14 — sectioned Why/About felt fragmented vs compare |
| **status** | `fixed` |
| **user_input** | Backlog or catalog recommend |
| **bot_response** | `1. *Title* by Author` + one English paragraph (fit + substance) — **no** `**Why…**` / `**About…**` headers |
| **automated_test** | `tests/test_recommend_notes.py` collapse/ensure; Suite 11C6 |

---

### TW-REG-165 — Recommend intro never casts capability doubt (Phase C+)

| Field | Value |
|-------|-------|
| **category** | Recommend UX · Phase 5.1C+ |
| **source** | Telegram — “With so many titles, it's tough to decide!” |
| **status** | `fixed` |
| **user_input** | `What should I read next?` |
| **bot_response** | Confident intro — no tough/hard to decide / overwhelming framing |
| **automated_test** | `test_sanitize_intro_strips_capability_doubt` |

---

### TW-REG-166 — Telegram italicizes book titles in recommend replies (Phase C+)

| Field | Value |
|-------|-------|
| **category** | Telegram format · Phase 5.1C+ |
| **source** | Telegram — raw `*` / quoted titles looked broken |
| **status** | `fixed` |
| **bot_response** | Recommend path sets `reply_parse_mode=HTML`; `*Title*` → `<i>Title</i>`; quoted pick titles normalized |
| **automated_test** | `test_normalize_title_markup_converts_quotes`; `telegram_format` markdown→HTML |

---

### TW-REG-167 — English-only recommend/discuss copy; no French OL paste (Phase C+)

| Field | Value |
|-------|-------|
| **category** | Recommend UX · Phase 5.1C+ |
| **source** | Telegram — *Doce cuentos peregrinos* About section pasted French Analyse: Contes… |
| **status** | `fixed` |
| **bot_response** | Prefers `llm_pitch_snippet`; suppresses non-English OL description |
| **automated_test** | `test_prefer_english_skips_french_description` |

---

### TW-REG-168 — Catalog rec blurbs use unique Phase C fit anchors (Phase C+)

| Field | Value |
|-------|-------|
| **category** | Recommend UX · Phase 5.1C+ |
| **source** | Telegram — all 3 catalog picks cited Why We Sleep + Man's Search + same boilerplate |
| **status** | `fixed` |
| **user_input** | `Recommend a book from the catalog` |
| **bot_response** | Per-pick Preferred fit anchors from thematic scoring; no identical “same kind of reader-reward” on every blurb |
| **automated_test** | `test_fit_anchors_differ_by_pick`; Suite 11C7 |

---

### TW-REG-169 — Recommend blurbs include catalog substance when available (Phase C+)

| Field | Value |
|-------|-------|
| **category** | Recommend UX · Phase 5.1C+ |
| **source** | Telegram backlog — note-only paragraphs missing what the book is |
| **status** | `fixed` |
| **bot_response** | When English pitch/description exists, blurb weaves substance (not note-only) |
| **automated_test** | `ensure_catalog_in_blurb` / `tests/test_recommend_notes.py` |

---

### TW-REG-170 — Soft fallback: empty contrast anchors skip forced read cite (Phase C)

| Field | Value |
|-------|-------|
| **category** | Discuss · recommend · Phase 5.1C |
| **source** | Phase C design — weak overlap should not force favorites |
| **status** | `fixed` |
| **agent_outputs** | Preferred fit anchors empty/weak → lead with catalog + ask |
| **automated_test** | Contrast min-score path in `pick_read_contrast_titles`; Suite 11C1 |

---

### TW-REG-171 — Phase A/B/C automated gate (bundle)

| Field | Value |
|-------|-------|
| **category** | Gate · Phase 5.1 |
| **source** | Sign-off checklist 2026-07-14 |
| **status** | `guard` |
| **automated_test** | `pytest tests/test_discuss_synthesis.py tests/test_memory_query_routing.py tests/test_observability.py tests/test_recommend_notes.py -q` + `python scripts/verify_discuss_synthesis.py` |

---

### TW-REG-172 — Suite 11 end-to-end Telegram smoke (manual)

| Field | Value |
|-------|-------|
| **category** | Manual smoke · Phase 5.1 |
| **source** | Telegram `tg:5988752925` 2026-07-13–14 |
| **status** | `guard` |
| **user_input** | Suite 11A–11C steps above |
| **bot_response** | All pass criteria in Suite 11 table |
| **automated_test** | Manual; TW-REG-152–170 for unit guards |

---

## Category H — Discuss focus, find_book pronouns & query-first rec

Manual playtest suites from CLI session `+15559999932` (2026-06-18). Each suite row maps to one or more `TW-REG-###` cases below.

### Suite 1 — Ordinal discuss focus → pronoun `find_book`

**Setup:** Log reads (e.g. *Dune*, *The Martian*, *Iron Flame*); get 3 recs (`Recommend something vibe-wise like my reads`).

| Step | User says | Expected route | Pass criteria |
|------|-----------|----------------|---------------|
| 1A | `tell me more about pick #1 — what kind of book is it?` | `discuss` | Q&A about pick #1 |
| 1A | `What about pick #2 makes you think I'll like it?` | `discuss` | Q&A about **pick #2** (not #1) |
| 1A | `Where can I find it?` | `find_book` | Links for **pick #2** title; status `Pulling up links…`; header must NOT say pick #1 or literal "it" |
| 1B | `Would the second pick work as an audiobook?` | `discuss` | Q&A about format — NOT `Pulling up links…` |
| 1B | `help me find it` | `find_book` | Links for last discussed pick (#2) |
| 1C | `more about #3` | `discuss` | Q&A about pick #3 |
| 1C | `Where can I get it on Libby?` | `find_book` | Links for pick #3 |

**Automated guards:** `scripts/verify_suite1_routing.py`, `tests/test_find_book_context.py`, `tests/test_discuss_utils.py`

---

### Suite 2 — Query-first recommendations (Part A)

**Setup:** Same user with sci-fi/epic read list.

| Step | User says | Expected retrieve mode | Pass criteria |
|------|-----------|------------------------|---------------|
| 2A | `recommend a book that is a comedy romance set in Asia` | `query_led=true`; `use_read_list_profile=false` | Why blurbs lead with **comedy/romance/Asia** — not every why citing *Dune*/*Martian*. Picks may be imperfect (catalog thin). |
| 2B | `recommend something vibe-wise like my reads` | `query_led=false`; `use_read_list_profile=true` | Picks reflect read-list taste; **no** anchor title `"my reads"` |
| 2C | `recommend a historical thriller set in Latin America` | `query_led=true` | Results skew historical/thriller/Latin America — not three *Dune* clones; why blurbs frame the ask |
| 2D | `Survival and hard sci-fi like The Martian — something similarly grounded` | anchor *The Martian* | Grounded survival sci-fi; Martian tie-in in why for at least one pick |

**Automated guards:** `tests/test_rec_query_decompose.py` (decomposer + query-led why fallback)

---

### Suite 3 — Quick smoke (2 flows)

After restart:

1. `Recommend something vibe-wise like my reads` → `What about pick #2 makes you think I'll like it?` → `Where can I find it?` → links for pick #2  
2. `recommend a comedy romance set in Asia` → new rec; why blurbs query-led

---

### TW-REG-070 — Discuss focus on pick #N → pronoun `find_book` resolves to last discussed pick

| Field | Value |
|-------|-------|
| **category** | Graph routing · session memory |
| **source** | CLI playtest Suite 1 (`+15559999932`); post-implementation fix 2026-06-18 |
| **status** | `fixed` |
| **user_input** | Multi-turn: discuss pick #1 → discuss pick #2 → `Where can I find it?` |
| **prerequisites** | 3 picks from prior `recommend`; `record_discuss_focus` after each discuss turn |
| **routing_decision** | Final turn: `["find_book"]` |
| **graph_path** | Turn 1–2: `intake → update` (discuss); Turn 3: `intake → update` (find_book) |
| **agent_outputs** | `find_book_session.focus_book_id` = pick #2 catalog id after discuss #2 |
| **bot_response** | Acquisition links header uses **pick #2 title** — not pick #1 |
| **observed_failure** | Resolved pick #1 (*The Burning Page*) when user had just discussed pick #2 (*Stories*) |
| **automated_test** | `tests/test_find_book_context.py::test_discuss_focus_chain_pick1_then_pick2_then_pronoun`, `scripts/verify_suite1_routing.py` |

---

### TW-REG-071 — Ordinal pick + format question → discuss, not `find_book`

| Field | Value |
|-------|-------|
| **category** | Graph routing |
| **source** | CLI playtest Suite 1B (`+15559999932`) |
| **status** | `fixed` |
| **user_input** | `Would the second pick work as an audiobook?` |
| **prerequisites** | Last recommendations in context (≥2 picks) |
| **routing_decision** | `["discuss"]` — planner must not override to `find_book` |
| **graph_path** | `intake → update` (discuss) |
| **bot_response** | Prose Q&A about audiobook suitability — NOT grouped acquisition links |
| **observed_failure** | Routed to `find_book`; showed links for *Stories* with long author string |
| **automated_test** | `tests/test_discuss_utils.py::test_audiobook_pick_question_is_discuss_not_find_book`, `scripts/verify_suite1_routing.py` |

---

### TW-REG-072 — `tell me more about book N` → discuss, not recommend

| Field | Value |
|-------|-------|
| **category** | Graph routing |
| **source** | CLI playtest Suite 1 (`+15559999932`) |
| **status** | `fixed` |
| **user_input** | `tell me more about book 3` |
| **prerequisites** | Last recommendations in context |
| **routing_decision** | `["discuss"]` — NOT `["recommend"]` via `redirect_discuss_to_recommend_topic` |
| **graph_path** | `intake → update` (discuss) |
| **bot_response** | Q&A about pick #3 — NOT `Searching the catalog…` |
| **observed_failure** | `extract_named_book_for_search` treated `"book 3"` as off-list topic → new catalog rec |
| **automated_test** | `tests/test_discuss_utils.py::test_tell_me_more_about_book_ordinal_is_discuss_not_recommend`, `scripts/verify_suite1_routing.py` |

---

### TW-REG-073 — Query-led rec: why blurbs lead with user criteria (not read-list default)

| Field | Value |
|-------|-------|
| **category** | Recommend UX · explain layer |
| **source** | CLI playtest Suite 2A (`+15559999932`); fix 2026-06-18 |
| **status** | `fixed` (explain); `partial` (pick relevance — catalog) |
| **user_input** | `recommend a book that is a comedy romance set in Asia` |
| **prerequisites** | Read list with sci-fi titles (*Dune*, *The Martian*, …); `query_led=true` after retrieve |
| **routing_decision** | `["recommend"]` |
| **graph_path** | `intake → retrieve → recommend → update` |
| **agent_outputs** | `query_led=true`; decomposer `use_read_list_profile=false` |
| **bot_response** | Intro frames comedy/romance/Asia; each `**Why I think you'll like this:**` opens with **that ask** — not boilerplate *"If you enjoyed Dune…"* on every pick |
| **observed_failure** | Retrieve/query-first worked but explain LLM anchored every why to read list |
| **automated_test** | `tests/test_rec_query_decompose.py::test_query_led_why_blurb_leads_with_ask`, `tests/test_rec_query_decompose.py::test_explain_prompt_includes_query_led_mode` |

---

### TW-REG-074 — `vibe-wise like my reads` uses read profile (no `"my reads"` anchor)

| Field | Value |
|-------|-------|
| **category** | Retrieve · decomposer |
| **source** | CLI playtest Suite 2B (`+15559999932`); fix 2026-06-18 |
| **status** | `fixed` |
| **user_input** | `recommend something vibe-wise like my reads` |
| **prerequisites** | Populated read list |
| **routing_decision** | `["recommend"]` |
| **graph_path** | `intake → retrieve → recommend → update` |
| **agent_outputs** | `use_read_list_profile=true`; `query_led=false`; `anchor_title` null (not `"my reads"`) |
| **bot_response** | Picks reflect read-list taste; why blurbs may cite read titles (expected for this ask) |
| **observed_failure** | `"my reads"` parsed as anchor title → query-led miss; odd picks (*Go Set a Watchman*, *Sandman*) |
| **automated_test** | `tests/test_rec_query_decompose.py::test_vague_read_history_still_uses_profile`, `test_my_reads_is_not_anchor_title`, `test_vibe_wise_like_my_reads_not_query_led` |

---

### TW-REG-075 — Query-first: historical thriller Latin America (retrieve intent)

| Field | Value |
|-------|-------|
| **category** | Retrieve · decomposer |
| **source** | CLI playtest Suite 2C (`+15559999932`) |
| **status** | `partial` (catalog coverage) |
| **user_input** | `recommend a historical thriller set in Latin America` |
| **routing_decision** | `["recommend"]` |
| **agent_outputs** | `query_led=true`; blob includes `Latin America`, `historical-fiction` |
| **bot_response** | At least one pick region-adjacent; why blurbs reference historical-thriller / Latin America ask |
| **observed_failure** | Only 1/3 picks Latin America (*Dark Ransom*); others WWII/London — catalog + metadata gap |
| **automated_test** | `tests/test_rec_query_decompose.py::test_query_first_comedy_romance_asia_not_read_profile` (decomposer pattern); manual Suite 2C |

---

### TW-REG-076 — Query-first: Martian anchor survival sci-fi (regression)

| Field | Value |
|-------|-------|
| **category** | Retrieve · anchor |
| **source** | CLI playtest Suite 2D; `scripts/verify_m16_step3.py` |
| **status** | `guard` |
| **user_input** | `Survival and hard sci-fi like The Martian — something similarly grounded` |
| **routing_decision** | `["recommend"]` |
| **agent_outputs** | `anchor_title`: *The Martian*; `query_led=true` |
| **bot_response** | Survival / hard sci-fi picks; at least one why cites Martian-style grounded survival |
| **automated_test** | `tests/test_rec_query_decompose.py::test_golden_anchor_queries_in_catalog`, `test_extract_anchor_like_martian_em_dash` |

---

### TW-REG-077 — Recommend explain streams token-by-token (CLI UX)

| Field | Value |
|-------|-------|
| **category** | Streaming UX |
| **source** | User feedback 2026-06-18; `app/nodes/recommend.py` |
| **status** | `fixed` |
| **user_input** | Any recommend turn with `STREAM=1` (default in `chat_cli`) |
| **prerequisites** | `rerank_locked=true` (M1.6 path) or legacy stream path |
| **graph_path** | `intake → retrieve → recommend → update` |
| **bot_response** | Text appears under `Bot:` **during** `Writing your picks…` — not one block after ~45s silence |
| **observed_failure** | `explain_recommendations_stream` buffered all tokens then dumped at once |
| **automated_test** | `tests/test_reranker.py::test_recommend_node_rerank_locked_streams_explanation` (stdout capture) |

---

### TW-REG-078 — Suite 3 smoke: discuss focus + query-led in one session

| Field | Value |
|-------|-------|
| **category** | Manual smoke |
| **source** | Post-fix verification checklist 2026-06-18 |
| **status** | `guard` |
| **user_input** | Flow A: rec → discuss pick #2 → `Where can I find it?`; Flow B: `recommend a comedy romance set in Asia` |
| **bot_response** | Flow A: pick #2 links; Flow B: query-led why blurbs |
| **automated_test** | `scripts/verify_suite1_routing.py` (Flow A routing); Suite 2A manual / TW-REG-073 guards |
