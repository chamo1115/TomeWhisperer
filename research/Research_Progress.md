# Evidence-Grounded Dual-Memory Routing for Conversational Decision Support Agents

**Author:** Aurelio Miranda  
**Date:** June 2026  
**Document type:** Master's thesis — semester progress report  
**Status:** Work in progress — hypotheses stated; primary experiments not yet complete  

**Evaluation platform:** TomeWhisperer (LangGraph agent prototype in `app/`)  
**Experiment plan:** [Experiment_Roadmap.md](./Experiment_Roadmap.md)  
**Product implementation (separate):** [docs/M1_7a_MEMORY_FIRST.md](../docs/M1_7a_MEMORY_FIRST.md)

---

## Abstract

Large language model (LLM) agents increasingly combine **personal memory** with **external retrieval**, yet prior work optimizes long-horizon **recall** (LoCoMo-style QA) or **catalog recommendation** (conversational recsys), not **decision support over a user-owned candidate set** with **grounded explanations**. We propose a **dual-memory routing architecture**: deterministic retrieval of structured **evidence bundles** from personal SQL memory, LLM ranking under evidence constraints, and hybrid catalog RAG as an explicit fallback tier. We formulate four research questions with falsifiable hypotheses, describe a formative task taxonomy (n≈11), and report implementation status of a reference agent. Controlled experiments (routing accuracy, evidence ablation, retrieve-lock grounding, catalog baseline) and a user study are planned; **no final conclusions are claimed in this report**.

---

## 1. Introduction

### 1.1 Motivation

Conversational agents for personal domains (reading, tasks, media queues) must:

1. **Retrieve** from personal structured memory (lists, notes, social inputs)
2. **Retrieve** from shared external corpora when discovery is appropriate
3. **Explain** choices without inventing user history

Current systems treat these as one problem—typically **vector RAG over documents** or **extracted memory facts**—and evaluate on **QA accuracy** or **catalog Hit@k**. Less studied is the **decision task**: *given items the user already knows about, which fits today, and why?*

### 1.2 Research objective

Design, implement, and empirically evaluate an agent architecture that:

- **Routes** queries to the correct memory source (personal backlog vs catalog vs discuss)
- **Grounds** LLM explanations in structured **evidence bundles** per candidate
- **Separates** deterministic retrieval from probabilistic reasoning (two-layer pattern)

Reading life is our **evaluation domain**. The contribution is **architectural and empirical**, not a commercial product specification.

### 1.3 Contributions (target)

| # | Contribution | Type |
|---|--------------|------|
| **C1** | Formalization of **personal backlog decision support** as distinct from memory QA and catalog CRS | Problem formulation |
| **C2** | **Dual-memory routing** policy + **evidence bundle** schema for constrained LLM ranking | Systems method |
| **C3** | **Evaluation protocol** — evidence citation accuracy, routing accuracy, retrieve-lock hallucination rate | Methodology |
| **C4** | Empirical comparison on reference platform + formative / user studies | Empirical (in progress) |

---

## 2. Problem Formulation

### 2.1 Task definition

Let user \(u\) have personal memory \(M_u = (R, W, E)\):

- \(R\) — read history with optional notes and ratings  
- \(W\) — want/backlog with optional `want_note`  
- \(E\) — evidence events (friend recommendations, imports; planned append-only log)

Let external catalog be \(C\) — shared corpus with hybrid sparse+dense retrieval.

**Decision query** \(q\): natural language request to choose among items in \(W\) (or compare subsets), possibly conditioned on mood/context in \(q\).

