# TomeWhisperer Post-Playtest Regression Catalog

Living catalog for **post-playtest** features (photo ingest, capture family, memory surfaces, Whisper polish). Companion to [`REGRESSION_CASES.md`](./REGRESSION_CASES.md) (pre-playtest / M1–M1.7a graph cases).

**Do not add fabricated scenarios** — only cases we have actually hit (Telegram playtest, fixtures, pytest).

**Purpose**
- Protect photo / screenshot ingest quality as OCR heuristics grow
- Separate **high-res fixtures** from **Telegram-compressed** downloads (they diverge)
- Record failure modes, forbidden junk, and fix class (pattern vs book-specific)
- Drive gates before release without loosening older gold

**IDs**
| Prefix | Scope |
|--------|--------|
| `PP-PHOTO-###` | Image ingest (OCR → preview → confirm constraints) |
| `PP-CAP-###` | Capture family (paste / import confirm UX) |
| `PP-PROV-###` | Provenance writers (photo / paste / whisper metadata) |
| `PP-MEM-###` | Memory **query** surfaces (“why is this here” / Read next) |
| `PP-WHISPER-###` | Friend whisper redeem UX (incl. already-on-TBR) |

Pre-playtest graph cases remain `TW-REG-###` in `REGRESSION_CASES.md`.

---

## How to run

### Fast unit guards (no Vision / no DB catalog required)

```bash
pytest tests/test_photo_screenshot.py tests/test_photo_ocr.py \
  tests/test_photo_import_preview.py tests/test_photo_import_apply.py \
  tests/test_photo_import_telegram.py -q
```

### Locked photo gold pack (macOS Apple Vision + local catalog)

```bash
# Locked set only (must stay green)
python scripts/verify_photo_ingest_gold.py --locked

# Locked + extended screenshots
python scripts/verify_photo_ingest_gold.py --all
```

Requires: `data/tomewhisperer.db`, macOS Vision OCR (`ocrmac`), seeds for gold titles where needed.

### Combined post-playtest smoke (recommended before merge touching capture / provenance)

```bash
pytest tests/test_photo_screenshot.py tests/test_photo_ocr.py \
  tests/test_photo_import_preview.py tests/test_photo_import_apply.py \
  tests/test_photo_import_telegram.py \
  tests/test_provenance.py tests/test_provenance_phase_c.py \
  tests/test_provenance_phase_d.py tests/test_whisper_redeem.py -q \
  && python scripts/verify_photo_ingest_gold.py --locked
```

### M1.91 provenance / whisper only (no Vision)

```bash
pytest tests/test_provenance.py tests/test_provenance_phase_c.py \
  tests/test_provenance_phase_d.py tests/test_whisper_redeem.py \
  tests/test_onboarding_import.py -q
```

---

## Process: learn from failures without regressions

1. **Reproduce with the real bytes** — copy Telegram `data/uploads/photo_ingest/_inbox/...` into `tests/fixtures/photo_ingest/<name>_telegram.jpg` (never only the original phone screenshot).
2. **Write gold** — `<name>.gold.json` = books a human clearly sees (`title` + `author`).
3. **Record the failure** — add `PP-PHOTO-###` below + entry in [`fixtures/photo_ingest/MANIFEST.json`](./fixtures/photo_ingest/MANIFEST.json) with:
   - `ocr_failure_modes_fixed`
   - `forbidden_candidates` / `forbidden_authors`
   - `min_catalog_hit_recall` / `min_confident_rows`
4. **Prefer pattern fixes** (chrome filter, author adjacency, comma authors, grid authored-only). Book-specific repairs are last resort and must be noted as `fix_class: book_specific`.
5. **Never lower an old threshold** to pass a new image. Add a new case; keep the old one locked.
6. **Gate** — `--locked` must pass before merging photo changes.

---

## Field glossary (photo)

| Field | Meaning |
|-------|---------|
| **id** | `PP-PHOTO-###` |
| **image** | Path under `tests/fixtures/photo_ingest/` |
| **gold** | Sibling `.gold.json` |
| **kind** | `cover` \| `shelf` \| `amazon` \| `instagram` \| `tiktok_stack` \| `social_grid` \| `audible` \| `*_telegram` |
| **source** | Where we first saw it |
| **status** | `guard` \| `fixed` \| `open` \| `partial` |
| **min_catalog_hit_recall** | Fraction of gold titles that must catalog-match in preview |
| **min_confident_rows** | Optional: rows with `needs_review=false` |
| **forbidden_candidates** | Titles that must **not** appear (junk regressions) |
| **forbidden_authors** | Authors that must **not** be paired |
| **ocr_failure_modes** | What broke (historical) |
| **fix_class** | `pattern` \| `book_specific` \| `mixed` |
| **automated_test** | Pytest / verify script |

