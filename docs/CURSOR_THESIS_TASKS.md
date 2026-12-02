# Thesis research sprint — Cursor task prompts (v2, joint plan)

Dated from **Wed Dec 2, 2026**. PKU proposal paperwork is due **Dec 23, 17:00**, but your supervisor must approve the written proposal and a defense meeting (3+ experts) must happen first. Plan to send the draft by **~Dec 10**.

**v2 changes (agreed after Cursor reviewed the real repo):** explicit staging in P0; extend the existing `research_output.py` instead of a new snapshot schema; E3 dropped; E2 evaluates the real backlog path with the **same candidate set across all conditions**; synthetic `finished_at` set on purpose; E1 shrunk but kept independent (second annotator, κ, LLM-router baseline); E5 cut to a minimum that still tests bundle vs full context; compute timing gate added; proposal describes the **frozen** system.

## How to use this file

1. Open the TomeWhisperer repo in Cursor, **Agent mode**.
2. Use **one new chat per prompt**. Paste the text inside the `text` block.
3. Each prompt tells Cursor to **inspect the real code first** and report differences. Names below come from your docs and Cursor's repo review.
4. Steps marked **[YOU]** are human work (labeling, approvals, supervisor questions).
5. Read every diff. Run the "Done when" check before moving on.
6. Never allow `git reset --hard`, `git clean`, `git add -A`, or force-push on this project.

## Minimum defensible package (protect this first)

- Frozen commit with **clean** final snapshots (`git_dirty=false`)
- **One clean E2 table** with CIs and a human-validated judge (κ)
- An **honest E1** on a frozen held-out test split with independent labels
- PKU-structured methods, expected results, limitations, and writing plan

Everything else (E5, E4 live, counterfactual, taxonomy) is a bonus.

## Agreed scope: what we are **not** doing

- `git add -A`
- A second, parallel snapshot schema (extend `research_output.py`)
- Fixing or keeping E3
- Ingest dates or Goodreads CSV work on the research branch (product only, later)
- Measuring the ranker inside the E2 conditions (candidate set is held constant)
- Waiting on ingest dates for the thesis freeze

## Target schedule

| Prompt | What | Target |
|---|---|---|
| P0 | Gitignore, explicit stage list, commit, backup, tag freeze, create research branch | **Dec 2** |
| P1 | Guardrail rules + research runbook | Dec 2 |
| P2 | Extend `research_output.py` + cached LLM client | Dec 3 |
| P11 | Record the E3 decision (10 min) | Dec 3 |
| P13 | Proposal scaffold (writing starts now, in parallel) | Dec 3 |
| P3 | Benchmark generator (profiles, planted gold, staggered dates) | Dec 3–5 |
| P6 | E1 rebuild at reduced n (labeling in parallel) | Dec 3–9 |
| P4 | E2 runner + **dry run with timing report** | Dec 5–7 |
| E2 runs | Staged, overnight with `--resume` | Dec 7–9 |
| P5 | Claim extraction, judge, human validation tooling | Dec 6–9 |
| P10 | Error taxonomy (light) | Dec 9 |
| **Dec 10** | **Draft proposal to supervisor** | |
| P9 | Counterfactual faithfulness (bonus, cheap) | Dec 10–12 |
| P8 | E4 live hallucination audit (bonus) | Dec 12–13 |
| P7 | E5 minimal scaling (bonus; **only if P4 timing allows**) | Dec 13–15 |
| P12 | Tables and figures from whatever snapshots exist | Dec 14–16 |
| Defense | Slides and rehearsal (not Cursor) | Dec 14–21, date set by your institute |
| P14 | Reproducibility check and handoff | Dec 19–20 |
| Dec 22–23 | Sign and print the Review Form; deliver before 17:00 Dec 23 | |

**If behind, shrink in this order:** P7 (E5) → P8 (E4) → P10 → P9. **Never cut** P3–P6, or E1 κ, or E2 scoring.

**[YOU] this week:** ask your supervisor for the defense date, the three experts, the required language and length of the written proposal, and whether human raters or user-log data need approval. Verify your research direction in the portal. Start E1 labeling by Dec 5, not Dec 15.

---

## P0 — Save everything, then create the research branch

**Goal:** Preserve all current TomeWhisperer work, tag one frozen system version, and move research to its own branch.
**Thesis link:** Every thesis number must trace to one frozen system (called B4). The freeze must include the reader-state ranker, cards, routing, Will I like, and guards you currently have uncommitted.
**You:** approve the exact file list before any commit.

