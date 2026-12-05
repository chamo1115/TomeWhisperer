# E3 decision: dropped from the thesis evaluation

**Date:** 2026-12-05  
**Freeze:** `thesis-freeze-v1` (`a4b590f`)  
**Saved snapshot:** `research/results/e3_baseline_catalog.md` (label `baseline_catalog`, git `8e1f885`, 2026-06-28)

This note is the scoped limitation for **RQ5** (catalog fallback). E3 is not re-run and is not a thesis result table.

## 1. What the saved snapshot measured

E3 compared three catalog retrieve configs (`dense_only`, `hybrid_rrf`, `hybrid_rerank`) on four **“like X”** queries from `KNOWN_ANCHOR_QUERIES` (`scripts/verify_m16_step3.py`, lines 42–63). Gold for each query is the **named query book** itself:

| Query (abbrev.) | Gold (`anchor`) |
|-----------------|-----------------|
| Survival hard SF like *The Martian* | The Martian |
| Historical suspense like *The Da Vinci Code* | The Da Vinci Code |
| Space opera like *Dune* | Dune |
| First-contact like *Project Hail Mary* | Project Hail Mary |

`research/scripts/run_e3_catalog_ablation.py` scores **Hit@1, Hit@3, and MRR** by asking whether that **anchor title string** appears in the retrieved title list (`hit_at_k` / `mrr_score`, lines 50–60; applied per query at lines 100–109). The saved report is **all zeros** on every config (`best_hit@1 = best_hit@3 = best_mrr = 0`, n = 4).

That metric cannot be a valid test of catalog fallback for “like X”:

- The task is to recommend **neighbors of X**, not to retrieve **X**. A system that put *The Martian* at rank 1 for “something like *The Martian*” would be succeeding at Hit@k and failing as a recommender.
- The product catalog path is built to return other works. `run_retrieve_pipeline` drops already-read rows before ranking (`app/retrieve_pipeline.py`, lines 185–200: “read exclusion”). The live retrieve node excludes read and TBR ids from the pool (`app/nodes/retrieve.py`, lines 33–36: `exclude = read_ids | want_list`).
- The E3 harness still uses those queries as **self-as-gold**. Even with an empty `read_list` and `exclude_ids=set()` (`run_e3_catalog_ablation.py`, lines 70–76), a well-decomposed “like X” query is not supposed to surface X in the top-k. Zeros are then **by construction or by design**, not evidence that hybrid retrieve is worse than dense-only.

The snapshot at `8e1f885` is kept as history. It is not interpreted as H5 (hybrid ≥ RRF ≥ dense on anchor MRR).

## 2. Decision

**E3 is dropped from the thesis evaluation.**

- **RQ5 / H5** (catalog Hit@k on anchor queries) is out of scope. The catalog fallback is described **qualitatively** in methods (when backlog is empty or the user asks for something new, retrieve runs on Open Library).
- The catalog-path **grounding** claim that remains in scope is the retrieve-lock invariant, measured by **E4** (and pytest proxies until a live E4 rerun): the generator may only talk about locked candidate ids, not freely invent catalog titles.
- This is a **scoped limitation**, not a hidden failed experiment. The all-zero table will not be presented as an empirical result.

## 3. What a valid future metric would use

A follow-on catalog eval would stop using the query book as gold. Each “like X” query needs an independent **relevance set**: held-out titles the reader later finished and judged similar, plus cheap structural agreement (same author, series, or overlapping subject/genre with X, excluding X itself). Hit@k / MRR would be scored against that set. Until those labels exist, catalog quality stays qualitative and lock/grounding stays with E4.