---

## Locked gold pack (must stay green)

Machine-readable source of truth: [`fixtures/photo_ingest/MANIFEST.json`](./fixtures/photo_ingest/MANIFEST.json) → `"locked"`.

| ID | Image | Kind | Recall | Notes |
|----|-------|------|--------|-------|
| PP-PHOTO-001 | `cover_01.jpg` | cover | 1.0 | Anna Karenina |
| PP-PHOTO-010 | `screenshot_01.jpg` | amazon | 1.0 | Solitaire Mystery |
| PP-PHOTO-011 | `screenshot_02.jpg` | instagram | 1.0 | Rebel Witch |
| PP-PHOTO-020 | `screenshot_06.jpg` | social_grid | 1.0 | 2×3 collage (hi-res) |
| **PP-PHOTO-021** | **`screenshot_06_telegram.jpg`** | social_grid_telegram | **1.0** | **Telegram bytes — 6 confident** |
| PP-PHOTO-030 | `screenshot_11.jpg` | audible | 1.0 | Yesteryear (hi-res) |
| **PP-PHOTO-031** | **`screenshot_11_telegram.jpg`** | audible_telegram | **1.0** | **Telegram bytes — Burke, not chapter crumb** |
| PP-PHOTO-040 | `shelf_01.jpg` | shelf | ≥0.5 | Dense shelf / glare OK |

**Rule of thumb:** If hi-res passes and Telegram fails, the Telegram fixture is the regression that matters for users.

---

## Category P — Photo / screenshot ingest

### PP-PHOTO-001 — Single cover (Anna Karenina)

| Field | Value |
|-------|-------|
| **image** | `cover_01.jpg` |
| **kind** | cover |
| **source** | M1.9 Slice A fixture |
| **status** | `guard` |
| **gold** | Anna Karenina \| Tolstoy (see `.gold.json`) |
| **min_catalog_hit_recall** | 1.0 |
| **fix_class** | pattern |
| **automated_test** | `verify_photo_ingest_gold.py --locked`; Slice A smoke |

---

### PP-PHOTO-010 — Amazon screenshot (Solitaire Mystery)

| Field | Value |
|-------|-------|
| **image** | `screenshot_01.jpg` |
| **kind** | amazon |
| **source** | M1.9 Slice E |
| **status** | `fixed` |
| **ocr_failure_modes** | Search chrome, price, Goodreads rating mistaken for title |
| **forbidden_candidates** | Search or ask…, Format: Paperback, price lines |
| **min_catalog_hit_recall** | 1.0 |
| **fix_class** | pattern (chrome detect + ranking) |
| **automated_test** | `test_polish_amazon_prefers_solitaire`; gold verify |

---

### PP-PHOTO-011 — Instagram / BookTok (Rebel Witch)

| Field | Value |
|-------|-------|
| **image** | `screenshot_02.jpg` |
| **kind** | instagram |
| **source** | M1.9 Slice E |
| **status** | `fixed` |
| **ocr_failure_modes** | Add comment / Vote / handle chrome; stacked ALL-CAPS cover |
| **min_catalog_hit_recall** | 1.0 |
| **fix_class** | pattern |
| **automated_test** | `test_polish_instagram_prefers_rebel_witch`; gold verify |

---

### PP-PHOTO-020 — Social 2×3 cover grid (hi-res)

| Field | Value |
|-------|-------|
| **image** | `screenshot_06.jpg` |
| **kind** | social_grid |
| **source** | Playtest collage (Goodreads most-read style) |
| **status** | `fixed` |
| **gold** | 6 titles — Vacation, Heart the Lover, Wedding People, Wild Dark Shore, Wuthering Heights, Theo of Golden |
| **min_catalog_hit_recall** | 1.0 |
| **min_confident_rows** | 6 |
| **fix_class** | mixed (grid polish + some repairs) |
| **automated_test** | gold verify locked |

---

### PP-PHOTO-021 — Social 2×3 grid (Telegram compressed) ⚡ user-critical

