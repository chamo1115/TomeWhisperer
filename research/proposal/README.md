# PKU thesis proposal (English)

Source: `proposal.tex`. Language is **English** (confirmed). Do not machine-translate without author review.

## Compile

From this directory (`research/proposal/`):

```bash
pdflatex -interaction=nonstopmode proposal.tex
pdflatex -interaction=nonstopmode proposal.tex
```

XeLaTeX also works (`xelatex proposal.tex`). No CJK package is required.

`\input{../figures/*.tex}` pulls placeholder tables. Replace those files after experiment snapshots exist; keep the `\input{}` lines.

## Frozen system

Methods describe tag `thesis-freeze-v1` (`a4b590f`), not only the June 2026 Phase 1 report.

## TODOs

Red `\todo{...}` macros in the PDF are unfinished. Domestic (CNKI/Wanfang) citations must be supplied by the author — do not invent them.
