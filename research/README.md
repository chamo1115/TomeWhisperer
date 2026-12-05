# TomeWhisperer — Research Track

This folder holds **thesis research** artifacts — separate from product milestones in `docs/`.

| Document | Purpose |
|----------|---------|
| [Progress_Report_June2026.tex](./Progress_Report_June2026.tex) | **LaTeX progress report** for advisor / Overleaf |
| [Research_Progress.md](./Research_Progress.md) | Progress report for advisor |
| [Experiment_Roadmap.md](./Experiment_Roadmap.md) | Full experiment plan |
| [RESEARCH_GATES.md](./RESEARCH_GATES.md) | **When to run scripts vs product phases** (+ **2026-08-17 checkpoint / resume list**) |
| [E3_DECISION.md](./E3_DECISION.md) | **E3 dropped** — all-zero Hit@k was scoring the query anchor |

**Now (2026-08-17):** Research evals paused until product **M1.74.8** golden Will I like quality. Product polish slice landed — see [POST_PLAYTEST_ROADMAP.md](../docs/POST_PLAYTEST_ROADMAP.md) § Session checkpoint. Resume order locked in [RESEARCH_GATES.md](./RESEARCH_GATES.md) § Checkpoint.

## Output artifacts

Every script writes **two files** by default (use `--label` to name snapshots):

| Format | Purpose |
|--------|---------|
| `research/results/{exp}_{label}.json` | Machine-readable — use with `compare_results.py` |
| `research/results/{exp}_{label}.md` | Human-readable report for thesis/advisor |

```bash
# Baseline (Gate G1 — run before M1.7a Phase 1)
python research/scripts/run_e1_routing_eval.py --label baseline_pre_m17a

# After Phase 1 (Gate G2)
python research/scripts/run_e1_routing_eval.py --label post_phase1
python research/scripts/compare_results.py \
  research/results/e1_baseline_pre_m17a.json \
  research/results/e1_post_phase1.json
```

Use `--no-save` for console-only dry runs.

## Scripts

| Script | Experiment | Status |
|--------|------------|--------|
| `scripts/run_e1_routing_eval.py` | E1 — routing accuracy on labeled scenarios | Runnable (heuristic routing) |
| `scripts/run_e3_catalog_ablation.py` | E3 — catalog retrieval ablation (Hit@k) | **Dropped** (see [E3_DECISION.md](./E3_DECISION.md)); do not rerun for the proposal |
| `scripts/run_e4_retrieve_lock_audit.py` | E4 — retrieve-lock audit | Runnable |
| `scripts/run_e7_whisper_eval.py` | E7 — whisper routing + resolution (M1.696) | **TBD** (Phase 2.1) |
| `scripts/compare_results.py` | Diff two JSON snapshots → `.compare.md` | Runnable |

## Data

| Path | Purpose |
|------|---------|
| `scenarios/routing_gold.json` | Labeled queries for E1 (routing) + E4 (task taxonomy) |
| `scenarios/backlog_decision_gold.json` | Synthetic user profiles + decision queries (E2 — after M1.7a) |
| `scenarios/whisper_gold.json` | Whisper intent + resolution + friend memory (E7 — M1.696) |

## Relationship to product

Research defines **what to measure and compare**. Product (`docs/M1_7a_MEMORY_FIRST.md`, `app/`) implements the winning architecture. When an experiment passes, promote the behavior to product regression tests in `tests/`.

**Do not** mix milestone IDs (M1.7a) into thesis prose — map them in [Experiment_Roadmap.md](./Experiment_Roadmap.md) § Product alignment only.