**Discovery query** \(q'\): request for new items from \(C\) not necessarily in \(W\).

**Agent output:** ranked subset \( \hat{Y} \subset W \) (or \( \hat{Y} \subset C \)) plus explanation \(\hat{e}\) citing evidence from \(M_u\).

**Failure modes to measure:**

- **Source error** — retrieves from \(C\) when task requires \(W\)
- **Evidence hallucination** — \(\hat{e}\) cites facts not in \(M_u\)
- **Title hallucination** — recommends books ∉ retrieved candidate pool

### 2.2 Query taxonomy (from formative study)

| Type | Example | Expected source |
|------|---------|-----------------|
| **decision** | “What should I read next?” | Personal backlog |
| **decision_mood** | “Something light from my unread list” | Personal backlog + mood filter |
| **decision_compare** | “Compare these two on my want list” | Memory discuss |
| **recall_evidence** | “Why did I save X?” | Memory discuss |
| **discovery_explicit** | “Something new in sci-fi” | Catalog |
| **discovery_anchor** | “Like Dune but shorter” | Catalog (+ anchor decompose) |
| **discovery_from_history** | “From my reads, recommend new ones” | Read-profile → catalog |

Formative interviews (n≈11) suggest **decision** and **recall_evidence** dominate **discovery** for target users — motivating routing hypotheses, not product priority alone.

---

## 3. Related Work

### 3.1 Long-horizon agent memory

MemGPT (Packer et al., 2023), Mem0 (Chhikara et al., 2025), AdaMem (2026), TiMem (ACL 2026) optimize **multi-session recall** on benchmarks such as LoCoMo. **Gap:** they do not evaluate **choice among owned backlog items** with **per-candidate evidence**.

### 3.2 Memory-store routing

MemRouter (“Did You Check the Right Pocket?”, 2026) studies **which store** to query for efficiency. **Gap:** store routing for **decision task types**, not only token cost.

### 3.3 Agentic and self-correcting RAG

Self-RAG (ICLR 2024), CRAG (2024), Reasoning Agentic RAG survey (IJCNLP 2025) improve **document** retrieval and reflection. **Gap:** personal **structured** evidence, not web passages.

### 3.4 Retrieve-then-reason

ALR² (2024), Search-o1 (EMNLP 2025) separate retrieval from reasoning over **documents**. **Gap:** retrieval object is **user-relationship evidence**, not long-context spans.

### 3.5 Conversational recommendation

CRAG for LLM-CRS (2025), user-centric CRS (RecSys 2023) recommend from **catalog + CF**. **Gap:** default source is not **user-owned backlog**.

### 3.6 Positioning statement

> Prior work advances memory recall, store routing, and catalog RAG independently. We study **joint routing and evidence-grounded reasoning** for **personal decision support**, with metrics beyond QA and catalog Hit@k.

Full bibliography: [Research_Progress.md § References](./Research_Progress.md) (same folder) or Experiment Roadmap appendix.

---

## 4. Proposed Method

### 4.1 Architecture overview

```
                    User message q
                          │
                          ▼
              ┌───────────────────────┐
              │  Router π(q, M_u)     │  ← RQ1, RQ4
              │  → source ∈ {W, C, D} │
              └───────────┬───────────┘
                          │
         ┌────────────────┼────────────────┐
         ▼                ▼                ▼
   Personal W      Catalog C         Discuss D
         │                │                │
  SQL fetch ≤k     hybrid RAG      SQL fetch evidence
  evidence bundle  lock top-3       answer only
         │                │                │
         └────────► LLM rank/explain ◄──────┘
                    (cite evidence)     ← RQ2, RQ3
```

**Two-layer pattern (personal path):**

- **Layer 1 (deterministic):** SQL + light scoring → candidates \(\{c_i\}\) each with evidence bundle \(b_i\)  
- **Layer 2 (LLM):** rank/explain using \(\{(c_i, b_i)\}\) only — no catalog search

### 4.2 Evidence bundle schema

For each backlog candidate \(c\):

| Field | Role |
|-------|------|
| `title`, `author`, `book_id` | Identity |
| `want_note` | User-provided reason for saving |
| `friend_evidence` | Social recommendation text |
| `read_memory_hooks` | Similar loved/DNF reads (≤5) |
| `catalog_blurb` | Optional metadata when `book_id` ∈ \(C\) |
| `evidence_lines[]` | Flattened bullets passed to LLM |

**Hypothesis H2:** explanations conditioned on `evidence_lines` have lower hallucination rate than titles-only or unstructured memory dumps.

### 4.3 Routing policy (research spec)

Function \(\pi(q, |W|, \text{type}(q))\):

| Condition | Route |
|-----------|-------|
| `decision*` query types ∧ \|W\| ≥ τ (τ=3) | Personal backlog |
| `discovery_explicit` or \|W\| < τ | Catalog |
| `discovery_from_history` | Read-profile → catalog |
| `recall_evidence`, `decision_compare` | Discuss (memory) |

Product implementation: `app/memory_retrieve.py` (planned). Research stub: `research/scripts/run_e1_routing_eval.py`.

### 4.4 Baselines (for experiments)

| Baseline | Description |
|----------|-------------|
| **B0 — Catalog-default** | All recommend queries → hybrid RAG (current production path) |
| **B1 — Full-context** | Dump truncated \(W\) into prompt; LLM picks freely |
| **B2 — Vector memory** | Embed want titles/notes; top-k → LLM (Mem0-style, no SQL structure) |
| **B3 — Titles-only** | SQL fetch titles; no evidence bundle (ablation) |
| **B4 — Proposed** | SQL + evidence bundle + constrained rank |

---

## 5. Research Questions and Hypotheses

| ID | Question | Hypothesis | Primary experiment |
|----|----------|------------|-------------------|
| **RQ1** | Does dual-memory routing beat catalog-default on decision queries? | **H1:** Proposed router ↑ routing accuracy and user preference on decision queries | E1, E6 |
| **RQ2** | Do evidence bundles reduce hallucinated justifications? | **H2:** Full bundle ↑ evidence citation accuracy vs B3 | E2 |
| **RQ3** | Is two-layer SQL→LLM better than monolithic RAG for bounded \(W\)? | **H3:** B4 ↑ grounding, ↓ tokens vs B1, B2 | E2, E3 |
| **RQ4** | Can query types predict required memory source? | **H4:** Taxonomy + rules match expert labels ≥85% | E1 |
| **RQ5** | (Secondary) Catalog fallback quality when \|W\| thin | **H5:** Hybrid+rerank acceptable Hit@3 on anchor set | E3 |

**Thesis spine:** RQ1–RQ4. RQ5 documents fallback tier only.

---

## 6. Formative Study (Problem Characterization)

**Method:** Semi-structured interviews + problem discovery survey, n≈11.  
**Role in thesis:** Derive query taxonomy (§2.2) and motivate H1/H4 — **not** validation.

**Findings (thematic):**

1. Users already possess candidate sets; pain is **overchoice** and **forgotten context**
2. **Why saved** matters as much as **what** to read
3. Catalog discovery is **secondary** unless explicitly requested or backlog is thin

**Research use:** Justifies treating personal backlog as first-class retrieval source. See Experiment Roadmap for raw → label mapping.

---

## 7. Implementation Status (Reference Platform)

TomeWhisperer is the **research prototype**, not the thesis contribution itself.

| Component | Status | Supports experiment |
|-----------|--------|---------------------|
| LangGraph agent + planner routing | Implemented | E1 (partial) |
| Hybrid catalog retrieve + rerank lock | Implemented | E3, E4, E5 |
| Retrieve-then-explain (locked top-3) | Implemented | E4 |
| Paste import + structured lists/notes | Implemented | E2 profile construction |
| Personal backlog router + evidence bundles | **Not implemented** | E2, E6 blocked |
| `reading_events` append-only log | **Not implemented** | E2 friend evidence |

**Engineering regression:** 473 pytest cases — stability baseline, not thesis results.

---

## 8. Evaluation Plan Summary

Detailed protocols, existing-test mapping, and scripts: **[Experiment_Roadmap.md](./Experiment_Roadmap.md)**

| Exp | Name | Status |
|-----|------|--------|
| **E1** | Routing accuracy on labeled scenarios | Partial — script ready; M1.7a router pending |
| **E2** | Evidence bundle ablation | **Not started** — needs memory_retrieve |
| **E3** | Catalog retrieval ablation (fallback) | Script ready — needs DB |
| **E4** | Retrieve-lock hallucination audit | Partial — pytest proxy |
| **E5** | Two-layer vs monolithic comparison | **Not started** |
| **E6** | User study (n=20–30) | **Not started** — late thesis |

---

## 9. Preliminary Results (Limited Scope)

**No thesis conclusions yet.** Early signals only:

1. **E1 (heuristic stub):** Intent-action routing matches golden cases on core transcript tests (`tests/test_golden_transcripts.py`). Memory-source routing **fails** on decision queries today because product defaults to catalog — **confirms need for H1**.
2. **E4 (pytest):** Retrieve-lock path prevents recommend node from expanding beyond reranked pool in mocked runs.
3. **Formative taxonomy** derived; labeled scenario file: `research/scenarios/routing_gold.json`.

Results JSON: `research/results/` (generated by scripts).

---

## 10. Timeline

| Phase | Period | Research deliverable |
|-------|--------|----------------------|
| Progress report | Jun 2026 | This document + Experiment Roadmap |
| Implement router + bundles | Jul 2026 | E1 complete, E2 runnable |
| Ablation + routing eval | Aug 2026 | E2, E3, E5 results tables |
| User study | Sep–Oct 2026 | E6 |
| Thesis writing | Nov 2026–defense | Chapters 4–6 with results |

Product deploy (hosting) is orthogonal — enables E6 on Telegram but not required for E1–E5 on CLI.

---

## 11. Risks and Limitations

- **Domain specificity** — reading domain; generalizability discussed in thesis §7
- **Small formative n** — characterization only
- **Local LLM** — reproducibility vs API models
- **Implementation lag** — E2/E6 depend on memory_retrieve module

---

## 12. References

```bibtex
@article{packer2023memgpt,
  title={MemGPT: Towards LLMs as Operating Systems},
  author={Packer, Charles and others},
  journal={arXiv:2310.08560},
  year={2023}
}
@article{chhikara2025mem0,
  title={Mem0: Building Production-Ready AI Agents with Scalable Long-Term Memory},
  journal={arXiv:2504.19413},
  year={2025}
}
@inproceedings{asai2024selfrag,
  title={Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection},
  booktitle={ICLR},
  year={2024}
}
@article{memrouter2026,
  title={Did You Check the Right Pocket? Cost-Sensitive Store Routing for Memory-Augmented Agents},
  journal={arXiv:2603.15658},
  year={2026}
}
@inproceedings{planrag2024,
  title={PlanRAG: A Plan-then-Retrieval Augmented Generation for LLMs as Decision Makers},
  booktitle={NAACL},
  year={2024}
}
@article{zhu2025cragcrs,
  title={Collaborative Retrieval for LLM-based Conversational Recommender Systems},
  journal={arXiv:2502.14137},
  year={2025}
}
@article{memorysurvey2026,
  title={Memory for Autonomous LLM Agents: Mechanisms, Evaluation, and Emerging Frontiers},
  journal={arXiv:2603.07670},
  year={2026}
}
```

---

## Appendix A — Product alignment (internal only)

| Research item | Product module | Doc |
|---------------|----------------|-----|
| Router π | `infer_recommend_mode()` | `docs/M1_7a_MEMORY_FIRST.md` |
| Evidence bundle | `build_evidence_bundle()` | same |
| E6 user study | M1.7 playtest | `docs/M1_7_DEMO_SCRIPT.md` |

Keep product milestones **out of thesis chapters**; use this appendix for team sync only.
