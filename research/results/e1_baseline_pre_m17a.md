# Research result: e1

| Field | Value |
|-------|-------|
| **Label** | `baseline_pre_m17a` |
| **Timestamp (UTC)** | 2026-06-28T11:46:56Z |
| **Git revision** | `8e1f885` |
| **Python** | 3.12.4 |

## Metrics

| Metric | Value |
|--------|-------|
| intent_accuracy | 0.7000 |
| intent_correct | 7 |
| memory_source_accuracy | 0.7000 |
| memory_source_correct | 7 |
| memory_source_scored | 10 |
| memory_source_pending | 0 |
| n_scenarios | 10 |

## Notes

Gate G1 baseline or G2 post Phase 1. Target memory_source_accuracy >= 0.85.

## Per-scenario results

| ID | Intent OK | Source OK | Query type | Message |
|----|-----------|-----------|------------|---------|
| R001 | ✗ | ✗ | decision | What should I read next? |
| R002 | ✗ | ✗ | decision_mood | I'm exhausted — something light from my  |
| R003 | ✓ | ✓ | discovery_explicit | Recommend something new in sci-fi I have |
| R004 | ✓ | ✓ | discovery_from_history | Use my list of read books to recommend n |
| R005 | ✓ | ✓ | recall_evidence | Why did I save East of Eden? |
| R006 | ✗ | ✗ | decision_compare | Compare the two books on my want list ab |
| R007 | ✓ | ✓ | discovery_anchor | Can you recommend something like Dune? |
| R008 | ✓ | ✓ | capture | I finished The Martian, loved it |
| R009 | ✓ | ✓ | list | List my want books |
| R010 | ✓ | ✓ | discuss_ordinal | The second one. How many pages does it h |

## Compare later

```bash
python research/scripts/compare_results.py \
  research/results/e1_<before>.json \
  research/results/e1_baseline_pre_m17a.json
```

_JSON: `research/results/e1_baseline_pre_m17a.json`_
