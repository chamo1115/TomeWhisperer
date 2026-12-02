# Experiment Roadmap

**Thesis evaluation plan** for dual-memory routing and evidence-grounded decision agents.  
**Companion:** [Research_Progress.md](./Research_Progress.md) · **Gates:** [RESEARCH_GATES.md](./RESEARCH_GATES.md)

This document is **research-only**. Product milestones live in `docs/`. When an experiment succeeds, promote invariants to `tests/` as regression guards.

**Scheduling lock (2026-08-12):** Pause new research evals until product **M1.74.8** (Will I like quality) ships. Then follow the resume list in [RESEARCH_GATES.md](./RESEARCH_GATES.md) § Checkpoint.

---

## Overview

| Exp | Name | RQ | Status (2026-08-12) | Script |
|-----|------|-----|---------------------|--------|
| **E1** | Routing accuracy | RQ1, RQ4 | 🟡 Pilot done (n≈10, G1/G2 ✅); **rerun + expand ≥50 after M1.74.8** | `run_e1_routing_eval.py` |
| **E2** | Evidence bundle ablation | RQ2, RQ3 | 🔴 **Blocked on script** (product bundles exist) — **thesis priority #1 after E1 rerun** | TBD: `run_e2_evidence_ablation.py` |
| **E3** | Catalog retrieval ablation | RQ5 | 🟢 Baseline saved (`e3_baseline_catalog`) | `run_e3_catalog_ablation.py` |
| **E4** | Retrieve-lock grounding audit | RQ3 (catalog path) | 🟡 Baseline saved; **rerun after M1.74.8** | `run_e4_retrieve_lock_audit.py` |
| **E5** | Two-layer vs monolithic | RQ3 | 🔴 Not started | TBD: `run_e5_two_layer_compare.py` |
| **E6** | User study | RQ1, H1 (preference) | 🔴 Formal write-up TBD (playtest/survey exist in product docs) | Protocol in §6 |
| **E7** | Whisper routing + resolution + friend memory | RQ1, RQ6 | 🔴 Script TBD; pytest interim for G5–G7 | TBD: `run_e7_whisper_eval.py` |

Legend: 🟢 runnable now · 🟡 partial · 🔴 blocked / not started

---

## Experiment E1 — Routing accuracy

### Research question
Can router \(\pi(q)\) assign the correct **memory source** (personal backlog vs catalog vs discuss) for labeled queries?

### Hypothesis
**H4:** Rule + planner taxonomy achieves ≥85% memory-source accuracy on expert-labeled set (n≥50 scenarios).

### Protocol

1. **Dataset:** `research/scenarios/routing_gold.json` (expand to 50–100 scenarios)
2. **Labels:** `expected_intent_actions`, `expected_memory_source`, `query_type`
3. **Systems under test:**
   - **S1:** Heuristic actions only (`infer_actions_from_message`) — today
   - **S2:** `infer_recommend_mode()` — after `app/memory_retrieve.py`
   - **S3:** Full planner (LLM) — optional upper bound
4. **Metrics:**
   - Intent-action accuracy (micro)
   - Memory-source accuracy (micro)
   - Per-class F1 by `query_type`
   - Confusion matrix (decision → catalog errors are critical)

### Baselines

| System | Expected weakness |
|--------|-------------------|
| Catalog-default (S0, current product) | Fails R001, R002 — routes to catalog |
| S2 proposed router | Should fix decision queries |

### Existing test coverage (reuse)

| Test / artifact | What it validates | Gap |
|-----------------|-------------------|-----|
| `tests/test_golden_transcripts.py` | Intent actions on 8 golden msgs | No memory-source labels |
| `tests/test_refined_rec_routing.py` | Discuss vs recommend disambiguation | No backlog routing |
| `tests/test_actions.py`, `test_compound_actions.py` | Action inference | Non-rec only |
| `scripts/verify_suite1_routing.py` | Manual routing suite | Not scored as research metric |
| `research/scenarios/routing_gold.json` | Labeled research set | Needs expansion |

### Still to build

- [ ] Expand scenarios to **50–100** (include edge cases: empty W, explicit discovery, mood)
- [ ] Implement `infer_recommend_mode()` in product → re-run E1
- [ ] `research/scripts/run_e1_routing_eval.py` — wire to product router when ready
- [ ] Optional: LLM planner eval with frozen prompts (cost-controlled)

### Run now

```bash
python research/scripts/run_e1_routing_eval.py
python research/scripts/run_e1_routing_eval.py --json-out research/results/e1_routing.json
```

