# TomeWhisperer Regression Case Catalog

Living catalog of **real** inputs and expected outcomes from beta sessions, CLI debugging, and automated tests. **Do not add fabricated scenarios** — only cases we have actually hit or encoded in `tests/`.

**Purpose:** Review before releases; drive future golden/e2e tests; track open vs fixed bugs aligned with `docs/PRODUCT_ROADMAP.md`.

**How to run automated guards today:**

```bash
pytest tests/test_retrieve_pipeline.py tests/test_rec_dedupe.py tests/test_golden_transcripts.py tests/test_discuss_utils.py tests/test_taste.py \
  tests/test_observability.py tests/test_rec_constraints.py tests/test_list_remove.py \
  tests/test_p0.py tests/test_e2e.py -q
```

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
| **bot_response** | `*Books You've Read*` (or equivalent); titles from DB — **not** LLM memory essay |
| **automated_test** | `test_golden_routing`, `test_plain_list_still_works` |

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
| **source** | README acceptance; `test_us4_list_want` |
| **status** | `fixed` |
| **user_input** | `list` (with want items in DB) |
| **routing_decision** | `["list"]` |
| **bot_response** | `Want List`; shows saved titles |
| **automated_test** | `test_us4_list_want` |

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
| **partial** | 4 | TW-REG-003, 007, 042, 045 |
| **fixed** | 22+ | Keep pytest green |
| **guard** | 10+ | Heuristic/unit only — add e2e where marked |

---

## Planned cases (do NOT add until observed)

These are in `docs/PRODUCT_ROADMAP.md` but **not** yet real test rows:

- Taste pillar auto-extract — after P1.1  
- Full regression YAML runner — after cases stabilize  
- Catalog backfill auto vs manual queue — after P1.2  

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
