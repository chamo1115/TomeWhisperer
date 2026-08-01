# M1.9 — Photo + screenshot ingest (implementation slices)

**Status:** Slice A ✅ · Slice B ✅ · Slice C ✅ · Slice D ✅ · Slice E ✅ (screenshot polish)  
**Last updated:** 2026-07-31  
**Roadmap:** [POST_PLAYTEST_ROADMAP.md](./POST_PLAYTEST_ROADMAP.md) § M1.9  
**Fixtures:** `tests/fixtures/photo_ingest/` (+ Telegram twins `*_telegram.jpg`)  
**Regression catalog:** [tests/POST_PLAYTEST_REGRESSION.md](../tests/POST_PLAYTEST_REGRESSION.md) · locked pack: `python scripts/verify_photo_ingest_gold.py --locked`

**Product constraints (all slices)**

- Confirm before import — never silent bulk import of low-confidence rows  
- No catalog recommend in the same turn as a scan  
- Reuse M1.68 batch import + shelf/import catalog matcher  
- **OCR backend (Slice A):** default **Apple Vision** (`ocrmac`) on macOS. PaddleOCR-VL weights remain cached for a later backend once transformers compatibility is fixed (`PHOTO_OCR_BACKEND=paddleocr_vl`).

---

## Pipeline (end state)

```
Image (Telegram / CLI fixture)
  → Slice A: OCR → raw text + title candidates
  → Slice B: catalog match → import preview (confident / needs review)
  → Slice C: user confirm → batch_log_reads / batch_add_wants + reading_events + saved image
  → Slice D: Telegram photo handler + confirm UX
  → Slice E: screenshot heuristics + more social fixtures
```

---

## Master checklist

| Slice | Name | Status |
|-------|------|--------|
| **A** | OCR core | [x] ✅ 2026-07-26 — cover / screenshot / shelf gates pass |
| **B** | Match + confirm preview | [x] ✅ preview + catalog-hit eval |
| **C** | Persist import | [x] ✅ 2026-07-30 — `apply_photo_import_preview` + smoke CLI |
| **D** | Telegram end-to-end | [x] ✅ 2026-07-31 — photo/document → preview buttons → apply |
| **E** | Screenshot polish (Phase 2) | [x] ✅ 2026-07-31 — chrome detect + title ranking + IG fixture |

---

## Slice A — OCR core

**Goal:** Given an image path, return structured OCR output (raw text + title/author candidate lines) with **no** catalog, Telegram, or DB involvement.

### Subcomponents

| ID | Component | Responsibility |
|----|-----------|----------------|
| A.1 | Env / model path resolution | Read `PHOTO_OCR_MODEL_PATH` / `MODELSCOPE_PHOTO_OCR_MODEL`; fail clearly if missing |
| A.2 | OCR backend | **Default (macOS):** Apple Vision via `ocrmac`. Optional: `PHOTO_OCR_BACKEND=paddleocr_vl` (weights cached; transformers 5.x still flaky) |
| A.3 | `ocr_image(path) → OcrResult` | Run task `"ocr"`; return raw text + timing |
| A.4 | Title candidate extraction | Split/normalize OCR lines → `OcrTitleCandidate` list (title, optional author, confidence heuristic) |
| A.5 | CLI smoke script | `scripts/smoke_photo_ocr.py` prints JSON for one or all fixtures |
| A.6 | Unit tests | Parse helpers + fixture smoke (integration may be marked slow) |

### Out of scope (Slice A)

- Catalog matching  
- Telegram  
- Writing to DB  
- Confirm UX  
- Group notes  

### Satisfactory run (pass Slice A)

Run:

```bash
source tomewhisperer/bin/activate
python scripts/smoke_photo_ocr.py --all
```

| Fixture | Must see in candidates (case-insensitive) | Notes |
|---------|-------------------------------------------|-------|
| `cover_01.jpg` | **Anna Karenina** (+ Tolstoy nice-to-have) | Single-title cover |
| `screenshot_01.jpg` | **The Solitaire Mystery** (+ Jostein Gaarder nice-to-have) | Amazon UI chrome OK to appear in raw text |
| `shelf_01.jpg` | ≥ **8** recognizable titles from the shelf (e.g. Atomic Habits, Zero to One, Chip War, Educated, …) | Reflections/glare may drop some; do **not** require 100% |

Also:

- [ ] Script exits 0  
- [ ] Each result includes `raw_text` non-empty and `candidates` list  
- [ ] No network call required after weights are cached  
- [ ] Runtime per image logged (p95 later; first run model load may be slow)