### Product alignment
Implements **M1.7a** intake routing — product gains correct default path for “what next?”

---

## Experiment E2 — Evidence bundle ablation

### Research question
Do structured **evidence bundles** reduce hallucinated justifications vs titles-only or unstructured memory?

### Hypothesis
**H2:** Condition `full_evidence_bundle` achieves highest **evidence citation accuracy (ECA)** and lowest **hallucinated evidence rate (HER)** on synthetic + human audit.

### Protocol

1. **Profiles:** `research/scenarios/backlog_decision_gold.json` (expand to 10–20 profiles, 2–4 queries each)
2. **Conditions (within-subject):**
   - **C0 — titles_only:** candidate titles + authors
   - **C1 — titles_plus_notes:** + raw `want_note` text
   - **C2 — full_evidence_bundle:** `evidence_lines` with hooks, friend rec, blurb
3. **Fixed:** same LLM, same candidate set (SQL fetch), same queries
4. **Metrics:**
   - **ECA:** fraction of cited claims in reply that match a gold evidence key
   - **HER:** fraction of replies citing evidence not in bundle
   - **Gold-in-top3:** gold candidate appears in model rank (when labeled)
   - **Token count** to LLM (efficiency)

### Human audit (minimum)

- 3 raters × 30 reply pairs (blinded to condition)
- Rubric 1–5: grounding, usefulness, hallucination (yes/no)

### Existing test coverage

| Test / artifact | What it validates | Gap |
|-----------------|-------------------|-----|
| `tests/test_read_note_store.py` | Notes persist in DB | Not used in rec |
| `tests/test_paste_import_phase6.py` | Import captures notes | No LLM eval |
| `tests/test_onboarding_import.py` | Messy paste → notes | No evidence bundle |
| `tests/test_recommend_notes.py` | Rec with read context | Catalog path, not backlog |

### Still to build

- [ ] `app/memory_retrieve.py` — `fetch_backlog_candidates`, `build_evidence_bundle`
- [ ] `research/scripts/run_e2_evidence_ablation.py` — run 3 conditions, log prompts/responses
- [ ] `research/scripts/score_evidence_citation.py` — automatic ECA/HER from gold keys
- [ ] Expand `backlog_decision_gold.json` with gold evidence keys per query
- [ ] IRB / consent if human raters outside team (check department policy)

### Product alignment
Core **M1.7a Phase 1–2** — backlog rec cites real notes

---

## Experiment E3 — Catalog retrieval ablation (fallback tier)

### Research question
When personal backlog is insufficient, does hybrid+rerank retrieval meet acceptable anchor Hit@k?

### Hypothesis
**H5:** `hybrid_rerank` ≥ `hybrid_rrf` ≥ `dense_only` on MRR (anchor queries).

### Protocol

1. **Queries:** `KNOWN_ANCHOR_QUERIES` in `scripts/verify_m16_step3.py` (expand to 15–20)
2. **Configs:** dense_only, hybrid_rrf, hybrid_rerank
3. **Metrics:** Hit@1, Hit@3, MRR, mean latency ms

### Existing test coverage

| Test / artifact | What it validates | Gap |
|-----------------|-------------------|-----|
| `tests/test_retrieve_pipeline.py` | Filter-before-rank, dedupe | Not Hit@k |
| `tests/test_bm25_retrieve.py` | BM25 + RRF fusion | Unit-level |
| `tests/test_reranker.py` | Rerank ordering | Mock pool |
| `tests/test_rec_query_decompose.py` | Query decompose | No end-to-end Hit@k |
| `scripts/verify_m16_step3.py` | Manual smoke | Not automated JSON |

### Run now

```bash
python research/scripts/run_e3_catalog_ablation.py
python research/scripts/run_e3_catalog_ablation.py --json-out research/results/e3_ablation.json
```

**Requires:** `data/tomewhisperer.db`

### Still to build

- [ ] Add 5–10 anchor queries to shared golden list
- [ ] Record latency in JSON output
- [ ] One paragraph in thesis — fallback tier documented, then frozen

### Product alignment
**M1.6** frozen as Tier-C fallback — no further product investment unless E6 shows discovery demand

---

## Experiment E4 — Retrieve-lock grounding audit (catalog path)

### Research question
Does **retrieve-then-explain** with locked candidates eliminate **title hallucination** outside the pool?

### Hypothesis
On catalog path, **hallucinated title rate = 0** when `rerank_locked` is set; LLM only explains fixed IDs.

### Protocol

