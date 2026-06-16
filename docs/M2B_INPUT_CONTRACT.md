# M2b Input Contract (v1.1)

**Status:** POC scope locked — **$0 paid APIs** for friend beta (20–50 users).  
**Catalog (POC):** Open Library (`books_ol`), **15k works** — hold **100k** until post-POC (§12).  
**Audit snapshot:** `data/m1_75b_field_audit.json` (2026-06-04).  
**Related:** [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md) (D10–D13, M1.75b/c/d, M1.6, M2, M2b).

---

## 0. POC scope (20–50 users, zero spend)

| Goal | Choice |
|------|--------|
| Prove concept with friends | **15k OL catalog** + local Ollama only |
| Paid enrichment / search APIs | **Off** until POC feedback justifies budget |
| Metadata quality bar | **Good enough to test retrieval + taste UX**, not publishing-grade tags |
| Fields are “truth” | **No** — they are **search/rank hooks**; bot copy must not over-claim precision |

**POC enrichment lane (M1.75c-POC):** local `qwen2.5:14b` (or smaller Ollama model) batch over **title + author + description + cleaned subjects** → structured JSON. Same schema as §4; `enrichment_source: ollama_poc_v1`.

**After POC:** Re-enrich or upgrade tier per §8 (paid options ladder) without changing runtime contract.

---

## 1. Purpose

This contract answers:

1. Which **existing** `books_ol` fields are reliable enough for matching and enrichment.
2. Which **new** fields **M1.75c** must produce before M1.6 / M2b can depend on them.
3. What quality bars and backfill triggers apply so we do not build on noise.
4. **What we do now ($0)** vs **what we could buy later** (§8).

**M2b** (“experiential librarian” / *ooomph*) only reads fields listed here as **approved**. For POC, M2b proxies (§7) are **soft signals** only.

---

## 2. Catalog baseline (M1.75b audit)

| Metric | Value | Contract implication |
|--------|------:|---------------------|
| Total rows | 15,000 | Beta slice; scale via M1.75d optional |
| `description` filled | 87.4% (13,112) | Primary enrichment input |
| `description` length ≥ 120 chars | 82.1% (12,312) | **Full enrichment tier** |
| `subjects` / `genres` filled | 100% | Tag source after clean (see §3) |
| `first_publish_year` | 99.9% | Filters / recency hints only |
| `isbn13` | 99.9% | Lookup & future backfill joins |
| `avg_rating` | 91.5% | Weak popularity proxy only |
| `raw_source_json` | 100% | Provenance, re-clean, audit |

**M1.75b exit:** Automated bars met. Tag **quality** is enforced by `scripts/clean_books_catalog_ol.py`, not by fill rate alone.

---

## 3. Upstream fields (Open Library → `books_ol`)

### 3.1 Approved for beta

| Field | Source | Quality bar | Used for |
|-------|--------|-------------|----------|
| `title`, `author` | OL work | Required, non-empty | Display, title search, embed prefix |
| `description` | OL work enrich | Prefer ≥ 120 chars; if shorter, enrichment tier B (§5) | M1.75c input, dense embed, LLM blurbs |
| `subjects` | OL `subject` / work | After `apply_clean_genres_subjects`: deduped, ≤12 tags, normalized | M1.75c input, BM25 (via `search_text_blob`) |
| `genres` | **Same value as `subjects`** | Identical string by design (§3.2) | Code paths that read `genres` only (embedder, filters) |
| `first_publish_year` | OL | Optional | Recency, “latest” queries |
| `isbn13`, `ol_work_key` | OL | Required for row identity | Catalog lookup, backfill keys |
| `raw_source_json` | OL search + work | Always stored | Re-derive subjects, debugging |
| `source`, `source_id`, `ingested_at` | Pipeline | Required | Provenance |

### 3.2 `genres` vs `subjects` (locked)

