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
| `PP-CAP-###` | Capture family (paste/URL/CSV) post-playtest |
| `PP-MEM-###` | Memory query / “why is this here” / Read next |
| `PP-WHISPER-###` | Friend whisper post-playtest |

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

### Combined post-playtest smoke (recommended before merge touching `app/photo_*.py`)

```bash
pytest tests/test_photo_screenshot.py tests/test_photo_ocr.py \
  tests/test_photo_import_preview.py tests/test_photo_import_apply.py \
  tests/test_photo_import_telegram.py -q \
  && python scripts/verify_photo_ingest_gold.py --locked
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

## Category M — Memory experiences (beta targets)

These are the **query surfaces** that make memory useful. Many route through existing discuss/memory paths (`TW-REG-140+`); add `PP-MEM-###` when we pin beta copy + fixtures.

| ID | Experience | Status today | Target beta behavior | Related |
|----|------------|--------------|----------------------|---------|
| PP-MEM-001 | **Why is this here?** | Partial — `why did I save [title]?` / memory_query | Always cite person + note + date + source when present | discuss_utils memory_query; onboarding copy |
| PP-MEM-002 | **Read next** | Partial — backlog-first recommend | Feels like “I know you”; always cite want_note / friend / sequence | M1.7a / M1.8 |
| PP-MEM-003 | **What did [person] recommend?** | Partial — friend memory / whisper redeem | List friend’s books + reasons; no catalog invent | Whisper; TW-REG-140–151 |
| PP-MEM-004 | **Books that excited me / mood** | Weak | Ground in notes/reactions, not bare genre | discuss + notes |
| PP-MEM-005 | **Finish → capture thought** | Partial — log_read notes | One-tap after finish updates memory for (001)–(004) | read_note / want_note |

**Rule:** Do not mark PP-MEM cases `fixed` until automated or Suite playbook exists.

---

## Category W — Whisper (post-playtest)

| ID | Case | Status | Notes |
|----|------|--------|-------|
| PP-WHISPER-001 | Redeem → want + provenance note | Partial / see TW-REG whisper | Must feed PP-MEM-001/003 |
| PP-WHISPER-002 | Sender outbox “what did I tell X?” | Deferred | M1.696 v0.2 |

---

## Category C — Capture family (non-photo)

| ID | Case | Status | Notes |
|----|------|--------|-------|
| PP-CAP-001 | Paste import + notes | Guarded in TW-REG-079+ | Same pipeline exit as photo |
| PP-CAP-002 | Goodreads CSV | Open | M1.68b |
| PP-CAP-003 | URL ingest | Open | M1.92 |
| PP-CAP-004 | Universal “Added to Reading Memory” confirm copy | Open | All sources same language |

---

## Manual Suite PP-A — Photo Telegram (15 min)

1. Restart `python scripts/run_telegram_polling.py` after any `app/photo_*.py` change.
2. Send `screenshot_06` (or the collage) as a **photo** (not file, unless document path is intended).
3. Expect **6 confident** catalog rows; no `Theo & Golden` / `Mcco Naghy` customs.
4. Send Audible Yesteryear screenshot.
5. Expect **1 confident** Yesteryear — Caro Claire Burke (not Search / narrator / chapter name).
6. Import confident only → want list grows; no recommend in same turn.
7. If fail: save inbox JPEG → new `*_telegram` fixture → new PP-PHOTO case before fixing.

---

## Manual Suite PP-B — Memory beta moments (after capture dense)

1. Save a book via photo with a note / whisper provenance.
2. Ask: `why did I save [title]?` → must cite stored WHY.
3. Ask: `what should I read?` / Read next → cites memory, not bare “Read this.”
4. Ask: `what did [friend] recommend?` → only their whispers/notes.
5. Log a finish with a short thought → later WHY / Read next improves.

---

## Changelog

| Date | Change |
|------|--------|
| 2026-07-31 | Initial post-playtest catalog; promote Telegram `screenshot_06` / `11` into fixtures; MANIFEST + verify script |