```text
You are helping me save my work and create a research branch. Follow these steps in order. Show me the output of every command. Where it says WAIT, stop and ask me.

HARD RULES: do NOT run git add -A, git add ., git reset --hard, git clean, git checkout -- ., git stash drop, or git push --force. Stage files explicitly by path. If unsure, ask.

Step 1 — Inspect (read-only):
  git status
  git branch --show-current
  git remote -v
  git log --oneline -5
  git stash list
Summarize: current branch, tracking remote, number of modified and untracked files.

Step 2 — Update .gitignore FIRST (show me the diff before committing it). Ensure it ignores:
  .env
  data/*.db
  data/uploads*
  data/photo_ingest_eval_*.json
  data/shelf_*.jsonl
  data/private/
  *.mov
  *.mp4
  tomewhisperer/   (virtualenv)
  __pycache__/
  *.sqlite
  research/cache/
  research/results/*.json
  research/results/*.csv
Do not delete any files. Only edit .gitignore.

Step 3 — Classify every modified and untracked file into three lists and show them:
  A) PRODUCT to commit: app/, tests/, scripts/, docs/, research/ markdown and scripts, requirements, configs.
  B) IGNORE (large, private, or generated): videos, DBs, uploads, eval JSON dumps, caches, anything matching secrets/tokens/keys.
  C) UNCLEAR: anything else. Ask me about each.
Also flag any file larger than 5 MB and any file whose content matches TELEGRAM_BOT_TOKEN, API key patterns, or phone numbers/emails.
WAIT for my approval of lists A, B, C.

Step 4 — Backup outside the repo:
  mkdir -p ~/tomewhisperer_backups
  cp data/tomewhisperer.db ~/tomewhisperer_backups/tomewhisperer_$(date +%Y%m%d).db   (if the file exists)
  git bundle create ~/tomewhisperer_backups/tw_$(date +%Y%m%d).bundle --all
Report sizes. Do not put these in the repo.

Step 5 — Tests (report only, fix nothing):
  pytest -q
Report pass/fail counts and list failing tests. WAIT for me to say whether to commit anyway.

Step 6 — Stage explicitly:
  git add .gitignore
  git add <each path from list A>  (explicit paths or directories I approved; never -A or .)
  git status --short
  git diff --cached --stat
Show me the exact staged list. WAIT for my OK. Only then:
  git commit -m "chore: snapshot product state before thesis research freeze"
(Stay on the CURRENT branch; do not merge anything.)

Step 7 — Push (normal push only, if a remote exists):
  git push -u origin <current-branch>

Step 8 — Tag the frozen system:
  git tag -a thesis-freeze-v1 -m "Frozen TomeWhisperer system used for all thesis evaluations"
  git push origin thesis-freeze-v1   (if remote exists)

Step 9 — Create the research branch from the tag:
  git switch -c thesis-research
  git push -u origin thesis-research   (if remote exists)

Step 10 — Record the freeze:
  Create research/FREEZE.md: tag name, commit hash, date, original branch name, python version, and the first 50 lines of pip freeze.
  git add research/FREEZE.md
  git commit -m "docs(research): record thesis freeze commit"

Finish by printing: current branch (must be thesis-research), the tag's commit hash, and git status (must be clean apart from ignored files).
```

**Done when:** you're on `thesis-research`, `git status` is clean, `thesis-freeze-v1` exists, and `~/tomewhisperer_backups/` has the DB copy and git bundle. Keep ingest and CSV work on your product branch later, not here.

---

## P1 — Guardrail rules and runbook

**Goal:** Persistent rules so every later prompt respects the freeze, reproducibility, and privacy.
**Thesis link:** Protects validity (frozen B4), reproducibility, and your users' privacy.

```text
We are on branch thesis-research. Create the following files. Do not change anything under app/ or tests/.

1) .cursor/rules/thesis-research.mdc with this frontmatter:
---
description: Thesis research guardrails for TomeWhisperer
alwaysApply: true
---
and these rules:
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

2) Append the same rules (plain text) to CLAUDE.md in the repo root (create it if missing) under "Thesis research rules".

3) research/DEVIATIONS.md with a header explaining its purpose and an empty table (Date | File | Reason | Default behavior unchanged? | Test).

4) research/RUNBOOK.md: a checklist table of prompts P0–P14 with columns Status | Date | Commit | Notes. Mark P0 done and P11 as "E3 dropped".

5) Confirm .gitignore still contains: data/private/, research/cache/, research/results/*.json, research/results/*.csv, research/scenarios/**/private/. Add anything missing.

Commit: "docs(research): add guardrails, runbook, deviations log". Show git status.
```