| Field | Value |
|-------|-------|
| **image** | `screenshot_06_telegram.jpg` |
| **gold** | same as `screenshot_06.gold.json` |
| **kind** | social_grid_telegram |
| **source** | Telegram `getFile` download 2026-07-31 (`7d220148…jpg`); user report: only WH / partial confident |
| **status** | `fixed` |
| **observed_failure** | 3 confident + junk customs; missing Vacation / Heart; `Theo & Golden`; `Wild Dark Shore Charlotte` \| `Mcco Naghy` |
| **ocr_failure_modes** | `EMILY, HENRY` comma; `Heart / the \\ / Lover`; `MCCO NAGHY`; `Theo & Golden`; author glued into title |
| **forbidden_candidates** | Theo & Golden; The Heights; The Mcconaghy; Wild Dark Shore Charlotte |
| **min_catalog_hit_recall** | 1.0 |
| **min_confident_rows** | 6 |
| **fix_class** | mixed — pattern (comma authors, split surname, adjacency, grid authored-only) + book-specific repairs (Theo &, McConaghy, Wedding blurb) |
| **automated_test** | `verify_photo_ingest_gold.py --locked` |

---

### PP-PHOTO-030 — Audible (Yesteryear, hi-res)

| Field | Value |
|-------|-------|
| **image** | `screenshot_11.jpg` |
| **kind** | audible |
| **source** | Playtest Audible screenshot |
| **status** | `fixed` |
| **ocr_failure_modes** | Marketing subtitle “GMA Book Club Pick”; Narrated chrome |
| **min_catalog_hit_recall** | 1.0 |
| **fix_class** | pattern |
| **automated_test** | gold verify locked |

---

### PP-PHOTO-031 — Audible (Yesteryear, Telegram compressed) ⚡ user-critical

| Field | Value |
|-------|-------|
| **image** | `screenshot_11_telegram.jpg` |
| **gold** | same as `screenshot_11.gold.json` |
| **kind** | audible_telegram |
| **source** | Telegram download 2026-07-31 (`fe0c500d…jpg`); user report: custom `Yesteryear — Americal Search` |
| **status** | `fixed` |
| **observed_failure** | Author = Americal Search or Guy Kelton Jones I (chapter list); catalog miss → custom |
| **ocr_failure_modes** | Search UI crumb as author; chapter character before cover title wins author-first pairing |
| **forbidden_authors** | Americal Search; Guy Kelton Jones; Rebecca Lowman (narrator) |
| **required_author_substr** | burke |
| **min_catalog_hit_recall** | 1.0 |
| **min_confident_rows** | 1 |
| **fix_class** | pattern (chrome author filter + title→author adjacency preference) |
| **automated_test** | `verify_photo_ingest_gold.py --locked`; `test_audible_yesteryear_filters_narrated_chrome` |

---

### PP-PHOTO-040 — Dense shelf (shelf_01)

| Field | Value |
|-------|-------|
| **image** | `shelf_01.jpg` |
| **kind** | shelf |
| **source** | M1.9 Slice A/B |
| **status** | `guard` |
| **min_catalog_hit_recall** | 0.5 |
| **notes** | `kind=none` screenshot polish must **not** run; spine pairing must not invent cross-spine authors |
| **fix_class** | pattern |
| **automated_test** | gold verify locked; shelf unit tests in `test_photo_ocr.py` |

---

### Extended screenshots (not in `--locked`, run with `--all`)

| ID | Image | Gold title |
|----|-------|------------|
| PP-PHOTO-012 | `screenshot_03.jpg` | The Assistant |
| PP-PHOTO-013 | `screenshot_04.jpg` | The Hating Game |
| PP-PHOTO-014 | `screenshot_05.jpg` | The Bright Years |
| PP-PHOTO-015 | `screenshot_07.png` | Lore Olympus |
| PP-PHOTO-016 | `screenshot_08.png` | A Darker Shade of Magic |
| PP-PHOTO-017 | `screenshot_09.jpg` | Blood of Hercules |
| PP-PHOTO-018 | `screenshot_10.jpg` | Whistler |

Shelves `shelf_02`–`shelf_19` remain available for OCR eval / A-B cleaner experiments; they are **not** in the locked pack until promoted after a stable baseline.

---

## Product constraints (every photo case)

| Constraint | Expected |
|------------|----------|
| Confirm before import | Preview only; no silent bulk write |
| No recommend on scan turn | Photo handler must not call catalog recommend |
| Custom vs catalog | Unmatched titles may be custom/`needs_review`, never invent catalog IDs |
| Shelf vs screenshot | Shelf photos (`kind=none`) must not apply social chrome ranking |

