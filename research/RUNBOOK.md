# Thesis research runbook

Checklist for prompts P0–P14. Update Status / Date / Commit as each prompt finishes.

| Prompt | What | Status | Date | Commit | Notes |
|--------|------|--------|------|--------|-------|
| P0 | Gitignore, freeze tag, research branch | done | 2026-12-02 | `a4b590f` (tag `thesis-freeze-v1`); `e7d6a5f` FREEZE.md | Branch `thesis-research`. Tests were 1118 passed / 27 failed; freeze committed anyway. |
| P1 | Guardrail rules + runbook | done | 2026-12-02 | | Guardrails, CLAUDE.md, DEVIATIONS.md, RUNBOOK.md; gitignore `research/scenarios/**/private/` |
| P2 | Extend `research_output.py` + cached LLM client | done | 2026-12-02 | | schema_version 2 envelope; `research/lib/llm_client.py` |
| P3 | Benchmark generator | done | 2026-12-05 | | 48 profiles / 240 queries; headline metrics HER/abstention, not gold-in-top-3 |
| P4 | E2 runner + timing dry run | pending | | | |
| P5 | Claim extraction, judge, human validation | pending | | | |
| P6 | E1 rebuild (labeling in parallel) | pending | | | Start labeling by Dec 5 |
| P7 | E5 minimal scaling | pending | | | Bonus; only if P4 timing allows |
| P8 | E4 live hallucination audit | pending | | | Bonus |
| P9 | Counterfactual faithfulness | pending | | | Bonus |
| P10 | Error taxonomy (light) | pending | | | Bonus |
| P11 | Record E3 decision | done | 2026-12-05 | | **E3 dropped** — `research/E3_DECISION.md` |
| P12 | Tables and figures | pending | | | |
| P13 | Proposal scaffold | done | 2026-12-05 | | English `research/proposal/proposal.tex`; E3 dropped in methods |
| P14 | Reproducibility check and handoff | pending | | | |