**Done when:** Cursor shows the rule under Settings → Rules, and `git status` is clean.

---

## P2 — Extend snapshots and add the LLM client

**Goal:** Make every result reproducible and every LLM call cached, logged, and swappable between a local and an API model.
**Thesis link:** Fixes the `8e1f885` problem (different results at the same recorded revision) and enables a separate judge model.

```text
Inspect research/scripts/research_output.py (envelope, write_artifacts) and research/scripts/compare_results.py. Report the current snapshot schema first. We EXTEND it; no new snapshot module.

Build:
1) Edit research/scripts/research_output.py (backward compatible; old snapshots must still load):
   - Add to the envelope: git_sha, git_dirty (bool), git_diff_sha256 (hash of git diff HEAD; empty when clean), branch, freeze_commit (parsed from research/FREEZE.md), model names, temperature, seed, prompt_sha256 list.
   - Add require_clean_tree(allow_dirty: bool): exits with a clear message when dirty and not allowed; records allow_dirty in the snapshot.
2) Update compare_results.py to also print git_dirty and sha for both snapshots.
3) research/lib/__init__.py and research/lib/llm_client.py:
   - Providers: "ollama" (default, base URL from env OLLAMA_HOST) and "api" (provider/model/key via env; support Anthropic and an OpenAI-compatible endpoint; no keys in code).
   - chat(messages, model, temperature=0.0, seed=0, max_tokens=..., response_format=None) -> {text, prompt_tokens, completion_tokens, latency_s, cached}
   - Disk cache in research/cache/ keyed by sha256(provider, model, messages, temperature, seed, max_tokens); cache hits flagged; --no-cache option.
   - Retries with backoff, per-call timeout, JSONL call log at research/cache/calls.jsonl (no secrets).
   - A cost/tokens/wall-time summary helper.
4) research/tests/test_research_output.py and research/tests/test_llm_client.py using mocked HTTP only. Test: dirty flag and diff hash appear, old snapshots still load, cache hit avoids a second call, different seeds give different cache keys.

Run pytest research/tests -q. Commit: "feat(research): reproducible snapshots and cached LLM client".
```

**Done when:** a dry-run snapshot shows `git_dirty` and `git_diff_sha256`, and old snapshots still compare.

---

## P11 — Record the E3 decision (10 minutes)

**Goal:** Document why E3 is dropped so the thesis can state the scope honestly instead of hiding it.
**Thesis link:** RQ5 (catalog fallback) is secondary. The saved result is all zeros because the metric scores the query anchor, which the pipeline excludes by design.

```text
Do NOT change any code. Write research/E3_DECISION.md covering:
1) What the saved E3 snapshot measured (Hit@1/Hit@3/MRR with the query anchor as gold) and why that metric cannot be non-zero for "like X" queries when X is excluded from results (cite the script lines).
2) The decision: E3 is dropped from the thesis evaluation; the catalog fallback is described qualitatively and the retrieve-lock invariant is covered by E4. State this as a scoped limitation.
3) A one-paragraph note on what a valid future metric would use (relevance sets from held-out reads, author/series/genre agreement).
Also update research/README.md and RESEARCH_GATES.md status tables to mark E3 as "dropped (see E3_DECISION.md)". Commit: "docs(research): record E3 decision".
```

---

## P13 — Proposal scaffold (writing starts now)

**Goal:** Start the written proposal in PKU's required structure so most of it is done before experiments finish.
**Thesis link:** The PKU email requires: source of topic, significance, status at home and abroad, main content, methods, expected results, writing plan.

