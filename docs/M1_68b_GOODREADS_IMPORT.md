# M1.68b — Goodreads CSV import (deferred)

**Status:** **Deferred** — not required for M1.68 exit or M1.7 playtest.

**Last updated:** 2026-06-25

**Related:** [M1_68_ONBOARDING.md](./M1_68_ONBOARDING.md) (former Phase 6); [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) D16; [M1_7a_MEMORY_FIRST.md](./M1_7a_MEMORY_FIRST.md) D21.

---

## Why deferred

Post-interview synthesis + survey review (n≈11):

- Most participants do **not** maintain Goodreads as their system of record.
- Primary pain is **messy, fragmented memory** (Notes, mental lists, Kindle backlog) — already addressed by M1.68 Phases 4–5.
- Goodreads CSV assumes **structured data elsewhere** — violates D21 rule: *not P0*.
- Engineering effort (CSV edge cases, BOM, quoted fields) has **opportunity cost** vs Phase 6 messy-import hardening and M1.7a backlog decisions.

**When to build:** After M1.7 playtest shows **retention** on reading memory, or a cohort member explicitly requests it.

---

## What already exists

| Asset | Location |
|-------|----------|
| Detector stub | `looks_like_goodreads_csv()` in `app/onboarding.py` |
| Batch ops | `batch_log_reads` / `batch_add_wants` with notes |
| Locked decisions (deferred) | M1.68 Q2, Q7 — shelf split + review → `read_note` |

---

## Scope (when implemented)

| Step | Task |
|------|------|
| 1 | `app/goodreads_import.py` — parse CSV (quoted fields, UTF-8 BOM) |
| 2 | Map `Exclusive Shelf`: `read` → read list; `to-read` → want list |
| 3 | `My Review` → `read_note`; `My Rating` → `rating` |
| 4 | Intake fast path before plain paste (detector already stubbed) |
| 5 | `MAX_IMPORT_TITLES` truncation (reuse M1.68 constant) |
| 6 | `tests/test_goodreads_import.py` with fixture CSV |

**Out of scope:** OAuth, profile URL scrape, StoryGraph, Notion API.

---

## Exit criteria

- [ ] Fixture Goodreads library export → correct read/want split + reviews stored
- [ ] Malformed CSV → friendly error (not crash)
- [ ] Full pytest green; TW-REG row added

---

## Effort

~1 focused session (reuses existing batch import path).

---

## Position in roadmap

```
M1.68 Phases 6–7 (messy paste + chat notes) ✅
  → M1.67 deploy
  → M1.7a (backlog decisions)
  → M1.696 Whisper
  → M1.7 playtest
  → M1.68b Goodreads CSV  ← only if retention validates or user asks
```
