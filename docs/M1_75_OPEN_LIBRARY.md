# M1.75 — Open Library catalog (operator guide)

## Current status (2026-06)

| Step | Status |
|------|--------|
| Ingest 15k works | ✅ `data/books_catalog_ol.jsonl` |
| Field audit (M1.75b) | ✅ `data/m1_75b_field_audit.json` |
| M1.75c-POC enrichment | ✅ **14,980/15,000** (`m1.75c-poc-1`); **20 failed** |
| Re-embed into SQLite | ⏳ **Next:** `python scripts/init_db_ol.py --append` |
| M1.6 hybrid retrieve | Not started |

**POC quality verdict:** Good enough to proceed — no mass re-run needed. Tier A (~86%) is solid; Tier B (~5%) may invent from title when OL description is junk; Tier C (~9%) uses subjects-only fallback (no tropes). Model over-tags `fish-out-of-water` and `coming-of-age` (~40% each) — acceptable for POC; calibrate post-playtest if trope filters matter.

**Important:** Enrichment fields (`tropes`, `themes`, `search_text_blob`, `llm_pitch_snippet`, etc.) live in **JSONL** and are **upserted into `books_ol` columns** by `init_db_ol.py` (M1.6 step 1). Re-run `python scripts/init_db_ol.py --append` to backfill after pulling this change. `catalog_pitches.py` prefers DB columns, JSONL fallback. **Next:** BM25 index + hybrid retrieve.

## One-time ingest

```bash
# 1) Fetch English fiction works (default 5000; increase for broader coverage)
python scripts/ingest_openlibrary.py --max-works 5000 --min-year 1990

# If interrupted, resume (keeps rows already saved):
python scripts/ingest_openlibrary.py --max-works 5000 --min-year 1990 --resume

# 2) Clean duplicate subjects/genres in JSONL (already run if you pulled latest)
python scripts/clean_books_catalog_ol.py

# 3) Embed into books_ol (does not touch books / Goodreads)
python scripts/init_db_ol.py

# 4) Field coverage for M2b planning
python scripts/catalog_field_audit.py

# 5) M1.75c-POC enrichment ($0 local Ollama) — see docs/M2B_INPUT_CONTRACT.md
# Pilot (200 books, ~30–60 min depending on hardware):
python scripts/enrich_catalog_ol.py --limit 200 --resume
# Full catalog (15k — run overnight; saves after each batch):
python scripts/enrich_catalog_ol.py --resume --concurrency 2
# Continue from index N (e.g. after interruption):
python scripts/enrich_catalog_ol.py --start 8622 --limit 3200 --resume --concurrency 2
# Retry failures only (failed rows are NOT skipped by --resume):
python scripts/enrich_catalog_ol.py --resume --concurrency 2
# Re-embed into SQLite using enriched embed_text:
python scripts/init_db_ol.py --append
```

### Enrichment ops notes

- **`--limit` without `--start`** only processes indices `0..limit-1`. To continue mid-catalog, set **`--start`**.
- **`--resume`** skips rows already at `m1.75c-poc-1`; retries `-failed` rows.
- **Throughput:** ~150–200 books/hour at `--concurrency 2` on M3-class hardware when machine stays awake.
- **Long runs:** use `caffeinate -i python scripts/enrich_catalog_ol.py ...` so sleep does not kill the job.
- **20 failures (2026-06):** mostly picture books (invalid `target_audience` enum), JSON truncation, one network error, two pitch-too-long. Optional retry via `--resume`.

### Enrichment results snapshot (full 15k run)

| Metric | Value |
|--------|------:|
| OK (`m1.75c-poc-1`) | 14,980 |
| Failed | 20 |
| Tier A (desc ≥120 chars) | ~7,466 (86% of enriched) |
| Tier B (short desc) | ~432 |
| Tier C (no desc, subjects fallback) | ~747 |
| Schema validity | 100% valid enums; 0 invalid tropes |
| Empty tropes | ~9% (mostly Tier C) |

## Test with Open Library catalog

In `.env`:

```
CATALOG_SOURCE=openlibrary
```

With `CATALOG_SOURCE=openlibrary`, vector search uses **500** candidates by default (not 25k). Override with `VECTOR_CANDIDATE_POOL=500` if needed.

Embeddings use up to **600** chars of description (`BOOK_EMBED_DESCRIPTION_CHARS`) and deduped subjects.

Restart `chat_cli` or Telegram bot. **Re-log your read list** — OL book ids differ from Goodreads ids.

Default remains `goodreads` until you flip the flag.

## Benchmark (holdout reads)

Create `data/holdout_reads.json`:

```json
{
  "train": [{"title": "The Martian", "author": "Andy Weir"}],
  "holdout": [{"title": "Project Hail Mary", "author": "Andy Weir"}]
}
```

Log train titles, run recommend, compare picks to holdout (full scoring in M2b).

## Cutover

After validation, switch production to `openlibrary`, retire Goodreads `books` rows, and **remove the `CATALOG_SOURCE` flag** from code (see roadmap checklist).