1. **Automated:** pytest on rerank lock invariants
2. **Live (optional):** 20 discovery queries → parse recommended titles → verify ⊆ retrieved pool
3. **Metric:** **HTIR** (hallucinated title rate) = |recommended \ pool| / |recommended|

### Existing test coverage

| Test | Validates |
|------|-----------|
| `tests/test_reranker.py::test_retrieve_node_sets_rerank_locked` | Lock flag set |
| `tests/test_reranker.py::test_recommend_node_rerank_locked_streams_explanation` | Explains locked set |
| `tests/test_rec_dedupe.py` | Work dedupe in pool |
| `tests/test_retrieve_pipeline.py` | Read/want exclusion |

### Run now

```bash
python research/scripts/run_e4_retrieve_lock_audit.py
```

### Still to build

- [ ] `research/scripts/run_e4_live_hallucination_audit.py` — 20 queries, real Ollama, HTIR score
- [ ] Compare HTIR: locked vs ablated (LLM picks freely from catalog) — **strong thesis figure**

### Product alignment
Validates **D10** retrieval-first design already shipped

---

## Experiment E5 — Two-layer vs monolithic comparison

### Research question
For bounded backlog |W| ≤ 15, is **SQL + evidence bundle + LLM** better than monolithic alternatives?

### Hypothesis
**H3:** B4 beats B1 (full-context dump) and B2 (vector memory) on ECA at lower token cost.

### Protocol

| Arm | Description |
|-----|-------------|
| **B1 — Full-context** | Serialize all want rows into prompt |
| **B2 — Vector memory** | Embed notes/titles, top-10 → LLM |
| **B4 — Proposed** | SQL evidence bundle → LLM |

Same queries as E2. Metrics: ECA, HER, tokens, latency.

### Existing test coverage

None for backlog path — **blocked on E2 infrastructure**.

### Still to build

- [ ] All E2 prerequisites
- [ ] `research/scripts/run_e5_two_layer_compare.py`
- [ ] Optional: Mem0-style baseline using their API (related work comparison)

### Product alignment
Justifies two-layer design in **M1.7a** vs simpler shortcuts

---

## Experiment E6 — User study (late thesis)

### Research question
Do users prefer backlog-first routing (B4) over catalog-default (B0) for decision queries, and do they treat the agent as a **system of record**?

### Hypothesis
**H1 (preference):** Within-subject preference for B4 on decision queries (majority prefer or rate higher).  
**H6 (retention):** ≥50% return at 7 days; majority “upset if data lost” on exit interview.

### Protocol (draft)

- **n:** 20–30 (classmates + remote friends)
- **Design:** within-subject — counterbalance B0 vs B4 order
- **Tasks:** import list → 3 decision queries → 1 discovery query → discuss “why saved”
- **Measures:**
  - Preference Likert (1–5) per query
  - NASA-TLX optional (cognitive load)
  - Exit: system-of-record question
  - Log: routing path, ECA proxy from logs

### Existing assets

| Asset | Use |
|-------|-----|
| `docs/M1_7_DEMO_SCRIPT.md` | Task script base |
| M1.68 import UX | Onboarding |
| Telegram or CLI | Delivery |

### Still to build

- [ ] Consent form + department approval
- [ ] Deploy hosted bot (Hetzner etc.)
- [ ] B4 implementation complete
- [ ] Analysis script for preference + retention

### Product alignment
**M1.7 playtest** — product validation overlaps; frame as **research study** for thesis

---

## Experiment E7 — Whisper routing, resolution & friend memory (M1.696)

### Research question
Can rule-based **whisper routing** and **multi-source target resolution** (want / read / last rec) handle social share requests without misrouting discuss/rec — and does **friend recommendation memory** support accurate recall after redeem?

### Hypothesis
**H7:** Intent + resolution accuracy ≥ **85%** on `research/scenarios/whisper_gold.json`; friend-rec queries ≥ **85%** after Phase 4.2.

### Protocol

1. **Dataset:** `research/scenarios/whisper_gold.json` (expand to 20–30)
2. **Metrics:** intent accuracy, resolution accuracy (source + title/ordinal), friend-memory query accuracy
3. **Snapshots:** `baseline_pre_m696` (**G5**) → `post_m696_whisper_core` (**G6**) → `post_m696_friend_memory` (**G7**)

### Run (when script ships)

```bash
python research/scripts/run_e7_whisper_eval.py --label baseline_pre_m696
python research/scripts/run_e7_whisper_eval.py --label post_m696_whisper_core
```

**Interim:** `tests/test_whisper_share.py`, `tests/test_whisper_memory.py`.

### Product alignment
**M1.696** — gates **G5–G7** in [RESEARCH_GATES.md](./RESEARCH_GATES.md)

