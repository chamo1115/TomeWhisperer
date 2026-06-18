# M1.75 — Open Library catalog (operator guide)

## Current status (2026-06-17)

| Step | Status |
|------|--------|
| Ingest 15k works | ✅ `data/books_catalog_ol.jsonl` |
| Field audit (M1.75b) | ✅ `data/m1_75b_field_audit.json` |
| M1.75c-POC enrichment | ✅ **14,980/15,000** (`m1.75c-poc-1`); **20 failed** |
| Re-embed into SQLite | ✅ **`init_db_ol --append`** — **14,991** rows with `search_text_blob` |
| M1.6 hybrid retrieve | ✅ **Shipped** — decompose, BM25+RRF, rerank (`BAAI/bge-reranker-v2-m3`) |

**POC quality verdict:** Good enough to proceed — no mass re-run needed. Tier A (~86%) is solid; Tier B (~5%) may invent from title when OL description is junk; Tier C (~9%) uses subjects-only fallback (no tropes). Model over-tags `fish-out-of-water` and `coming-of-age` (~38–40% each) — acceptable for POC; calibrate post-playtest if trope filters matter.

**Runtime:** Set `CATALOG_SOURCE=openlibrary`. Warm models once: `python scripts/warmup_models.py`. Smoke test: `python scripts/verify_m16_step3.py --known-anchors`.

**Next milestone:** M1.6 validation on CLI → **M1.65** catalog miss fallback.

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

# After M1.6 enrichment columns: backfill without wiping rows
python scripts/init_db_ol.py --append
```

## Enrichment (M1.75c)

```bash
python scripts/enrich_catalog_ol.py
# Resume failures:
python scripts/enrich_catalog_ol.py --resume
```

## Model warmup (embedding + reranker)

```bash
# One-time download; cached under ~/.cache/modelscope/
python scripts/warmup_models.py
```

Requires in `.env`:
```bash
CATALOG_SOURCE=openlibrary
EMBEDDING_DOWNLOAD_SOURCE=modelscope
RERANKER_ENABLED=1
RERANKER_DOWNLOAD_SOURCE=modelscope
MODELSCOPE_RERANKER_MODEL=BAAI/bge-reranker-v2-m3
```