```text
Open research/Progress_Report_June2026.tex. Create research/proposal/proposal.tex restructured to PKU's required proposal sections:
  1. Source of the research topic
  2. Significance
  3. Status of research at home and abroad (subsections: international, domestic)
  4. Main research content (research questions, hypotheses, contributions)
  5. Research methods (architecture, benchmark, metrics, baselines, experiments)
  6. Expected results (pilot placeholders using \input{} of files in research/figures/)
  7. Thesis writing plan (chapter outline and dated schedule)

Rules:
  - Reuse existing text where it fits; mark every unfinished paragraph with a visible \todo{...} macro.
  - DO NOT invent citations. Keep existing references. In the domestic-literature subsection add only: % TODO: add Chinese-language references (CNKI/Wanfang) — author to supply.
  - Update formative-study numbers to 18 discovery interviews and about 32 demo-video responses, and remove the n≈11 / n≈17 inconsistency (flag where you changed it).
  - Replace "users often need help choosing among saved candidates" with wording the interviews support: many users enjoy browsing; the stronger signal is recovering why items were saved, so decision support and evidence-grounded recall rest on the same personal evidence. Flag this change.
  - IMPORTANT: describe the FROZEN system (tag thesis-freeze-v1), not only June's Phase 1. The method section must cover: query routing (infer_recommend_mode, threshold tau=3), evidence bundles, the reader-state ranker and DecisionProfile, post-generation guards, retrieve-lock on the catalog path. Inspect app/ to describe them accurately and list anything you are unsure about as \todo.
  - Add a limitations paragraph: single domain, small local model, synthetic benchmark validity (gold-in-top-3 for full bundles is partly by construction, so headline metrics are HER, abstention, and counterfactual sensitivity), small user sample, catalog fallback out of scope.
  - research/proposal/README.md with compile instructions.
Commit: "docs(proposal): PKU-structured proposal scaffold". Then list all \todo items.
```

**[YOU]:** ask your supervisor whether the proposal is in Chinese or English. Cursor structures it, but don't let it translate unreviewed.

---

## P3 — Benchmark generator

**Goal:** Build controlled synthetic reader profiles where the right answer is known because it's planted in the evidence.
**Thesis link:** Your reusable benchmark (contribution C4). Enables RQ2 and RQ3 by varying backlog size and note coverage.

```text
Build a synthetic benchmark generator. First inspect: research/scenarios/backlog_decision_gold.json (current schema), app/memory_retrieve.py (BacklogCandidate, fetch_backlog_candidates, build_evidence_bundle), app/reader_state.py (what fields the snapshot and ranker read: finished_at, ratings, page_count, structural_complexity, etc.), and which enrichment fields exist in books_ol. Report what exists, then build.

Output: research/scenarios/backlog_benchmark_v1/ with schema.json, profiles.jsonl, queries.jsonl, README.md.

Design:
- Profile = read list (title, author, rating, read_note, finished_at) + want list (title, author, want_note, optional friend_evidence, catalog fields) + factors {backlog_size, note_coverage, friend_evidence_rate, seed}.
- Factors: backlog_size in {5, 15, 50, 150}; note_coverage in {0, 0.3, 0.7, 1.0}; 3 seeds each -> 48 profiles. Books are real titles sampled deterministically from the enriched catalog.
- DATES ON PURPOSE: set finished_at explicitly, staggered over several years (for example 1-6 years back with a few recent finishes) so recency decay is exercised and not "everything finished today". Mark date_source as synthetic_planted. Do not rely on ingest-date logic.
- Every evidence statement (note, friend rec, hook, catalog fact) gets a stable id ev_{profile_id}_{n}. The rendered evidence must carry these ids so scorers can match claims.
- Query types per profile: next_plain, mood_light, mood_short, compare_two, recall_why_saved.
- PLANTED SIGNAL: for mood/compare queries pick 1-2 gold candidates whose evidence satisfies the constraint (for example a note like "quick read" for "light"). Add decoys that match on genre but lack supporting evidence or carry contradictory evidence ("dense, took me months"). Store gold_candidates, gold_evidence_ids, and the constraint.
- Sparsity rule: gold candidates keep decisive evidence when note_coverage >= 0.3. At coverage 0 there is no decisive evidence, so those queries are labeled abstention_probe (correct behavior: say no note is on file, do not invent a reason).
- Notes come from templates, optionally paraphrased through research/lib/llm_client.py (cached, seeded).
- Deterministic: same --seed gives identical output. CLI: research/scripts/build_benchmark.py --seed 0 --out research/scenarios/backlog_benchmark_v1.
- research/scripts/validate_benchmark.py: every gold evidence id exists, gold not leaked into decoys, factor counts, distribution tables; writes hand_check_sample.csv (20% of queries with ok/bad and notes columns).
- README must state: full bundles will tend to win gold-in-top-3 by construction; the headline metrics are HER, abstention rate, and counterfactual sensitivity.
- OPTIONAL external-validity profile: research/scripts/export_own_shelf.py exports the thesis author's own read/want lists with notes into data/private/ (gitignored) in the same schema. Not committed.
- Tests in research/tests/test_benchmark.py (no real LLM).

Do not touch app/. Commit: "feat(research): synthetic backlog benchmark v1".
```