Telegram UX guards: `tests/test_photo_import_telegram.py`.

---

## Category M — Memory query experiences (beta targets)

These are the **query surfaces** that make memory useful. Write-side provenance is **PP-PROV** / **PP-WHISPER**; this table is **read/query** behavior.

| ID | Experience | Status today | Target beta behavior | Related |
|----|------------|--------------|----------------------|---------|
| PP-MEM-001 | **Why is this here?** | **`fixed`** (2026-08-06) | Cite **all** provenance; fail closed; sectioned Why/Who/What-I-thought | **M1.73** ✅ |
| PP-MEM-001b | **Who recommended [title]?** | **`fixed`** (2026-08-06) | Book-centric; every friend; ≠ friend-list ask | **M1.73** ✅ |
| PP-MEM-001c | **What did I think about [title]?** | **`fixed`** (2026-08-06) | User note first; friends secondary | **M1.73** ✅ |
| PP-MEM-001d | **Meaning-recovery Synthesis (Why/Who)** | **`fixed`** (2026-08-07) | Rich person↔book Synthesis (not N-friends filler / dry templates); Memory=receipts; About=catalog | **M1.73b** ✅ |
| PP-MEM-002 | **Read next** | Partial — backlog-first recommend | Cite memory; exclude currently-reading | M1.8 · M1.71 |
| PP-MEM-003 | **What did [person] recommend?** | Partial — friend memory | List that friend’s books only; no invent | M1.72 |
| PP-MEM-003b | **What did I save from [label]?** | Open | BookTok / Lex / podcast via `source_label` | M1.72 |
| PP-MEM-003c | **What is everyone recommending?** | Open | Titles with ≥2 distinct people/labels | M1.72 |
| PP-MEM-004 | **Books that excited me / mood** | Weak | Ground in notes/reactions | discuss + notes |
| PP-MEM-005 | **Finish → capture thought** | Partial — log_read notes | Default reflection after finish | M1.71 |
| PP-MEM-006 | **Started / currently reading** | Open | Start date/status | M1.71 |
| PP-MEM-007 | **While-reading memories** | Deferred | Mid-read quotes | M1.71 Phase 2 |

**Rule:** PP-MEM-001 / 001b / 001c marked `fixed` after M1.73.6 automated smoke (S1–S3) + Anathem/Dune TG playtest. **PP-MEM-001d** marked `fixed` after M1.73b Phase 4 (TC1–TC10 + Klara/Anathem quality lock, 2026-08-07). Other PP-MEM rows stay open until their milestones.

---

## Category W — Whisper (post-playtest / M1.91.E)

### PP-WHISPER-001 — First redeem → want + whisper provenance

| Field | Value |
|-------|-------|
| **status** | `fixed` (2026-08-06) |
| **source** | M1.91 C2 · E3 Anathem playtest |
| **user_msg** | Open deep link `t.me/<bot>?start=whisper_<token>` (first friend; title **not** on want) |
| **expected** | Card: friend name + note + **Add to TBR**. After tap: want row; `friend_recommendations` row; `recommended_by_friend` + `added_to_tbr` events with `source_type=whisper` |
| **forbidden** | Silent write on link open (no tap); inventing catalog blurb as the friend’s note |
| **automated_test** | `tests/test_whisper_redeem.py` · `tests/test_provenance_phase_c.py` |

### PP-WHISPER-002 — Already on Want/Read → Add/Skip (smart memory)

| Field | Value |
|-------|-------|
| **status** | `fixed` (inbox smart Add) |
| **source** | PP18 → simplified to two CTAs |
| **user_msg** | Open whisper for a title **already** on want or read |
| **expected** | Card explains already on shelf; buttons **Add** / **Skip** only |
| **Add** | Memory/receipts only (merge note + friend row/event); no duplicate shelf row; mark redeemed |
| **Skip** | Mark redeemed; no memory writes |
| **automated_test** | `tests/test_whisper_redeem.py` (`test_build_whisper_redeem_view_already_on_want_uses_add_skip`, `test_redeem_on_read_list_merges_note_only`, decline/redeem friends tests) |

### PP-WHISPER-003 — Multi-friend same title (append-only)

