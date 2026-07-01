# Research result: e3

| Field | Value |
|-------|-------|
| **Label** | `baseline_catalog` |
| **Timestamp (UTC)** | 2026-06-28T11:49:41Z |
| **Git revision** | `8e1f885` |
| **Python** | 3.12.4 |

## Metrics

| Metric | Value |
|--------|-------|
| n_queries | 4 |
| best_config | dense_only |
| best_hit@1 | 0.0000 |
| best_hit@3 | 0.0000 |
| best_mrr | 0.0000 |
| dense_only_hit@1 | 0.0000 |
| dense_only_hit@3 | 0.0000 |
| dense_only_mrr | 0.0000 |
| hybrid_rrf_hit@1 | 0.0000 |
| hybrid_rrf_hit@3 | 0.0000 |
| hybrid_rrf_mrr | 0.0000 |
| hybrid_rerank_hit@1 | 0.0000 |
| hybrid_rerank_hit@3 | 0.0000 |
| hybrid_rerank_mrr | 0.0000 |

## Notes

Gate G0 optional — catalog fallback tier baseline (RQ5). Run once, then freeze M1.6.

## Config summary

### `dense_only`
- Hit@1: **0.0000**
- Hit@3: **0.0000**
- MRR: **0.0000**

### `hybrid_rrf`
- Hit@1: **0.0000**
- Hit@3: **0.0000**
- MRR: **0.0000**

### `hybrid_rerank`
- Hit@1: **0.0000**
- Hit@3: **0.0000**
- MRR: **0.0000**

## Compare later

```bash
python research/scripts/compare_results.py \
  research/results/e3_<before>.json \
  research/results/e3_baseline_catalog.json
```

_JSON: `research/results/e3_baseline_catalog.json`_