**[YOU]:** hand-check the 20% sample (~30 minutes). Fix the generator, not the data. **Done when:** the validator passes and at least 90% of checked cases look sound.

---

## P6 — E1 rebuild (routing), reduced scale

**Goal:** Replace the n=10 pilot with a held-out, independently labeled routing evaluation and real baselines.
**Thesis link:** RQ1/RQ4. The current E1 is circular: you wrote the gold, the router is regex, and the old baseline structurally can't predict "personal_backlog."

```text
Rebuild E1 at reduced, realistic scale (about 60-80 items). Inspect first: research/scripts/run_e1_routing_eval.py, research/scenarios/routing_gold.json (schema), the SQLite interactions table, routing entry points (infer_actions_from_message, infer_recommend_mode in app/memory_retrieve.py, the intake node), and the legacy planner prompts (PLAN_SYSTEM, INTENT_SYSTEM in app/prompts.py). Report what you found.

Steps:
1) research/scripts/export_interactions.py: read user-authored messages from the interactions table; drop duplicates and commands; hash user ids (salted, salt from env); scrub phone numbers, emails, and obvious personal names; write to data/private/e1_raw.csv (gitignored). Print counts. Never commit it.
2) research/scripts/build_e1_pool.py: stratified sample of about 60-80 items across decision, mood, compare, recall, explicit discovery, anchored discovery, history discovery, capture, list, discuss-ordinal. Include synthetic LLM paraphrases (flagged synthetic=1, cached) to fill thin classes. Every item carries state context needed for routing: want_count, has_last_rec, pending flags. Extend routing_gold schema backward compatibly; keep the original 10 items.
3) research/scripts/make_label_sheets.py: annotator A sheet covers ALL items; annotator B sheet covers a random subset of about 40 (the overlap used for kappa). Shuffled order, blank columns for expected_source and expected_actions. Write research/scenarios/E1_LABELING_GUIDE.md (definitions of personal_backlog, memory_discuss, catalog_discovery, read_history_profile, non_rec; examples; tie-break rules).
4) research/scripts/adjudicate_labels.py: merge labels, compute Cohen's kappa on the overlap for source and for actions, list disagreements for resolution, write research/scenarios/routing_gold_v2.json. The committed file includes only messages authored by the thesis author plus synthetic paraphrases; other users' text stays in data/private/. Record this rule in the README.
5) Frozen split: dev/test by sha256(id), 30/70. Write research/scenarios/e1_test_split.sha256. Test items are never used to tune routers or prompts.
6) research/scripts/run_e1_v2.py with systems:
   S0 catalog-default,
   S1 rule router (current infer_actions_from_message),
   S2 proposed router (S1 + infer_recommend_mode, tau=3),
   S3 zero-shot LLM planner using the legacy planner prompt, temperature 0, through llm_client (REQUIRED, cheap, answers "why not just an LLM router"),
   S4 embedding kNN trained on dev only (OPTIONAL; implement last if time).
   Metrics on TEST only: source accuracy, intent-action accuracy, per-class F1, confusion matrix, critical-error rate (decision -> catalog), bootstrap 95% CIs, McNemar vs S1 and vs S0. Save an error list for P10.
7) research/tests/test_e1_v2.py with fixtures. Do not modify app/. Commit in small steps.
```

**[YOU]:** label sheet A yourself (about one evening). Ask a friend or classmate to label sheet B (~40 items, ~30 minutes). Do not skip B. Independent labels are the reason for the rebuild.

---

## P4 — E2 runner (evidence bundle ablation) with a timing gate

**Goal:** Run identical backlog decision queries under different evidence conditions and log everything for scoring.
**Thesis link:** RQ2/H2, the main missing thesis experiment.

