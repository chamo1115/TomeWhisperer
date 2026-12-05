# Proposal fill-ins (author)

Extracted against the **June/July 2026 progress report** you gave your professor
(`From Recommendation to Decision Support: Evidence-Grounded LLM Agents for User-Owned Candidate Sets`, 8 pages, advisor line blank).

P13 is a **PKU proposal scaffold** (`research/proposal/proposal.tex`), not a replacement of that report. Content was reused from the repo TeX plus the freeze. You fill the rows below; do not ask Cursor to invent them.

## Must fill before supervisor draft (~10 Dec)

| Item | In July report | In scaffold now | You supply |
|------|----------------|-----------------|------------|
| Advisor name | blank | `\todo{advisor name}` | |
| Defense date | “Defense period” only | `\todo{not yet set}` | |
| Proposal length / institute template | not in report | not in scaffold | PKU form / page limit if any |
| Domestic (CNKI/Wanfang) papers | none | empty subsection + TODO | 4–8 Chinese refs |
| Formative n | **n≈17** (taxonomy) and **n≈11** (risks) — inconsistent | **18 interviews + ~32 demo-video responses** (joint-plan override, flagged) | Confirm against your notes |
| “Overchoice” vs why-saved | “users often need help choosing among saved candidates and recalling why items were saved” | browsing OK; stronger signal is **why saved** (flagged change) | Keep or revert after you re-read interviews |
| E1/E2/E4 numbers | pilot E1 10/10; E4 engineering only | placeholder tables `\todo{fill}` | After P3–P6 runs |

## Optional / later (full thesis, not P13)

| Item | Notes |
|------|--------|
| E6 user study n=20–30 | In July remaining-work table; **not** a proposal experiment |
| E3 catalog Hit@k | In July as secondary RQ5; **dropped** for proposal (see `research/E3_DECISION.md`); on hold for a better judge |
| E5 full B1/B2 vs B4 | July: core remaining; proposal: **bonus** if timing allows |
| 3 human raters (August 2026 plan) | Replaced by 2 raters on smaller sheets (E1 κ, E2 claims) |
| July–Nov 2026 month plan | Superseded by Dec 2026 proposal dates |

## Differences: July PDF vs current `proposal.tex` (not “missing,” just not 1:1)

| July PDF (what professor already saw) | Scaffold |
|---------------------------------------|----------|
| Title: *From Recommendation to Decision Support: …* | Title kept from repo TeX: *Evidence-Grounded Dual-Memory Routing …* |
| C3 = evidence bundles as the retrieve↔LLM interface | C3 = evaluation protocol (from repo TeX table) |
| C4 includes user preference | C4 empirical on freeze; preference deferred with E6 |
| Extra failure mode: over-broad context | Not in scaffold table |
| LoCoMo = Maharana et al., ACL 2024 | Repo TeX used a 2026 memory survey bibitem instead |
| RQ5 / E3 still “report briefly” | RQ5 dropped as empirical table |
| System as of June (Phase 1 router) | Methods describe **thesis-freeze-v1** (ranker, DecisionProfile, guards, lock) |

If you want the proposal **title and C3** to match the PDF the professor already has, say so and we can align those two strings only.

## P13 close checklist

- [x] Seven PKU sections
- [x] English
- [x] Existing refs only (no invented papers)
- [x] Unfinished bits marked `\todo{}`
- [x] Compile README (no pdflatex on this Mac — use Overleaf)
- [ ] Your fill-ins in the first table
- [ ] Compile PDF and skim red TODOs