- Open Library exposes a single concept: **`subject`**.
- We store **one deduped tag set** in both columns for **Goodreads schema compatibility**.
- **Logical field name:** `subject_tags` (= `subjects` = `genres`).
- **Do not** treat them as two independent signals in M2b or M1.75c.
- Canonicalization: `app/subject_clean.py` → `scripts/clean_books_catalog_ol.py` before embed reload.

### 3.3 Use with caution

| Field | Limitation |
|-------|------------|
| `avg_rating` | OL aggregate; biased, incomplete; never primary match signal |
| `subjects` (raw) | NYT/listicle tokens, `"Fiction, general"`, duplicates if clean skipped |
| `description` (missing) | ~13% rows: no plot signal; do not invent plot at runtime |

### 3.4 Not available from OL (beta)

| Desired signal | Plan |
|----------------|------|
| Standardized **tropes** | **M1.75c** batch only |
| **Pacing**, **structural complexity**, **content intensity** | **M1.75c** |
| **Series / character** graphs | Defer; optional Hardcover/Google backfill (M3) |
| **Grade level** | **Rejected** (D11); use `target_audience` instead |
| Full text | Defer (Gutenberg pipeline post-beta) |

---

## 4. Fields produced by M1.75c (required before M1.6 / M2b)

Offline batch only — **no** per-request LLM catalog analysis at runtime (D12).

### 4.0 Enrichment lanes (what feeds the fields)

| Lane | Cost | Inputs | POC? | Accuracy expectation |
|------|------|--------|------|-------------------|
| **A — OL text + local LLM** | **$0** | description, subjects, title, author | **Yes (default)** | Moderate; best on well-described hits |
| **B — Local LLM + static model knowledge** | **$0** | A + “well-known book” prompt when description thin | Optional POC | Better for famous titles; still not verified |
| **C — Web search + LLM** (Tavily, Serper, Gemini/GPT search) | **$$** | Snippets from web + title/author | **No** (§8) | Higher for tropes/intensity; scale cost |
| **D — Licensed metadata API** (Hardcover, Google Books, etc.) | **$$** | Official tags, series, audience | **No** (M3) | Best for structured fields; integration work |

**POC implements Lane A only** (Lane B optional for Tier B rows). Lanes C/D are documented in §8 for post-POC decisions.

| Field | Type | POC source (Lane A) | Quality bar | Consumed by |
|-------|------|---------------------|-------------|-------------|
| `target_audience` | enum | description + subjects | MG \| YA \| Adult (Tier A) | Pre-filter, synthetic embed, BM25 |
| `structural_complexity` | enum | same | Light \| Moderate \| Dense | Pre-filter, embed |
| `content_intensity` | enum | same | Clean \| Moderate \| Gritty | Pre-filter (D11) |
| `pacing` | enum | same | fast-paced \| moderate \| slow-burn | Pre-filter, embed |
| `tropes` | string[] | same; **controlled vocabulary** (~100) | ≥1 on Tier A; **soft** for POC | BM25, RRF, M2b facets |
| `themes` | string[] | same | ≥0 | BM25, embed |
| `llm_pitch_snippet` | string | same | 2–3 sentences; grounded in description | Recommend LLM only |
| `search_text_blob` | string | title + author + tropes + themes + subjects | Non-empty Tier A | BM25 |
| `embed_text` | string (synthetic) | template below | Drives re-embed | Dense vector (M1.6) |
| `enrichment_source` | string | meta | `ollama_poc_v1` for POC | Audit |
| `enrichment_version` | string | meta | e.g. `m1.75c-poc-1` | Invalidation |

**Synthetic embed template (locked):**

```text
A {pacing} {target_audience} fiction book titled '{title}' by {author}.
Features tropes like {tropes}. Themes include {themes}.
Summary: {llm_pitch_snippet}
```

### 4.1 Enrichment tiers

| Tier | Rows (approx.) | Rule | M1.75c output |
|------|----------------|------|----------------|
| **A — Full** | ~12,312 | `description` ≥ 120 chars | All §4 fields |
| **B — Light** | ~1,800 | description present but &lt; 120 chars | `target_audience`, `tropes` (from subjects only), short pitch; skip dense re-embed if low confidence |
| **C — Skip** | ~888 | no usable description | subjects only; flag `enrichment_version: skipped` |