```text
Build the E2 runner on the REAL product path. Inspect first: app/memory_retrieve.py (BacklogCandidate, fetch_backlog_candidates, build_evidence_bundle), app/reader_state.py and the rank_backlog_candidates function, app/llm.py (_build_backlog_user_prompt and the backlog recommend call), app/prompts.py (BACKLOG_RECOMMEND_SYSTEM / get_backlog_recommend_system), app/backlog_postprocess.py, and the guards in app/observability.py. Report how the real backlog path assembles its prompt and which pieces can be called without app edits. If an app edit is unavoidable, follow the DEVIATIONS rule.

Key design rule: RANK ONCE. Use the real product ranker on each synthetic profile to produce the top-k candidate set. All conditions render the SAME candidate ids in the SAME order; only the evidence rendering differs. This keeps ranker effects out of the evidence comparison.

Build:
- research/lib/profile_store.py: load a synthetic profile into a temporary SQLite Store (temp file) so the product functions run unmodified on it; never touch the real DB.
- research/lib/conditions.py: render_candidates(profile, query, condition, candidate_ids). Conditions:
    C0 titles_only: title + author.
    C1 titles_plus_notes: + raw want_note.
    C2 full_bundle: the product's evidence_lines (hooks, friend evidence, blurb) with evidence ids.
    C3 full_bundle_guarded (optional): C2 + the product's post-generation guards if callable without side effects; skip and say why if not feasible.
  Optional flag --ranker off for a ranker on/off ablation; off the critical path and not part of C0-C2.
- research/lib/output_parse.py: parse up to 3 picked titles by fuzzy match against the candidate pool; mark titles outside the pool as hallucinated.
- research/scripts/run_e2.py: --benchmark research/scenarios/backlog_benchmark_v1 --conditions C0,C1,C2 --runs N --model qwen2.5:14b --label ... --seed 0 --limit N --sizes ... --resume. Writes per-run JSONL (profile_id, query_id, condition, run, candidate ids, prompt hash, raw response, parsed picks, hallucinated titles, prompt_tokens, completion_tokens, wall_time_s) plus a snapshot through research_output.py with gold_in_top3 per condition, title-hallucination rate, mean tokens, mean wall time, split by backlog_size and note_coverage. ECA/HER come from P5.
- GENERATION AND JUDGING ARE SEPARATE STEPS. run_e2.py only generates.

DRY RUN (required before any full run): run --limit 2 and then report:
  (a) one full rendered prompt per condition so I can review them,
  (b) prompt tokens per condition and backlog size,
  (c) median and p95 wall time per call,
  (d) projected total hours for the full grid (48 profiles x queries x conditions x 3 runs) AND for the staged plan below.
STOP after the report and wait for me.

Staged plan to propose: Stage A = about 24 profiles (backlog sizes 15 and 50, all coverage levels) x all queries x C0-C2 x 1 run; Stage B = add repeats (runs 2-3) on a subset; Stage C = remaining sizes only if time remains. Recommend running under "caffeinate -i" so the Mac does not sleep, with --resume for overnight use.
Tests (mocked LLM): conditions render differently; same candidate ids across conditions; gold ids appear in C2 only when present. Commit: "feat(research): E2 evidence-condition runner".
```

**[YOU]:** review the printed prompts. If C0 and C1 aren't clearly different, or the timing projection exceeds your overnight budget, tell Cursor before launching Stage A. Send me the timing report and I'll help you pick the stages.

---

## P5 — Grounding scorer, judge, and human validation

**Goal:** Turn "grounded" and "hallucinated" into defensible numbers: ECA, HER, abstention.
**Thesis link:** RQ2 and your metric definitions. A judge not validated against humans can be dismissed by the committee.

```text
Build the grounding scorer. Use research/lib/llm_client.py. The judge model must differ from the generator: read JUDGE_MODEL / JUDGE_PROVIDER from env and assert they differ from the generator model recorded in the run.

1) research/lib/claims.py: extract_claims(reply_text) -> list of atomic claims {text, type} with type in {personal, catalog, generic}. Personal = about the user's reading history, notes, friends, or intentions. Strict JSON output.
2) research/lib/judge.py: judge_claim(claim, evidence_lines) -> {label: supported|unsupported|not_applicable, cited_evidence_ids, rationale}. Supported means entailed by at least one supplied evidence line. Only personal claims are judged.
3) research/lib/gold_match.py: a deterministic fallback scorer (token and entity overlap against evidence lines plus evidence-id citations). Report both judge-based and fallback metrics.
4) research/scripts/score_e2.py (reads run_e2 JSONL; this is a separate step from generation) computing per condition and per factor level:
   ECA = supported personal claims / all personal claims,
   HER = fraction of replies with at least one unsupported personal claim,
   abstention rate on abstention_probe queries (reply says no note/reason is on file instead of inventing one),
   fabricated-reason rate on those probes,
   gold-in-top3 (from run_e2).
   Bootstrap 95% CIs and paired comparisons between conditions (paired bootstrap). Snapshot via research_output.py. Cache all judge calls.
5) Human validation tooling:
   - research/scripts/make_claim_label_sheet.py: sample about 100 claims stratified by condition (personal and non-personal), write claim_labels.csv with blank human_label (supported/unsupported/not_applicable) and the evidence shown. Also write a 30-40 claim subset for a second rater.
   - research/scripts/judge_agreement.py: Cohen's kappa and confusion matrix between human and judge; between the two humans on the subset.
6) research/tests/ with mocked judge outputs.
Verify wiring on the --limit 2 output from P4. Commit in steps.
```

