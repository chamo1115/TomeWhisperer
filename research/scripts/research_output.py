"""Write research experiment artifacts (JSON + Markdown) for later comparison."""

from __future__ import annotations

import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RESULTS_DIR = Path(__file__).resolve().parents[1] / "results"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def git_revision(root: Path) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0:
            return proc.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def envelope(
    experiment: str,
    label: str,
    metrics: dict[str, Any],
    *,
    rows: list[dict] | None = None,
    details: Any = None,
    notes: str = "",
    root: Path | None = None,
) -> dict[str, Any]:
    root = root or Path(__file__).resolve().parents[2]
    return {
        "schema_version": 1,
        "experiment": experiment,
        "label": label,
        "timestamp_utc": utc_now_iso(),
        "git_revision": git_revision(root),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "metrics": metrics,
        "rows": rows,
        "details": details,
        "notes": notes,
    }


def write_artifacts(
    payload: dict[str, Any],
    *,
    json_path: Path,
    md_path: Path | None = None,
) -> tuple[Path, Path | None]:
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(payload, indent=2) + "\n")

    if md_path is None:
        md_path = json_path.with_suffix(".md")

    md_path.write_text(render_markdown_report(payload) + "\n")
    return json_path, md_path


def default_paths(experiment: str, label: str) -> tuple[Path, Path]:
    safe = label.replace(" ", "_").replace("/", "-")
    base = RESULTS_DIR / f"{experiment}_{safe}"
    return base.with_suffix(".json"), base.with_suffix(".md")


def render_markdown_report(payload: dict[str, Any]) -> str:
    exp = payload.get("experiment", "?")
    label = payload.get("label", "?")
    ts = payload.get("timestamp_utc", "?")
    rev = payload.get("git_revision") or "unknown"
    metrics = payload.get("metrics") or {}

    lines = [
        f"# Research result: {exp}",
        "",
        f"| Field | Value |",
        f"|-------|-------|",
        f"| **Label** | `{label}` |",
        f"| **Timestamp (UTC)** | {ts} |",
        f"| **Git revision** | `{rev}` |",
        f"| **Python** | {payload.get('python', '?')} |",
        "",
        "## Metrics",
        "",
    ]

    if metrics:
        lines.append("| Metric | Value |")
        lines.append("|--------|-------|")
        for k, v in metrics.items():
            if isinstance(v, float):
                lines.append(f"| {k} | {v:.4f} |")
            else:
                lines.append(f"| {k} | {v} |")
        lines.append("")
    else:
        lines.append("_No metrics._")
        lines.append("")

    notes = payload.get("notes")
    if notes:
        lines.extend(["## Notes", "", notes, ""])

    rows = payload.get("rows")
    if rows:
        lines.extend(["## Per-scenario results", ""])
        lines.append("| ID | Intent OK | Source OK | Query type | Message |")
        lines.append("|----|-----------|-----------|------------|---------|")
        for r in rows:
            im = "✓" if r.get("intent_match") else "✗"
            sm = r.get("memory_source_match")
            sm_s = "✓" if sm is True else ("✗" if sm is False else "—")
            msg = (r.get("message") or "")[:40].replace("|", "\\|")
            lines.append(
                f"| {r.get('id', '?')} | {im} | {sm_s} | {r.get('query_type', '')} | {msg} |"
            )
        lines.append("")

    details = payload.get("details")
    if details and isinstance(details, list):
        lines.extend(["## Config summary", ""])
        for block in details:
            if isinstance(block, dict) and "config" in block:
                lines.append(f"### `{block['config']}`")
                if isinstance(block.get("hit@1"), float):
                    lines.append(f"- Hit@1: **{block['hit@1']:.4f}**")
                    lines.append(f"- Hit@3: **{block['hit@3']:.4f}**")
                    lines.append(f"- MRR: **{block['mrr']:.4f}**")
                lines.append("")

    lines.extend(
        [
            "## Compare later",
            "",
            "```bash",
            f"python research/scripts/compare_results.py \\",
            f"  research/results/{exp}_<before>.json \\",
            f"  research/results/{exp}_{label}.json",
            "```",
            "",
            f"_JSON: `{payload.get('_json_path', 'see sibling .json file')}`_",
        ]
    )
    return "\n".join(line for line in lines if line is not None)


def compare_payloads(before: dict[str, Any], after: dict[str, Any]) -> str:
    b_exp = before.get("experiment")
    a_exp = after.get("experiment")
    if b_exp != a_exp:
        return f"# Compare failed\n\nExperiments differ: {b_exp} vs {a_exp}\n"

    b_label = before.get("label", "before")
    a_label = after.get("label", "after")
    b_met = before.get("metrics") or {}
    a_met = after.get("metrics") or {}
    all_keys = sorted(set(b_met) | set(a_met))

    lines = [
        f"# Comparison: {b_exp}",
        "",
        f"| | **{b_label}** | **{a_label}** | **Δ** |",
        f"|--|-----------|----------|-----|",
    ]
    for k in all_keys:
        bv, av = b_met.get(k), a_met.get(k)
        if isinstance(bv, (int, float)) and isinstance(av, (int, float)):
            delta = av - bv
            sign = "+" if delta >= 0 else ""
            lines.append(f"| {k} | {bv:.4f} | {av:.4f} | {sign}{delta:.4f} |")
        else:
            lines.append(f"| {k} | {bv} | {av} | — |")

    lines.extend(
        [
            "",
            f"- Before: `{before.get('timestamp_utc')}` @ `{before.get('git_revision')}`",
            f"- After: `{after.get('timestamp_utc')}` @ `{after.get('git_revision')}`",
            "",
        ]
    )

    b_rows = {r["id"]: r for r in (before.get("rows") or []) if "id" in r}
    a_rows = {r["id"]: r for r in (after.get("rows") or []) if "id" in r}
    if b_rows and a_rows:
        lines.extend(["## Scenario-level routing changes", ""])
        lines.append("| ID | Before source OK | After source OK |")
        lines.append("|----|------------------|-----------------|")
        for sid in sorted(set(b_rows) | set(a_rows)):
            bs = b_rows.get(sid, {})
            ar = a_rows.get(sid, {})
            b_ok = "✓" if bs.get("memory_source_match") else "✗"
            a_ok = "✓" if ar.get("memory_source_match") else "✗"
            if b_ok != a_ok:
                lines.append(f"| {sid} | {b_ok} | {a_ok} |")
        lines.append("")

    return "\n".join(lines)
