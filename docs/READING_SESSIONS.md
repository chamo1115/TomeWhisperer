# Reading sessions — dates, schema, ingest (M1.71 + reader state)

**Principle (PP17):** `added_at` / whisper / import time = **when memory was captured**.  
**Started / finished / currently reading** = **when the reader actually engaged with the book** — separate fields and events.

Do **not** use `added_at` for recency decay or “what should I read next?” trajectory.

---

## V1 sequence (2026-11-18)

| Order | Work | Milestone |
|-------|------|-----------|
| ✅ | Ranker + exclude in-progress | **M1.8** Phases 1–4 · **M1.71.4** |
| ✅ | Card/chat currently reading | **M1.71.2** |
| ✅ | Will I like uses `DecisionProfile` | **M1.74.8** / [READER_STATE](./READER_STATE.md) Phase 5 |
| **▶** | **Ingest trust epic** (dates + bulk seed) | **M1.71.3** + **M1.68b** (slices A–D below) |
| Then | Finish reflection + journey notes | **M1.71.1** · **M1.71.0** |
| Then | People / source filter | **M1.72** |

**Phase 6–7** of reader state (catalog rec alignment, `inspect_reader_state`) stay **after** ingest trust — not a gate.

---

## Ingest date UX (locked 2026-11-14)

**Least friction, honest quality.** Dates never block import.

| Rule | Meaning |
|------|--------|
| **Separate clocks** | **TBR** → only `added_at`. **Finished** → `finished_at` = when they *read* it, not when we imported. |
| **Never block import** | Missing date → still save; `finished_at` = log time + `date_source: logged_at_fallback`. |
| **Dates in the message, not extra UI** | Parse paste / CSV / OCR / chat before adding forms. |
| **One question max per batch** | Multi-book photo: at most **one** optional follow-up, not N date pickers. |
| **Fix later is OK** | Card / chat / re-import can update `finished_at`. |

**What we do not do:** per-title date keyboards on a 15-spine import; forcing dates before Import; using `added_at` as `finished_at` for TBR; a date step on **Want** photo imports.

### Photo (multi-book)

**Today:** photo → numbered preview → Import / numbers → optional Why save? → apply.

| Photo kind | Dates in image? | UX |
|------------|-----------------|-----|
| **Shelf / spines / cover stack** | Almost never | **No date step.** Want → `added_at` only. Read → log-time fallback. |
| **Screenshot** (Goodreads, Storygraph, notes) | Sometimes per row | Parse at preview; keep dates on confident rows. |
| **Mixed** | Partial | Parsed rows keep dates; rest fallback. |

**Finished list, no OCR dates, ≥3 titles — optional (not blocking) after apply:**

> Logged **N** as Finished using **today** as the finish date (good for memory, weak for pacing).  
> Optional: `dates:` then `1 2023` / `4 Mar 2022` (same numbers as the import list). Skip = keep today.

Default path: Import → note → done. Power path: one numbered reply.

### Other channels (same `resolve_finished_at`)

| Channel | Dates |
|---------|--------|
| **Paste** | Inline (`Title — finished 2024`, `read 3/15/22`) or section default (`finished 2019–2023`). |
| **Chat** | “I finished *Dune* in March 2024”. |
| **Goodreads CSV (M1.68b)** | Automatic **Date Read**; reviews → notes; `source_type=csv`. No extra date UX. |
| **Whisper / single add** | TBR: capture time. Parse finish date from note/text if present. |
| **Card Mark finished** | Immediate finish (v1). Optional “When? skip = recently” is **v1.1**, not this epic. |
| **URL (M1.92 later)** | Fallback unless page shows a date. |

All writers: **`resolve_finished_at(...) → (iso, date_source)`** then **same ISO** on `read_list.finished_at` **and** the matching `finished` / `imported` / `abandoned` event (`created_at` + `metadata_json`).

`date_source` values: `parsed` · `batch_default` · `csv` · `logged_at_fallback`.

---

## Target model (v1)

**Source of truth (append-only):** `reading_events`

| event_type | Meaning |
|------------|---------|
| `added_to_tbr` | captured save |
| `started_reading` | user began reading (want row stays until finish/DNF) |
| `cleared_started_reading` | undo in-progress; stay on TBR |
| `finished` / `imported` / `abandoned` | terminal outcomes |
| `recommended_by_friend` | whisper |

**Materialized:** `read_list.finished_at` · in-progress = latest `started_reading` without a close event, still on want.

**No third list table.** Currently reading = status + events (+ optional “Reading now” view later).

---

## Build order — ingest trust epic (M1.71.3 + M1.68b)

Shared contract first; CSV is the bulk stress test for the same writer.

| Slice | Scope | Status |
|-------|--------|--------|
| **A — Ingest contract** | `app/session_dates.py`: parse finish (optional start); `finished_at` ISO; event `created_at` + metadata (`date_source`, `parsed_date`); TBR never gets fake finish | ✅ `resolve_finished_at` + `append_read_event(..., created_at)` |
| **B — High-touch paths** | Telegram **paste**, **chat** (`I finished X in 2022`), photo apply when OCR has a date | ⬜ after A |
| **C — Photo UX remainder** | Spine photos: no extra step. Read batches ≥3 with no dates: optional post-import `dates:` reply | ⬜ |
| **D — Goodreads CSV (M1.68b)** | Parse export → shelves → **Date Read** through slice A → reviews as notes (`source_type=csv`) | ⬜ |
| **E — Playtest exit** | Demo user: finished-only paste, TBR-only paste, mixed years, one spine photo, **small CSV sample**; recency / `last_finish_pages` sanity | ⬜ |

**Do not** wait for full 68b edge cases to ship A+B. **Do** require D (CSV Date Read through A) before calling ingest trust done for survey moment “700 books.”

**URL ingest (M1.92)** and Chrome stay **after** this epic.

---

## What exists today (2026-11-18)

| Field / artifact | Meaning today | Gap |
|------------------|---------------|-----|
| `want_list.added_at` | When saved to TBR | OK for “sitting longest” |
| `read_list.finished_at` | Column + optional ISO on store API | **Usually `now()`** — paste/photo/chat rarely parse dates |
| `reading_events.created_at` | Event timestamp | Server time at write unless passed |
| Card / chat started reading | M1.71.2 ✅ | — |
| Reader state decay | Uses `finished_at` | Untrustworthy until slices B–E |

---

## What **not** to do

- Do not migrate old rows with invented historical dates — leave log-time unless the user re-imports.  
- Do not block What next? on missing dates — exclude in-progress is identity/event based.  
- Do not use `added_at` as `started_at` or `finished_at`.  
- Do not treat CSV as a second date model — it must call slice A.

---

## Roadmap cross-ref

- **M1.71.2** ✅ card + chat currently reading  
- **M1.71.3** ⬜ slices A–C, E (dates on paste/chat/photo)  
- **M1.68b** ⬜ slice D (CSV through the same contract)  
- **M1.71.4** ✅ exclude from Read Next (**M1.8.6**)  
- **M1.74.8** ✅ Phase 5 Will I like  
- [READER_STATE.md](./READER_STATE.md) · [POST_PLAYTEST_ROADMAP.md](./POST_PLAYTEST_ROADMAP.md) PP20 · [M1_68b_GOODREADS_IMPORT.md](./M1_68b_GOODREADS_IMPORT.md)

**Checkpoint:** After slice E, mixed finish years on the demo user should change `recency_weight` / `last_finish_pages` vs an all-today import.