**Fail Slice A if:** empty OCR on cover; Solitaire Mystery missing on screenshot; shelf returns &lt;5 real titles; process crashes / OOM without a clear error.

---

## Slice B — Match + confirm preview

**Goal:** Turn OCR candidates into an **import preview** (matched catalog rows + custom fallbacks + confidence flags) — still no Telegram, no DB write.

### Modular legos

| Lego | Module | Role |
|------|--------|------|
| 1 | `app/photo_ocr.py` | OCR + rule cleanup → candidates |
| 2 | `CandidateCleaner` in `app/photo_import_preview.py` | Optional LLM cleanup (`IdentityCleaner` = no-op for now) |
| 3 | `build_photo_import_preview` | Catalog match + confidence tiers |

### Primary eval metric (LLM A/B benchmark)

**`catalog_hit_recall`** = fraction of gold titles for which a preview row’s **catalog_title** fuzzy-matches the gold title.

Report mean across shelves. Secondary: `any_hit_recall` (catalog **or** OCR custom), `catalog_match_precision`.

```bash
python scripts/smoke_photo_import_preview.py --shelves
```

Baseline = Lego 2 identity. Later compare mean `catalog_hit_recall` with Qwen cleaner on.

### Subcomponents

| ID | Component | Responsibility |
|----|-----------|----------------|
| B.1 | Map candidates → matcher input | Titles/authors into `resolve_import_catalog_match` / shelf matcher |
| B.2 | Confidence tiers | `high` / `low` / `custom` per row |
| B.3 | `build_photo_import_preview(...)` | Structured preview JSON: rows with title, author, book_id?, needs_review |
| B.4 | Dedup + cap | Reuse `MAX_IMPORT_TITLES` |
| B.5 | Tests | Fixture OCR → preview; low-confidence flagged; no DB mutation |

### Satisfactory run (pass Slice B)

```bash
python scripts/smoke_photo_import_preview.py --image tests/fixtures/photo_ingest/cover_01.jpg
python scripts/smoke_photo_import_preview.py --image tests/fixtures/photo_ingest/screenshot_01.jpg
python scripts/smoke_photo_import_preview.py --shelves
```

| Check | Pass |
|-------|------|
| Cover | Preview has 1 primary row for *Anna Karenina*; catalog match **or** honest custom |
| Screenshot | Primary row *The Solitaire Mystery* |
| Shelf | ≥8 preview rows; each has title; `needs_review` true when match weak |
| Safety | Running smoke does **not** insert into `tomewhisperer.db` |
| Gold shelves | Report `mean_catalog_hit_recall` (baseline for LLM A/B) |

---

## Slice C — Persist import

**Goal:** Given an approved preview (or CLI `--confirm`), write lists + events + save image bytes locally.

### Subcomponents

| ID | Component | Responsibility |
|----|-----------|----------------|
| C.1 | Image store | Save under `data/uploads/photo_ingest/{user_id}/{uuid}.jpg` |
| C.2 | Apply preview | Call `batch_add_wants` / `batch_log_reads` (default **want**) |
| C.3 | `reading_events` | Event type e.g. `photo_import` with source path + counts |
| C.4 | No recommend | Assert no retrieve/recommend path in this turn |
| C.5 | Tests | Temp DB: confirm → rows exist; image file exists |

### Satisfactory run (pass Slice C)

```bash
python scripts/smoke_photo_import_apply.py \
  --image tests/fixtures/photo_ingest/cover_01.jpg \
  --user-id test:photo_slice_c \
  --target want \
  --confirm
```

| Check | Pass |
|-------|------|
| DB | *Anna Karenina* on want list for test user |
| Disk | Original image copied under `data/uploads/...` |
| Events | ≥1 `photo_import` (or equivalent) event |
| Negatives | No new recommend interaction; no catalog “here’s what to read” reply |

---

## Slice D — Telegram end-to-end

**Goal:** User sends a photo in Telegram → OCR → preview message → confirm / skip / edit → import.

### Modules

| Module | Role |
|--------|------|
| `app/telegram_client.py` | `get_file` / `download_telegram_file` |
| `app/photo_import_telegram.py` | Extract media, preview copy, buttons, apply actions |
| `app/pending_photo_import.py` | `profile_json.pending_photo_import` (30 min TTL) |
| `app/telegram_handlers.py` | Photo message + `pi:` callbacks + text import/skip |

### Subcomponents

| ID | Component | Responsibility |
|----|-----------|----------------|
| D.1 | Photo / document image intake | Download file from Telegram API |
| D.2 | Pending preview state | Store preview in session / SQLite pending row |
| D.3 | Preview reply copy | “Found N — M confident, K need you — Import?” |
| D.4 | Confirm / skip / edit handlers | Text or inline buttons |
| D.5 | Wire to Slice C apply | On confirm only |
| D.6 | Manual E2E checklist | Phone: shelf, cover, Amazon screenshot |