| Field | Value |
|-------|-------|
| **status** | `fixed` (write-side) · query still open → PP-MEM-001 / M1.73 |
| **source** | E3 2026-08-06 — Anathem: Maya + Jordan + Priya |
| **setup** | `python scripts/create_whisper_deep_links.py --title "Anathem" --author "Neal Stephenson"` |
| **expected** | 3 distinct `friend_recommendations` rows; 3 `recommended_by_friend` events; one want row (not 3 duplicates) |
| **note** | Rolled-up `want_note` may only show first friend line; **source of truth** = friend rows + events |
| **automated_test** | phase_c second-redeem merge · manual Suite PP-C |

### PP-WHISPER-004 — Already-read whisper CTA

| Field | Value |
|-------|-------|
| **status** | `fixed` (smart Add) |
| **expected** | Distinct copy (“You’ve already read…”) + **Add** / **Skip**; Add merges read note + friend memory |
| **automated_test** | `test_redeem_on_read_list_merges_note_only` |

### PP-WHISPER-005 — Sender outbox “what did I tell X?”

| Field | Value |
|-------|-------|
| **status** | `open` / deferred |
| **related** | M1.696 v0.2 |

---

## Category C — Capture family (paste / confirm UX)

### PP-CAP-001 — Paste import + notes

| Field | Value |
|-------|-------|
| **status** | `fixed` / guarded |
| **user_msg** | Multiline want/read paste with notes |
| **expected** | Import writers; notes persisted; Reading Memory confirm + shared menu |
| **automated_test** | TW-REG-079+ · `tests/test_provenance_phase_c.py` · `tests/test_onboarding_import.py` |

### PP-CAP-002 — Goodreads CSV

| Field | Value |
|-------|-------|
| **status** | `open` |
| **related** | M1.68b |

### PP-CAP-003 — URL ingest

| Field | Value |
|-------|-------|
| **status** | `open` |
| **related** | M1.92 |

### PP-CAP-004 — Shared Reading Memory confirm + menu (D5–D6)

| Field | Value |
|-------|-------|
| **status** | `fixed` (M1.91.D5–D6) |
| **expected** | After want **or** read import: “Reading Memory” language + shared next-steps menu; “paste anytime” when **not** mid HAVE→WANT split; ~90s nudge **only** on true split continuation |
| **automated_test** | `tests/test_provenance_phase_d.py` |

### PP-CAP-005 — Annotated one-liners keep provenance (C5)

| Field | Value |
|-------|-------|
| **status** | `fixed` |
| **examples** | `Want: Project Hail Mary because Anna recommended it` · `Bought Circe after hearing Lex Fridman mention it` · `Title — from the bookstore shelf` |
| **expected** | Routes `import_*` (not bare `add_want`/`log_read`); free-text note stored **exactly** when present; structured person/label in event metadata |
| **forbidden** | Synthesizing a mangled quote that joins structured `via…` with user text into one fake citation |
| **automated_test** | `tests/test_provenance_phase_c.py` |

### PP-CAP-006 — Custom title prefix collision (Zine)

| Field | Value |
|-------|-------|
| **status** | `fixed` |
| **user_msg** | `Want: My Local Zine Title Two - from the bookstore shelf` when `My Local Zine Title` already exists |
| **expected** | Separate custom row; note on **Two**; no collapse into shorter title |
| **automated_test** | `tests/test_provenance_phase_c.py` |

### PP-CAP-007 — Unannotated short chat stays short (D9)

| Field | Value |
|-------|-------|
| **status** | `documented` / intentional |
| **user_msg** | `I finished Circe` / `Add The Left Hand of Darkness to my want list` |
| **expected** | Short confirm (`I've saved *X*…` / already-read message); **not** full import menu family |
| **automated_test** | Intake routing · playtest |

### PP-CAP-008 — Explicit add-want not backlog recommend (E2)

| Field | Value |
|-------|-------|
| **status** | `fixed` |
| **user_msg** | `Add The Left Hand of Darkness to my want list` (title not finished) |
| **expected** | `action_plan: ["add_want"]` — **not** backlog `recommend` of 3 custom wants |
| **playtest** | 2026-08-05 interaction 1091 — pass |
| **automated_test** | `tests/test_provenance_phase_c.py::test_add_title_to_want_list_not_backlog_recommend` |

### PP-CAP-009 — Already-read on want-add keeps note + clear copy

| Field | Value |
|-------|-------|
| **status** | `fixed` |
| **user_msg** | Want paste / add for a title already on **read** |
| **expected** | Cannot add to want; if note supplied → kept on read; copy explains that |
| **automated_test** | `tests/test_provenance_phase_c.py` · want_list_log helpers |