**POC exit (M1.75c-POC):** ✅ **Met on full 15k run (2026-06):** 14,980/15,000 OK (99.87%); spot checks on famous titles directionally right. Tier A ~86% of enriched rows. Known noise: `fish-out-of-water` / `coming-of-age` ~40% each; Tier B may hallucinate when OL description is useless. **No mass re-run required before M1.6.**

**Post-POC exit (M1.75c-full):** ≥90% Tier A + optional Lane C gold slice (§8).

---

## 5. User-side inputs (M2 → M1.6 / M2b)

Persisted in `profile_json.taste` (M2); used as retrieval query, not stored on book rows.

| Field | Purpose |
|-------|---------|
| `preferred_tropes`, `avoid_tropes_or_triggers` | BM25 + pre-filter |
| `preferred_elements`, `disliked_elements` | Pre-filter, reranker query |
| `pacing_preference`, audience preference | Pre-filter |
| `read_and_liked` / `read_and_disliked` / `abandoned_midway` | Exclusion + taste blend |
| `profile_query_blob` | Dense + BM25 query for open-ended “next read” |

M2b **experiential** matching may add inferred facets from read history; those must map to the same controlled trope/theme vocabulary where possible.

---

## 6. Runtime architecture (agreed — D10)

```
User message / profile_query_blob
  → hard filters (read/want, avoid, audience, pacing)
  → hybrid: dense(embed_text) + BM25(search_text_blob)
  → reciprocal rank fusion
  → cross-encoder rerank (top ~30 → 3)
  → Qwen: llm_pitch_snippet only (+ brief rationale)
```

**Not in beta:** Neo4j / Graph RAG; runtime catalog LLM enrichment; Goodreads scrape.

**UX:** No “I didn’t find a strong match…” opener on taste/refinement asks; keyword weak-match is analytics-only.

---

## 7. What M2b may and may not do

### May consume (after M1.75c)

- `tropes`, `themes`, `pacing`, `target_audience`, `structural_complexity`, `content_intensity`
- `embed_text` / embedding vector
- `description` (fallback explanation only)
- User taste pillars + read-list embeddings (M2)

### May not rely on (without contract amendment)

- Raw duplicate `subjects` strings
- `avg_rating` as primary similarity
- Hallucinated tropes not in batch output
- Edition-level rows (recommend **works** only — D9)

### Experiential (“ooomph”) proxy (M2b / P1.5a)

Until full experiential schema exists, approved proxy facets:

- narrative density ↔ `structural_complexity`
- emotional weight ↔ `content_intensity` + `themes`
- pacing feel ↔ `pacing`
- mythic/literary flavor ↔ `tropes` + `themes`

Full `work_experience_profile` table is **post-M2b** if audit proves OL text insufficient.

---

## 8. Paid upgrade ladder (not used in POC — for future decisions)

Rough order-of-magnitude for **15k rows**; scale ~linearly toward 100k unless noted.

| Tier | What you buy | Typical use | Ballpark cost | Value |
|------|----------------|-------------|---------------|--------|
| **$0** | OL + local Ollama batch (Lane A) | POC 20–50 users | **$0** (electricity + your time) | Prove UX, retrieval, taste flow |
| **~$5–25** | Cloud LLM batch **without** search (Gemini Flash / GPT-4o-mini API) | Re-run enrichment faster/cheaper than 14B local | ~$0.50–2 / 1k books | Faster batch, sometimes better tags; still no web facts |
| **~$25–100** | **Search-augmented** enrichment on **gold slice only** (500–2k titles: holdout + famous) | Tavily / Serper + LLM summarize → tropes | ~$0.02–0.10 / book searched | Best accuracy/$ for titles users actually hit |
| **~$100–400** | Search-augmented **full 15k** catalog | Lane C at scale | Search API + LLM tokens | Diminishing returns on long tail |
| **~$50–200/mo** | **Hardcover / Google Books** API + integration | Series, categories, covers (M3) | Subscription + dev time | Structured metadata, not reader tropes |
| **Engineering** | OL bulk dump ingest → **100k** + re-embed | Catalog breadth | **$0** API; **hours–days** M3 embed CPU | Fewer “never heard of it” misses |

