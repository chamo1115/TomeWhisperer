# M1.68b — Goodreads CSV import

**Status:** **Active in post-playtest plan** — [POST_PLAYTEST_ROADMAP.md](./POST_PLAYTEST_ROADMAP.md) § M1.68b.

**Last updated:** 2026-07-26

**Related:** [M1_68_ONBOARDING.md](./M1_68_ONBOARDING.md) (former Phase 6); [POST_PLAYTEST_ROADMAP.md](./POST_PLAYTEST_ROADMAP.md); [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) D16 (stub).

---

## Why it was deferred (pre-playtest)

Post-interview synthesis + early survey (n≈11):

- Most participants do **not** maintain Goodreads as their system of record.
- Primary pain is **messy, fragmented memory** — addressed first by M1.68 paste.
- Goodreads CSV was correctly not P0 before retention.

**When to build now:** Retention signal is in. CSV is a high-ROI **bulk seed** after photo ingest starts — see post-playtest priority order (after M1.9 / web capture core, or parallel if a user asks).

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
  → M1.7a + M1.696 + M1.7 playtest ✅
  → POST_PLAYTEST: M1.9 photo → … → M1.68b Goodreads CSV
```

Authoritative checklist: [POST_PLAYTEST_ROADMAP.md](./POST_PLAYTEST_ROADMAP.md) § M1.68b.