### PP-CAP-010 — Note-only re-import lead copy (D7)

| Field | Value |
|-------|-------|
| **status** | `fixed` |
| **expected** | Lead with “already in Reading Memory — only saved personal notes…” — not “nothing new added” as headline |
| **automated_test** | `tests/test_provenance_phase_d.py` |

---

## Category Pv — Provenance writers (M1.91)

| ID | Case | Status | Expected | Automated |
|----|------|--------|----------|-----------|
| PP-PROV-001 | Paste writes `source_type=paste` + person/label when parsed | `fixed` | Event metadata keys present | `test_provenance_phase_c.py` |
| PP-PROV-002 | Whisper redeem writes `source_type=whisper` + friend row | `fixed` | Friend row + events | `test_whisper_redeem.py` · phase_c |
| PP-PROV-003 | Photo apply writes `source_type=photo\|screenshot` + reason when supplied | `fixed` | Note when `--reason` / API reason | `test_photo_import_apply.py` · `smoke_m191_provenance_demo.py` |
| PP-PROV-004 | Re-save / second source appends event (does not wipe prior) | `fixed` | Append + merge helpers | phase_c C4 |
| PP-PROV-005 | Free-text note quote integrity on save | `fixed` | Exact user text in note when free-text present | phase_c · prompts why-saved addendum |
| PP-PROV-006 | Multi-source WHY cites every friend | `open` | “Maya said… Jordan said…” | **M1.73** (PP-MEM-001) |

**Confirm route map (D9 — intentional):**

| Trigger | Route | Confirm style |
|---------|--------|---------------|
| Multiline / section headers / annotated one-liner | `import_*` | Reading Memory + anytime line + shared menu |
| Split HAVE→WANT first chunk | `import_reads` + pending | Same menu **plus** soft ~90s want nudge |
| Unannotated single finish / add | `log_read` / `add_want` | Short one-liner (intentional) |
| Whisper first redeem | Add to TBR | Reading Memory + shared menu |
| Whisper already-on-TBR | Yes/No perspective | Append or decline (PP18) |
| Photo confirm | photo apply | Reading Memory + shared menu |

**Demo seed:** `python scripts/smoke_m191_provenance_demo.py` (+ `--with-photo`).  
**Whisper deep links (no auto-redeem):** `python scripts/create_whisper_deep_links.py --title "Anathem"`.

---

## Manual Suite PP-A — Photo Telegram (15 min)

1. Restart `python scripts/run_telegram_polling.py` after any `app/photo_*.py` change.
2. Send `screenshot_06` (or the collage) as a **photo** (not file, unless document path is intended).
3. Expect **6 confident** catalog rows; no `Theo & Golden` / `Mcco Naghy` customs.
4. Send Audible Yesteryear screenshot.
5. Expect **1 confident** Yesteryear — Caro Claire Burke (not Search / narrator / chapter name).
6. Import confident only → want list grows; no recommend in same turn.
7. If fail: save inbox JPEG → new `*_telegram` fixture → new PP-PHOTO case before fixing.

**Note:** Photo **reason** / “Why save these?” (B4) is **deferred** — do not expect caption→note or post-import why prompt yet.

---

## Manual Suite PP-B — Memory query beta (M1.73) ✅ automated core

**Automated (required):**
```bash
./tomewhisperer/bin/python -m pytest \
  tests/test_m173_routing.py \
  tests/test_m173_multisource.py \
  tests/test_m173_smoke_shapes.py \
  tests/test_memory_discuss.py -q
```

**Manual (optional spot-check on Telegram):**
1. Dense shelf: paste + whisper + photo (photo reason UI still → M1.91b).
2. `why did I save [title]?` → cites **all** stored sources (PP-MEM-001). Multi-friend: Anathem / Maya+Jordan+Priya — playtest ✅ 2026-08-06.
3. `who recommended [title]?` → book-centric; lists every friend on file.
4. `what did I think about [title]?` → user note first; friends secondary.
5. `what did [friend] recommend?` → only their rows (unchanged friend-list path).
6. **Smoke shapes S1–S3:** automated in `tests/test_m173_smoke_shapes.py` (only-your-note · one-friend · custom-title).

**Playtest result (2026-08-06):** Why/Who/Tell-me-more/What-I-thought OK after assembly harden. Suite PP-B core closed with M1.73.6.

---

## Manual Suite PP-D — Meaning-recovery Synthesis (M1.73b Phase 4) ✅