**Recommendation:** POC on **$0 Lane A** → friend feedback → if tags feel wrong on **popular** books, spend **~$25–100** on **gold-slice Lane C** only, not full-catalog search.

---

## 9. Backfill and catalog growth triggers

| Trigger | Action | Milestone |
|---------|--------|-----------|
| Famous title missing from 15k slice | Named-title ingest / `ingest_openlibrary` resume | M1.75d |
| Empty `description` on high `edition_count` work | Re-fetch work enrich | M1.75a / M3 |
| Trope vocabulary gap (user asks untagged trope) | Extend canonical list + re-run M1.75c | M1.75c |
| Subject quality regression | Re-run `clean_books_catalog_ol.py` + `init_db_ol.py` | M1.75b |
| POC users report wrong vibe/tags on hits | Gold-slice Lane C (§8) | Post-POC |
| Need series / cover / richer tags | Hardcover or Google Books | M3 |
| Catalog **100k**, vector scan slow on M3 | Raise pool cap + plan ANN | M1.75d then M6 |

---

## 10. When to grow the catalog (15k → 100k)

| Phase | Catalog size | When |
|-------|-------------|------|
| **POC build** | **15k** | Now — enrich + M1.6 + friend beta on laptop |
| **POC live** | **15k** | Sending to 20–50 users (enough variety if ingest slice is fiction-heavy) |
| **Post-POC growth** | **50k → 100k** | After POC confirms “people finish books and like recs” — not blocked on paid enrichment |
| **100k ops note** | 100k | Re-embed is **~6–7×** 15k wall-clock on M3; ingest is **free** (`ingest_openlibrary.py --max-works 100000 --resume`). Brute-force vector OK for &lt;20 concurrent users; tune `VECTOR_CANDIDATE_POOL` or add ANN (M6) if latency slips. |

**You can start 100k ingest in the background anytime** (overnight, `--resume`). **Recommended:** finish **M1.75c-POC + M1.6 on 15k** first so you are not debugging enrichment and retrieval on a moving 100k target.

---

## 11. Validation checklist (before marking M1.75c-POC done)

- [ ] `clean_books_catalog_ol.py` run; sample row (e.g. *The Midnight Library*) shows deduped subjects, no NYT spam
- [ ] `init_db_ol.py` reload after clean + after enrichment
- [ ] Tier A spot sample: 20 books — tropes sane, pitch readable
- [ ] Holdout rec smoke test (`data/holdout_reads.json` + CLI)
- [ ] Trope-heavy query beats dense-only baseline (manual or script) — feeds **M1.6** exit

---

## 12. Version history

| Version | Date | Change |
|---------|------|--------|
| v1 | 2026-06-04 | Initial contract from M1.75b audit, OL 15k slice, D10–D12 |
| v1.1 | 2026-06-04 | POC scope ($0, 20–50 users); enrichment lanes A–D; paid upgrade ladder §8; 100k timing §10 |

---

## 13. Reviewer sign-off (you)

| Question | Answer |
|----------|--------|
| POC: 15k + $0 local enrichment only? | |
| Tier A/B/C split acceptable? | |
| Trope tags are soft rank hooks for POC (not ground truth)? | |
| Defer search/API enrichment until post-POC (§8)? | |
| 100k after POC validation, not before M1.6 on 15k? | |
| Proceed to **M1.75c-POC** implementation? | |

When POC rows are checked, **M1.75b is complete** and **M1.75c-POC** is the next build step per [PRODUCT_ROADMAP.md](./PRODUCT_ROADMAP.md).