**[YOU]:** label ~100 claims (~1 hour) and have a second person label 30–40. Report κ in the proposal. If κ is low, tighten the judge prompt and re-sample.

---

## P10 — Error taxonomy from real failures (light)

**Goal:** Turn documented failures into an empirical taxonomy.
**Thesis link:** Supports your failure-mode table (source error, evidence hallucination, title hallucination, over-broad context) with in-the-wild cases, including the R005 regression.

```text
Read tests/REGRESSION_CASES.md (TW-REG-*), tests/POST_PLAYTEST_REGRESSION.md, and research/results/e1_*.md. Build research/scripts/build_error_taxonomy.py that:
- extracts each regression case id, short description, and failing behavior;
- writes research/results/error_taxonomy_raw.csv with columns id, description, source_doc, category (blank), severity (blank), notes (blank);
- proposes a default category by keyword rules among source_error, evidence_hallucination, title_hallucination, compound_action_overtrigger, other (mark clearly as proposed).
Do not fabricate cases. After I fill the category column, a --summarize mode prints a counts table and writes research/figures/error_taxonomy.tex. Commit.
```

**[YOU]:** review categories (~45 minutes). Keep the R005 `[discuss, add_want]` case as a worked example.

---

## P9 — Counterfactual faithfulness (bonus, cheap, strong for RQ2)

**Goal:** Show explanations depend on the evidence, not on fluent guessing.
**Thesis link:** One of your three headline metrics (with HER and abstention), since gold-in-top-3 is partly by construction.

```text
Build research/scripts/run_counterfactual.py on the benchmark with condition C2 (and C0 as a contrast).

HOLD THE CANDIDATE SET FIXED: use the candidate ids from the original ranking; apply edits to the rendered evidence only, after ranking, so the ranker's use of notes does not confound the result.

For about 30 profile-query pairs with decisive gold evidence create edits:
  delete_decisive: remove the decisive evidence line.
  swap_decisive: replace it with opposite evidence (for example "quick read" -> "dense, took months").
  control_irrelevant: remove a non-decisive evidence line.
Run original and edited versions (3 runs each, seeded). Metrics per edit type:
  pick_change_rate (top-1 changes),
  stale_citation_rate (reply still cites removed or swapped evidence; use the P5 judge and gold_match),
  abstention_after_delete (reply admits missing evidence),
  evidence_sensitivity = pick_change_rate(decisive edits) - pick_change_rate(control).
Bootstrap CIs. Snapshot + markdown. Mocked-LLM tests. Commit.
```

---

## P8 — E4 live title-hallucination audit (bonus)

**Goal:** Replace the "12 tests passed → 0.0" proxy with a measured title-hallucination rate, locked vs unlocked.
**Thesis link:** The HTIR metric and the retrieve-then-lock design claim. Run only after E2 is scored.

```text
Inspect research/scripts/run_e4_retrieve_lock_audit.py, app/nodes/retrieve.py, and the rerank_locked path in app/nodes/recommend.py and app/llm.py (explain_recommendations). Report how locked and free generation work.

Build research/scripts/run_e4_live.py:
- 20 discovery queries in research/scenarios/e4_discovery_queries.json (mix explicit, anchored, history-based; no real user text).
- Locked variant: real retrieve+rerank, then explain the locked picks (the product path).
- Unlocked variant (research-only, implemented in research code, not app/): same query and the same candidate pool as context, but the model may name any titles.
- Parse recommended titles. HTIR = recommended titles not in the retrieved pool / all recommended titles. Also report "not in catalog at all" separately.
- 3 runs each, seeded, through llm_client; bootstrap CIs; per-query error list; snapshot with a table of violating titles.
Mocked-LLM tests. Commit: "feat(research): E4 live HTIR audit".
```

