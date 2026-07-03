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
| **G5** | **Before M1.696 Phase 2.1** | **E7** baseline | `baseline_pre_m696` | Files saved (failures OK — baseline) |
| **G6** | **After M1.696 Phase 2.2** | **E7** routing + resolution | `post_m696_whisper_core` | Intent ≥ **0.90**, resolution ≥ **0.85** on `whisper_gold.json` (Phase 2.1 scenarios) |
| **G7** | **After M1.696 Phase 4.2** | **E7** friend memory | `post_m696_friend_memory` | Friend-rec query accuracy ≥ **0.85** (W010+ scenarios) |

**Hard stops:** Do not start M1.7a Phase 2 until **G2** passes. Do not start **M1.696 Phase 2.1** until **G5** baseline saved. Do not start **M1.696 Phase 2.2** until **G6** core scenarios pass (or document waiver). Do not start **M1.696 Phase 5 / M1.7a Phase 6** until **G7** passes. Do not start M1.7 playtest until **G2 + G3** (M1.7a) **+ G7** (M1.696) — or document waiver with advisor.

**M1.7a gate status (2026-07):** **G1** ✅ · **G2** ✅ (`e1_post_phase1`, 100% on n=10 — expand scenarios before thesis) · **G3** ⬜ waived / E2 script TBD (Phase 3 shipped; re-run before playtest if E2 ready).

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

### G5 — before M1.696 Phase 2.1 (whisper baseline)

Re-run E1 to confirm no routing regression after M1.7a, then save E7 baseline when script exists:

```bash
python research/scripts/run_e1_routing_eval.py --label pre_m696_regression
# When run_e7_whisper_eval.py ships:
python research/scripts/run_e7_whisper_eval.py --label baseline_pre_m696
```

Until **E7 script** ships: Phase 2.1 gate = **`pytest tests/test_book_whispers.py -q`** (Phase 1) + **`pytest -q`** green + E1 regression snapshot above.

Outputs (E7):

```
research/results/e7_baseline_pre_m696.json
research/results/e7_baseline_pre_m696.md
```

Gold set: `research/scenarios/whisper_gold.json`

### G6 — after M1.696 Phase 2.2

```bash
python research/scripts/run_e7_whisper_eval.py --label post_m696_whisper_core
python research/scripts/compare_results.py \
  research/results/e7_baseline_pre_m696.json \
  research/results/e7_post_m696_whisper_core.json
```

Pass: `intent_accuracy` ≥ 0.90 and `resolution_accuracy` ≥ 0.85 on scenarios tagged `phase` ≤ `2.1` (core) plus `2.2` (full set for gate).

Interim (before E7 script): **`tests/test_whisper_share.py`** green covering W001–W004 minimum.

### G7 — after M1.696 Phase 4.2

```bash
python research/scripts/run_e7_whisper_eval.py --label post_m696_friend_memory
```

Pass: friend-rec query scenarios (e.g. W010) ≥ 0.85 accuracy; pytest `tests/test_whisper_memory.py` green.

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
| **M1.696 Phase 1** (data layer) | **pytest** only — no E7 baseline required |
| **M1.696 Phase 2.1** start | **G5** baseline saved |
| **M1.696 Phase 2.2** exit | **G6** pass |
| **M1.696 Phase 4.2** exit | **G7** pass |
| M1.7 playtest | **G4** (+ **G7** recommended) |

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