### Buttons / text

| Action | Inline | Text |
|--------|--------|------|
| Import confident only (want) | **Import** (`pi:import`) | `import` / `yes` |
| Include unsure rows | **Import all (incl. unsure)** (`pi:import_all`) | `import all` |
| Discard | **Skip** (`pi:skip`) | `skip` / `cancel` |

Does **not** call `run_agent` / recommend on the photo turn.

### Satisfactory run (pass Slice D)

With polling bot + playtest account:

```bash
source tomewhisperer/bin/activate
python scripts/run_telegram_polling.py
```

1. Send `cover_01` (or live cover photo) → bot lists *Anna Karenina* → tap **Import** → appears on want list  
2. Send Amazon screenshot → *The Solitaire Mystery* offered → Import works  
3. Send shelf photo → multi-title list → **Import** skips unsure; **Import all** includes them  
4. **Skip** / `cancel` leaves DB unchanged  

| Check | Pass |
|-------|------|
| Latency | User gets preview without silent hang (progress “Reading your photo…” OK) |
| Safety | Never imports without affirm |
| Isolation | Same turn does not run backlog/catalog recommend |
| Tests | `pytest tests/test_photo_import_telegram.py` |

---

## Slice E — Screenshot polish (Phase 2)

**Status:** ✅ 2026-07-31 — `app/photo_screenshot.py` wired into `ocr_image`.

**Goal:** Better title extraction from social / commerce UI chrome; more fixtures.

### Subcomponents

| ID | Component | Responsibility | Status |
|----|-----------|----------------|--------|
| E.1 | Screenshot mode hint | Detect UI chrome (Amazon, IG, Reddit…) vs shelf/cover | [x] |
| E.2 | Title ranking | Prefer product title over nav/search chrome | [x] |
| E.3 | Extra fixtures | IG `screenshot_02.jpg` (*Rebel Witch*) | [x] |
| E.4 | Regression | Amazon `screenshot_01` + shelf/cover unchanged when no chrome | [x] |

### Satisfactory run (pass Slice E)

| Check | Pass |
|-------|------|
| Amazon | Title = *The Solitaire Mystery*; search bar / prices not primary candidates |
| New fixture | `screenshot_02.jpg` → *Rebel Witch* — Kristen Ciccarelli |
| Shelf/cover | No regression vs Slice A thresholds |

**Module:** `app/photo_screenshot.py` (`detect_screenshot_kind`, `polish_screenshot_candidates`).  
**Tests:** `tests/test_photo_screenshot.py`.  
**Seed:** `data/seeds/photo_ingest_rebel_witch.json` (local catalog row for playtest match).

---

## Expected titles (fixture gold — Slice A/B/E)

### `cover_01.jpg`

- Primary: **Anna Karenina** — Leo Tolstoy  

### `screenshot_01.jpg` (Amazon)

- Primary: **The Solitaire Mystery** — Jostein Gaarder  

### `screenshot_02.jpg` (Instagram / BookTok)

- Primary: **Rebel Witch** — Kristen Ciccarelli  
- Optional secondary: *The Crimson Moth* (series line on cover)

### `shelf_01.jpg` (partial gold set)

Prefer extracting as many as possible of:

Supercommunicators · A Brief History of Time · At the Existentialist Café · Atomic Habits · Algorithms to Live By · Blue Ocean Strategy · Zero to One · The Lean Startup · The Richest Man in Babylon · The Psychology of Money · How to Make Money in Any Market · The $100 Startup · Into the Magic Shop · Demon Copperhead · Educated · The Stranger · El amor en los tiempos del cólera · The Brothers Karamazov · Chip War · Rocket Boys · Energy and Civilization · Siddhartha · Crime and Punishment  

---

## Env

```bash
# Recommended (macOS) — already the default when unset
PHOTO_OCR_BACKEND=apple

# Optional later — PaddleOCR-VL (transformers 5.x currently broken for generate)
PHOTO_OCR_DOWNLOAD_SOURCE=modelscope
MODELSCOPE_PHOTO_OCR_MODEL=PaddlePaddle/PaddleOCR-VL-1.5
PHOTO_OCR_MODEL_PATH=/Users/aureliomiranda/.cache/modelscope/hub/models/PaddlePaddle/PaddleOCR-VL-1___5
```

---

## Next step

**M1.92 — URL ingest** (or more social fixtures for regression). Photo Phase 1+2 (A–E) complete for playtest.