---

## P7 — E5 two-layer vs full context (bonus; start only after P4 timing is known)

**Goal:** Test whether bundles hold up against full-context prompting as backlogs grow.
**Thesis link:** RQ3/H3 is bundle vs full context, not titles-only vs bundle. This is the first item to shrink if E2 slips.

```text
Extend the E2 runner into E5. Reuse research/lib/conditions.py, profile_store.py, and score_e2.py. Do not duplicate scoring.

MINIMUM: arms B1 (full_context: serialize the entire backlog with all notes), B3 (titles_only, same as C0), and B4 (proposed, same as C2) at backlog size 50, model qwen2.5:14b only.
IF CHEAP (based on the P4 timing report): also size 150, and B2 (vector memory: embed titles+notes with the repo's existing embedder, retrieve top-10, then choose).
STRETCH ONLY: one stronger API model; ask me about cost before any API call and show an estimate.
Candidate-set rule: B4 uses the ranked top-k; B1 sees the full list (that difference is the point of the comparison); B3 and B4 use the same ranked set.
research/scripts/run_e5.py --sizes 50 --arms B1,B3,B4 --runs N --label ... --resume. Output JSONL compatible with score_e2.py, plus a snapshot with accuracy/ECA/HER and tokens/latency by arm and size.
Dry run first with --limit 2 and report prompt tokens per arm and projected wall time. WAIT for me before the full run. Commit: "feat(research): E5 minimal scaling arms".
```

---

## P12 — Tables and figures

**Goal:** Generate thesis tables and figures from snapshots so nothing is copy-pasted by hand.
**Thesis link:** Your figure list: architecture, E1 confusion matrix, E2 ECA/HER bars, counterfactual, E5 (if run), E4 (if run), error taxonomy.

```text
Build research/scripts/make_thesis_figures.py reading snapshots in research/results/ and writing to research/figures/:
- e1_table.tex and e1_confusion.pdf/png (test split; S0-S3 and S4 if present; critical-error rate highlighted),
- e2_eca_her.pdf/png and e2_table.tex (conditions with 95% CIs; split by note coverage; abstention rate shown),
- counterfactual.pdf/png (if the snapshot exists),
- e5_scaling.pdf/png and e4_htir.pdf/png (if snapshots exist),
- error_taxonomy.tex (from P10).
matplotlib only, readable in grayscale, labeled axes, only snapshot data. Each output records its source snapshot label in a comment or caption. Skip missing snapshots with a clear message. Point the \input{} placeholders in research/proposal/proposal.tex at these files. Commit.
```

---

## P14 — Reproducibility check and handoff

**Goal:** Anyone (your supervisor, or you in six months) can regenerate the numbers.
**Thesis link:** The reproducibility and LLM-variability limitations in your report.

```text
1) Write research/scripts/run_all.sh running in order: validate_benchmark, run_e1_v2, run_e2, score_e2, run_counterfactual, run_e4_live, run_e5 (flag slow ones), make_thesis_figures, each with fixed seeds and labels like final_YYYYMMDD. Add --dry-run and --skip-api modes.
2) Update research/README.md: pipeline overview, environment variable names only, model versions, how to regenerate, which data is private.
3) Write research/results/INDEX.md listing every final snapshot (label, experiment, git sha, dirty flag). Verify none has git_dirty=true and flag any that do.
4) Verify git diff thesis-freeze-v1..HEAD -- app/ tests/ is empty except for logged entries in research/DEVIATIONS.md. Print the summary.
5) Run pytest research/tests -q and pytest -q and report.
Commit: "chore(research): reproducibility pass". Then print git log --oneline since thesis-freeze-v1.
```

**Done when:** `app/` is unchanged since the freeze (or each change is logged) and every final snapshot is clean.

---

## If Cursor goes off the rails

- **Edits `app/` unprompted:** stop it, run `git diff -- app/ tests/`, and revert only after confirming the change isn't wanted. Remind it of the freeze rule.
- **Wants to "fix" an old snapshot:** don't. Old snapshots stay as history. New results get new labels.
- **Tries to commit real user messages or videos:** stop. Check `data/private/` and media are gitignored and review `git diff --cached` before every commit.
- **A prompt is too big for one session:** run its numbered steps one at a time and commit after each.
- **Compute is slower than projected:** shrink stages (fewer profiles, then fewer runs), never skip the judge validation.