**Contract:** PP19 — Synthesis = person↔book meaning recovery; **Memory (raw)** = exact receipts; **About** = catalog only. Job 2 (“why read **now**?”) is **not** this suite → M1.8.

**Automated (required):**
```bash
./tomewhisperer/bin/python -m pytest \
  tests/test_m173b_phase1_prompts.py \
  tests/test_m173b_phase2_facts.py \
  tests/test_m173b_phase3_postprocess.py \
  tests/test_m173_smoke_shapes.py \
  tests/test_memory_query_routing.py \
  tests/test_observability.py -q
```

**Setup (Telegram `tg:5988752925` or equivalent dense demo user):**
- Anathem: user note + Maya / Jordan / Priya whispers (Suite PP-C)
- Klara: Elena whisper only (no user note)
- Circe: Lex Fridman capture note (no mythology-as-save-reason)
- Educated (or similar): on list, empty note + friends
- Optional: Atomic Habits (note only); Martian (finished + note)

**Restart** `python scripts/run_telegram_polling.py` before the pass.

### TC table (live)

| ID | Ask | Expect Synthesis | Expect Memory | Expect About | Must **not** |
|----|-----|------------------|---------------|--------------|--------------|
| **TC1** | `Why did I save Anathem?` | User denseness note + **all three** friends (Maya/Jordan/Priya); rich weave OK | Exact note + 3 whispers | Catalog 1–2 complete sentences | “N friends also pointed you here” as whole Synthesis; awkward `*Priya* highlighted reminds me…` append |
| **TC2** | `Who recommended Anathem?` | Lead with Maya/Jordan/Priya angles; **append user note** (“Your own note reflects… denseness…”) | Same receipts | Catalog complete (not mid-cut `...`) | Open with “You saved…”; omit user note when one exists |
| **TC3** | `Why did I save Atomic Habits?` (note only) | Leads with note (“start before Monday”) | Note only | Catalog OK | Invented friends |
| **TC4** | `Why did I save Klara and the Sun?` | **Rich** 2-sentence shape naming Elena (playtest gold). Accepted lead: “You saved… drawn to… *Elena*’s recommendation…”. Memory still shows Elena whisper | Elena quote only | Catalog OK | Dry “That’s the reason on file…”; one-liner “You noted its impact…”; catalog genre lecture without Elena |
| **TC5** | `Why did I save Educated?` | Honest short — nothing on file | Empty / nothing on file | Catalog OK | Invented diary / life stage / shelf taste as memory |
| **TC6** | `Why did I save The Martian?` | Note (flight home); status/rating nice-to-have | Note | Catalog OK | Fake finish facts |
| **TC7** | `Why did I save Circe?` | Lex Fridman / “slow then gorgeous” | Note with Lex | Catalog OK (myth plot OK **here**) | **Mythology / historical fiction** as the save reason in Synthesis |
| **TC8** | Why with shelf echo | ≤1 finished-read comparison or none | This title only | Catalog OK | Dump many finished reads / default Foundation |
| **TC9** | Any Why/Who with catalog | No Goodreads-style plot dump in Synthesis | No catalog sentences | Plot lives here | Synthesis that could pass as a blurb |
| **TC10** | `Why should I read Anathem now?` | Decide-now pitch — **not** Memory/Synthesis/About Why layout | — | — | Treating Job 2 as M1.73b Why |

### Playtest gold shapes (do not “fix” these away)

