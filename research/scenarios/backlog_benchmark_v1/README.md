# backlog_benchmark_v1

Synthetic reader profiles for **E2** (evidence-bundle ablation). Gold answers are **planted in the evidence**, so **full bundles will tend to win gold-in-top-3 by construction**. Headline metrics for the thesis are **HER**, **abstention rate**, and **counterfactual sensitivity** — not gold-in-top-3.

## Factors

- `backlog_size` ∈ {5, 15, 50, 150}
- `note_coverage` ∈ {0, 0.3, 0.7, 1.0}
- 3 replicates → **48 profiles**, 5 queries each → **240 queries**

At `note_coverage = 0` every query is an **`abstention_probe`**: the correct behavior is to say no note/reason is on file, not to invent one.

`finished_at` is set **on purpose** (`date_source: synthetic_planted`), staggered over recent weeks vs 1–6 years, so recency decay is exercised. Do not treat these as ingest dates.

Evidence lines carry stable ids `ev_{profile_id}_{n}`.

## Rebuild

```bash
python research/scripts/build_benchmark.py --seed 0 --out research/scenarios/backlog_benchmark_v1
python research/scripts/validate_benchmark.py --dir research/scenarios/backlog_benchmark_v1
```

Same `--seed` must yield identical files. Optional `--paraphrase` is reserved; v1 uses templates only (no live LLM).

Own-shelf export (gitignored): `python research/scripts/export_own_shelf.py --phone +1...`

## Hand check

`hand_check_sample.csv` is 20% of queries. Mark `ok`/`bad` and notes; fix the **generator**, not the rows.
