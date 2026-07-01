# Research gates (product ↔ thesis)

**Rule:** Do not pass a product phase gate until the listed research snapshot is saved under `research/results/`. Each run produces **`.json` + `.md`** with the same basename for human review and programmatic compare.

Full experiment specs: [Experiment_Roadmap.md](./Experiment_Roadmap.md)

---

## Gate summary

| Gate | When (product) | Run before continuing | Label example | Pass criterion |
|------|----------------|----------------------|---------------|----------------|
| **G0** | Optional — anytime before M1.7a | E3 + E4 (optional) | `baseline_catalog`, `baseline_lock` | E4 pytest pass; E3 saved for thesis appendix |
| **G1** | **Before M1.7a Phase 1 code** | **E1** | `baseline_pre_m17a` | Files saved (failures OK — that's the baseline) |
| **G2** | **After M1.7a Phase 1** — before Phase 2 | **E1** | `post_phase1` | `memory_source_accuracy` ≥ **0.85** |
| **G3** | **After evidence bundles wired** — before Phase 3 | **E2** (TBD script) | `post_evidence_bundle` | ECA improves vs `titles_only` ablation |
| **G4** | **Before M1.7 playtest** | **E6** protocol | `playtest_v1` | Study complete (late thesis) |

**Hard stops:** Do not start M1.7a Phase 2 until **G2** passes. Do not start M1.7 playtest until **G2 + G3** (or document waiver with advisor).

---

## Commands

### G1 — baseline (run now, before coding)

```bash
python research/scripts/run_e1_routing_eval.py --label baseline_pre_m17a
python research/scripts/run_e4_retrieve_lock_audit.py --label baseline_lock
# optional:
python research/scripts/run_e3_catalog_ablation.py --label baseline_catalog
```

Outputs:

```
research/results/e1_baseline_pre_m17a.json
research/results/e1_baseline_pre_m17a.md
research/results/e4_baseline_lock.json
research/results/e4_baseline_lock.md
```

### G2 — after Phase 1

```bash
python research/scripts/run_e1_routing_eval.py --label post_phase1
python research/scripts/compare_results.py \
  research/results/e1_baseline_pre_m17a.json \
  research/results/e1_post_phase1.json
```

Compare report: `research/results/e1_post_phase1.compare.md`

---

## Snapshot file format

Each JSON includes:

- `label`, `timestamp_utc`, `git_revision` — reproducibility
- `metrics` — top-level numbers for compare script
- `rows` / `details` — per-scenario or per-config breakdown

Markdown mirror is auto-generated for advisor/thesis paste.

---

## Product milestone mapping

| Product | Research gate |
|---------|---------------|
| M1.7a Phase 1 start | **G1** done |
| M1.7a Phase 1 exit | **G2** pass |
| M1.7a Phase 2 (events) | **G2** pass |
| M1.7a Phase 3 (discuss) | **G3** pass (or in parallel if E2 delayed) |
| M1.7 playtest | **G4** |

---

## Results directory

```
research/results/
  e1_baseline_pre_m17a.json
  e1_baseline_pre_m17a.md
  e1_post_phase1.json
  e1_post_phase1.md
  e1_post_phase1.compare.md   # from compare_results.py
```

JSON/CSV are gitignored; commit `.md` snapshots to thesis repo if desired.