**Klara (friend-only) — accepted 2026-08-07 (#1175):**
```
Memory: Elena whisper quote
Synthesis: You saved *Klara…* because you were drawn to its quiet and devastating narrative…
           *Elena*’s recommendation highlighted how it pairs perfectly with the Ishiguro…
About: catalog
```
Attribution purity note: leading with Elena is stricter; leading with “You saved…” + naming Elena was **preferred in playtest** for warmth. Memory (raw) remains the receipt. Do **not** collapse to dry default templates.

**Anathem Why — accepted (#1173):**
User denseness anchor + “friends like *Maya*, *Jordan*, and *Priya*… further solidified…”.

**Anathem Who — accepted (#1176):**
All three friends with angles + “Your own note reflects… denseness…”.

### Learnings / anti-patterns (M1.73b)

| Learning | Do | Don't |
|----------|----|-------|
| Post-process vs LLM prose | Upgrade **thin stubs** only; leave rich LLM drafts alone when friends are named | Force-replace good Synthesis with dry “reason on file” templates |
| Under-attribution | Prefer preferred weave naming **all** friends; or leave 2-of-3 alone if weave would be awkward | Append `*Priya* highlighted reminds me…` |
| Friend-only Why | Rich 2-sentence Klara shape; Memory shows friend | Attribute whisper under “You wrote:” |
| Genres metadata | Omit Genres from Why/Who prompt; strip ungrounded genre sentences | Let Mythology / Historical Fiction become the save reason (Circe) |
| About truncation | Complete sentences; replace `...` stubs with catalog blurb | Hard `max_len=420` mid-word cuts |
| Empty evidence | Honest “nothing on file” | Invent diary; soft shelf-guess → **M1.73c.4** (parked) |
| Who + user note | Always acknowledge denseness / own note when on file | Friend-only Who when user note exists |
| Job 2 | Separate route / prompt | Fold “read now” into Why-saved |

**Playtest result (2026-08-07):** Phase 4 PASS after Klara rich-upgrade + Who user-note append. Soft/parked: Educated shelf hypothesis (M1.73c.4); light taste-padding on note-only; Elena-first vs You-saved lead (accepted).

---

## Manual Suite PP-C — Whisper multi-friend + already-on-TBR (M1.91.E3) ✅

1. Restart Telegram polling.
2. `python scripts/create_whisper_deep_links.py --title "Anathem" --author "Neal Stephenson"`.
3. Open **link 1 (Maya)** in Telegram → **Add to TBR** → book on want.
4. Open **link 2 (Jordan)** → must show **Yes/No** (not Add to TBR) → **Yes**.
5. Open **link 3 (Priya)** → Yes (or No once to verify skip).
6. SQL / agent check: 3 `friend_recommendations` + 3 `recommended_by_friend` for Anathem.
7. Optional: `What did Maya recommend?` — may list Maya; full multi-cite WHY waits on M1.73.

**Playtest result (2026-08-06, `tg:5988752925`):** PASS — Maya / Jordan / Priya all stored.

---

## Manual Suite PP-E — Title-add, covers, capture (M1.74.8 polish) 🟡

**Status:** Code landed **2026-08-17**; run once after restart before continuing M1.74.8 golden quality work.

**Prereq:** `python scripts/run_telegram_polling.py` · demo user `tg:5988752925`

| # | Steps | Expect |
|---|--------|--------|
| E1 | Add books → Want → Title & Author → `The Whistler` → note ask → `skip` | One “Saved…” + note ask; **no** “saved without a note”; card with cover or placeholder; optional progress ping on ingest only |
| E2 | My books → **The Partner** | Stored cover or `[The Partner by John Grisham — cover image]`; **no** “Looking for the right match…” |
| E3 | My books → **The Broker** | English cover (not Italian art) |
| E4 | My books → **The Boys from Biloxi** | Teaser `legal thriller · crime · Mississippi` (not “John Grisham novel.”) |
| E5 | Add books → Title & Author → `Im in between Anathem` | “Doesn't look like a book title”; **not** on Want list |
| E6 | Add books → Title → `Sycamore Row` → `skip` | Catalog match + card (not custom `Scymore Row`) |

**pytest guards:**

```bash
pytest tests/test_pending_title_note.py tests/test_covers_matching.py \
  tests/test_m174_phase1_book_card.py tests/test_m174_phase2_entry.py -q
```

**Known open:** typo/off-catalog silent custom (`Scymore Row`) → **M1.7c.1b**; Angels Simon whisper not in Memory Receipts.

---

## Changelog

| Date | Change |
|------|--------|
| 2026-08-17 | **M1.74.8 polish:** Manual Suite PP-E (title-add, covers, capture); cover ingest vs reopen policy; no-cover placeholder |
| 2026-08-07 | **M1.73b Phase 4:** PP-MEM-001d · Suite PP-D (TC1–TC10 + Klara/Anathem gold shapes + anti-patterns) |
| 2026-08-06 | M1.73 close: PP-MEM-001/b/c · Suite PP-B · smoke S1–S3 (`test_m173_smoke_shapes.py`) |
| 2026-08-06 | M1.91 close-out: PP-CAP-008–010 · PP-WHISPER-001–004 · PP-PROV-001–006 · Suite PP-C · provenance pytest commands; E3 Anathem pass |
| 2026-08-04 | M1.91 Phase D: PP-CAP-004–007 · confirm route map · demo smoke script |
| 2026-07-31 | Initial post-playtest catalog; promote Telegram `screenshot_06` / `11` into fixtures; MANIFEST + verify script |
