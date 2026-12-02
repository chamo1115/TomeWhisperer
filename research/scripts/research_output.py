"""Write research experiment artifacts (JSON + Markdown) for later comparison."""

from __future__ import annotations

import hashlib
import json
import platform
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RESULTS_DIR = Path(__file__).resolve().parents[1] / "results"
SCHEMA_VERSION = 2

_last_allow_dirty: bool | None = None


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _git(args: list[str], root: Path, *, timeout: int = 5) -> str | None:
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if proc.returncode == 0:
            return proc.stdout
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def git_revision(root: Path) -> str | None:
    out = _git(["rev-parse", "--short", "HEAD"], root)
    if out is None:
        return None
    return out.strip() or None


def git_sha_full(root: Path) -> str | None:
    out = _git(["rev-parse", "HEAD"], root)
    if out is None:
        return None
    return out.strip() or None


def git_branch(root: Path) -> str | None:
    out = _git(["branch", "--show-current"], root)
    if out is None:
        return None
    return out.strip() or None


def git_porcelain(root: Path) -> str:
    out = _git(["status", "--porcelain"], root)
    return out or ""


def git_is_dirty(root: Path) -> bool:
    return bool(git_porcelain(root).strip())


def git_diff_sha256(root: Path) -> str:
    """SHA-256 of `git diff HEAD`. Empty string when the tree is clean."""
    if not git_is_dirty(root):
        return ""
    out = _git(["diff", "HEAD"], root, timeout=30)
    if not out:
        return ""
    return hashlib.sha256(out.encode("utf-8")).hexdigest()


def parse_freeze_commit(freeze_path: Path | None = None) -> str | None:
    path = freeze_path or Path(__file__).resolve().parents[1] / "FREEZE.md"
    if not path.is_file():
        return None
    text = path.read_text()
    m = re.search(r"\*\*Commit:\*\*\s*`([0-9a-f]{7,40})`", text, re.I)
    if m:
        return m.group(1)
    return None


def require_clean_tree(allow_dirty: bool, *, root: Path | None = None) -> bool:
    """Exit if the git tree is dirty and allow_dirty is false. Records allow_dirty for envelope()."""
    global _last_allow_dirty
    _last_allow_dirty = bool(allow_dirty)
    root = root or Path(__file__).resolve().parents[2]
    dirty = git_is_dirty(root)
    if dirty and not allow_dirty:
        print(
            "Refusing to run on a dirty git tree. Commit or stash changes, "
            "or pass --allow-dirty (recorded in the snapshot).",
            file=sys.stderr,
        )
        raise SystemExit(2)
    return dirty


def load_snapshot(path: Path | str) -> dict[str, Any]:
    """Load a snapshot JSON. Old schema_version 1 files are valid."""
    data = json.loads(Path(path).read_text())
    if not isinstance(data, dict):
        raise ValueError(f"Snapshot is not an object: {path}")
    data.setdefault("schema_version", 1)
    data.setdefault("git_sha", None)
    data.setdefault("git_dirty", None)
    data.setdefault("git_diff_sha256", "")
    data.setdefault("branch", None)
    data.setdefault("freeze_commit", None)
    data.setdefault("model_names", [])
    data.setdefault("temperature", None)
    data.setdefault("seed", None)
    data.setdefault("prompt_sha256", [])
    data.setdefault("allow_dirty", None)
    return data


def envelope(
    experiment: str,
    label: str,
    metrics: dict[str, Any],
    *,
    rows: list[dict] | None = None,
    details: Any = None,
    notes: str = "",
    root: Path | None = None,
    model_names: list[str] | str | None = None,
    temperature: float | None = None,
    seed: int | None = None,
    prompt_sha256: list[str] | None = None,
    allow_dirty: bool | None = None,
    freeze_commit: str | None = None,
) -> dict[str, Any]:
    root = root or Path(__file__).resolve().parents[2]
    dirty = git_is_dirty(root)
    names: list[str]
    if model_names is None:
        names = []
    elif isinstance(model_names, str):
        names = [model_names]
    else:
        names = list(model_names)
    recorded_allow = _last_allow_dirty if allow_dirty is None else bool(allow_dirty)
    return {
        "schema_version": SCHEMA_VERSION,
        "experiment": experiment,
        "label": label,
        "timestamp_utc": utc_now_iso(),
        "git_revision": git_revision(root),
        "git_sha": git_sha_full(root),
        "git_dirty": dirty,
        "git_diff_sha256": git_diff_sha256(root) if dirty else "",
        "branch": git_branch(root),
        "freeze_commit": freeze_commit if freeze_commit is not None else parse_freeze_commit(),
        "allow_dirty": recorded_allow,
        "model_names": names,
        "temperature": temperature,
        "seed": seed,
        "prompt_sha256": list(prompt_sha256 or []),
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
    sha = payload.get("git_sha") or rev
    metrics = payload.get("metrics") or {}

    lines = [
        f"# Research result: {exp}",
        "",
        f"| Field | Value |",
        f"|-------|-------|",
        f"| **Label** | `{label}` |",
        f"| **Timestamp (UTC)** | {ts} |",
        f"| **Git revision** | `{rev}` |",
        f"| **Git sha** | `{sha}` |",
        f"| **Git dirty** | `{payload.get('git_dirty')}` |",
        f"| **Git diff sha256** | `{payload.get('git_diff_sha256') or ''}` |",
        f"| **Branch** | `{payload.get('branch') or ''}` |",
        f"| **Freeze commit** | `{payload.get('freeze_commit') or ''}` |",
        f"| **Allow dirty** | `{payload.get('allow_dirty')}` |",
        f"| **Models** | `{payload.get('model_names') or []}` |",
        f"| **Temperature** | `{payload.get('temperature')}` |",
        f"| **Seed** | `{payload.get('seed')}` |",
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

    b_sha = before.get("git_sha") or before.get("git_revision")
    a_sha = after.get("git_sha") or after.get("git_revision")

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
            f"- Before: `{before.get('timestamp_utc')}` @ `{before.get('git_revision')}` "
            f"sha=`{b_sha}` dirty=`{before.get('git_dirty')}`",
            f"- After: `{after.get('timestamp_utc')}` @ `{after.get('git_revision')}` "
            f"sha=`{a_sha}` dirty=`{after.get('git_dirty')}`",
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