---

## Master mapping: Research RQ → Tests → Scripts → Product

| RQ | Hypothesis | Existing pytest / scripts | Research script | Still needed | Product module |
|----|------------|---------------------------|-----------------|--------------|----------------|
| RQ1 | H1 | `test_golden_transcripts`, `test_refined_rec_routing` | E1 | `infer_recommend_mode`, expand scenarios | `memory_retrieve.py`, intake branch |
| RQ2 | H2 | `test_read_note_store`, import tests | E2 | Full E2 pipeline + scoring | `build_evidence_bundle` |
| RQ3 | H3 | `test_reranker` (catalog lock) | E4, E5 | E5 monolithic baselines | recommend branch |
| RQ4 | H4 | partial E1 | E1 | 50+ labeled scenarios | routing policy |
| RQ5 | H5 | `test_retrieve_pipeline`, `verify_m16_step3` | E3 | Expand anchors | M1.6 (frozen) |
| RQ6 | H7 | `test_whisper_share.py` (TBD) | E7 | `run_e7_whisper_eval.py`, expand whisper_gold | M1.696 whisper route |

---

## Existing test suite inventory (473 tests)

Use for **engineering stability** — cite count in thesis §implementation, not as empirical results.

| Category | Key files | Research relevance |
|----------|-----------|-------------------|
| **Routing / intent** | `test_golden_transcripts.py`, `test_refined_rec_routing.py`, `test_welcome_routing.py` | E1 inputs |
| **Catalog retrieve** | `test_retrieve_pipeline.py`, `test_bm25_retrieve.py`, `test_reranker.py`, `test_rec_query_decompose.py` | E3, E4 |
| **Grounding / lock** | `test_reranker.py`, `test_rec_dedupe.py` | E4 |
| **Memory capture** | `test_paste_import_phase6.py`, `test_onboarding_import.py`, `test_read_note_store.py` | E2 profile setup |
| **Discuss** | `test_discuss_utils.py` | E1 discuss routing |
| **E2E** | `test_e2e.py` | Smoke only |

**Not research-grade eval:** mocked LLM in most unit tests — live eval requires `research/scripts/*` with Ollama.

---

## Execution schedule

| Week | Deliverable |
|------|-------------|
| **W1** | Run E1, E3, E4 — save JSON to `research/results/` |
| **W2–3** | Implement memory_retrieve + router (product) |
| **W4** | E2 + E5 first results table |
| **W5–6** | Expand scenarios; human audit pilot (n=3 raters) |
| **W7–10** | E6 user study |
| **W11+** | Thesis results chapter |

---

## Results directory

```
research/results/
  e1_baseline_pre_m17a.json    # machine compare
  e1_baseline_pre_m17a.md      # human report
  e1_post_phase1.compare.md    # delta from compare_results.py
```

Each JSON snapshot includes `label`, `timestamp_utc`, `git_revision`, and `metrics`.  
Scripts default to saving both formats; use `--no-save` to print only.

See [RESEARCH_GATES.md](./RESEARCH_GATES.md) for product phase alignment.

JSON/CSV are gitignored; `.md` snapshots may be committed for thesis backup.

---

## Scripts to implement (backlog)

| Script | Priority | Blocker |
|--------|----------|---------|
| `run_e7_whisper_eval.py` | P0 | M1.696 Phase 2.1 routing |
| `run_e2_evidence_ablation.py` | P0 | E2 scoring pipeline |
| `score_evidence_citation.py` | P0 | E2 outputs |
| `run_e5_two_layer_compare.py` | P1 | E2 |
| `run_e4_live_hallucination_audit.py` | P1 | Ollama + time |
| `expand_routing_scenarios.py` | P2 | manual labeling |

---

## Thesis figures (target)

1. **Architecture diagram** — router + two-layer path (from Research_Progress §4)
2. **E1 confusion matrix** — decision misrouted to catalog
3. **E2 bar chart** — ECA by condition (C0, C1, C2)
4. **E3 table** — Hit@k ablation (fallback tier)
5. **E4** — HTIR locked vs unlocked
6. **E6** — preference Likert + retention
7. **E7** — whisper intent/resolution accuracy + friend memory recall

---

## Product sync rule

When research proves a behavior:

1. Add scenario to `research/scenarios/*.json`
2. Promote invariant to `tests/` if automatable
3. Document in `tests/REGRESSION_CASES.md` with `TW-RES-###` prefix (research-sourced)

Research leads product for **routing** and **evidence**; product leads research for **deploy** and **UX**.
