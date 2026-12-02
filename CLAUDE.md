# Thesis research rules

- Work only on branch thesis-research. Never commit to other branches. Never use git add -A or git add . — stage explicit paths.
- FREEZE: app/ and tests/ are read-only. If an experiment truly needs an app/ change, make it additive and default-off (behavior unchanged when the flag is absent), add a test proving default behavior is unchanged, and log it in research/DEVIATIONS.md (file, reason, diff summary).
- Evaluate the REAL product path (fetch_backlog_candidates, rank_backlog_candidates / reader_state, build_evidence_bundle, prompt builders, backlog_postprocess, guards). Do not reimplement product logic in research code.
- Ranker is held constant in evidence experiments: rank once with the product ranker, then all conditions render the same candidate ids in the same order. Ranker on/off is an optional ablation, never part of the E2 conditions.
- No ingest, Goodreads CSV, or photo-date work on this branch.
- New code goes in research/lib/ (modules), research/scripts/ (CLIs), research/tests/ (pytest, LLM mocked), research/scenarios/ (data). EXTEND research/scripts/research_output.py for snapshots; do not create a parallel schema.
- Every experiment CLI takes --label and --seed, writes research/results/{exp}_{label}.json and .md, and records git sha, dirty flag, diff hash, model names, temperature, prompt hashes, timestamp. Refuse to run on a dirty tree unless --allow-dirty is passed (and record it).
- LLM calls go through research/lib/llm_client.py only (cached, logged). Fixed temperature and seeds. Never hardcode API keys; read env vars. Never print or commit secrets.
- Privacy: no real user messages, names, phone numbers, or Telegram IDs in committed files. Real data lives in data/private/ (gitignored) with hashed IDs.
- Statistics: bootstrap 95% CIs (10,000 resamples, fixed seed); paired tests for system comparisons (McNemar for binary, paired bootstrap otherwise). Never tune on the test split.
- Before building, inspect existing code and tell me if names or interfaces differ from what I described.
- Commit after each completed task with a clear message.
