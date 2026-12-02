from __future__ import annotations

import json
from pathlib import Path

import pytest

from research_output import (
    compare_payloads,
    envelope,
    load_snapshot,
    parse_freeze_commit,
    require_clean_tree,
)


OLD_SNAPSHOT = {
    "schema_version": 1,
    "experiment": "e1",
    "label": "baseline_pre_m17a",
    "timestamp_utc": "2026-07-01T07:35:00Z",
    "git_revision": "430ef17",
    "python": "3.12.4",
    "metrics": {"intent_accuracy": 1.0, "n_scenarios": 10},
    "rows": None,
    "details": None,
    "notes": "old snapshot without git_dirty",
}


def test_parse_freeze_commit():
    sha = parse_freeze_commit()
    assert sha == "a4b590f2ab9b027851fb7f0197620543619630d5"


def test_old_snapshots_still_load(tmp_path: Path):
    path = tmp_path / "old.json"
    path.write_text(json.dumps(OLD_SNAPSHOT) + "\n")
    loaded = load_snapshot(path)
    assert loaded["schema_version"] == 1
    assert loaded["git_revision"] == "430ef17"
    assert loaded["metrics"]["intent_accuracy"] == 1.0
    assert loaded["git_dirty"] is None
    md = compare_payloads(loaded, {**OLD_SNAPSHOT, "label": "later", "metrics": {"intent_accuracy": 0.9}})
    assert "dirty=" in md
    assert "sha=" in md
    assert "430ef17" in md


def test_envelope_records_dirty_flag_and_diff_hash(monkeypatch):
    import research_output as ro

    monkeypatch.setattr(ro, "git_is_dirty", lambda root: True)
    monkeypatch.setattr(ro, "git_diff_sha256", lambda root: "abc123")
    monkeypatch.setattr(ro, "git_sha_full", lambda root: "deadbeef" * 5)
    monkeypatch.setattr(ro, "git_revision", lambda root: "deadbee")
    monkeypatch.setattr(ro, "git_branch", lambda root: "thesis-research")
    monkeypatch.setattr(ro, "parse_freeze_commit", lambda path=None: "a4b590f2ab9b027851fb7f0197620543619630d5")

    payload = envelope(
        "e1",
        "dry_run",
        {"n": 1},
        model_names=["qwen2.5:14b"],
        temperature=0.0,
        seed=0,
        prompt_sha256=["ff" * 32],
        allow_dirty=True,
    )
    assert payload["schema_version"] == 2
    assert payload["git_dirty"] is True
    assert payload["git_diff_sha256"] == "abc123"
    assert payload["git_sha"] == "deadbeef" * 5
    assert payload["allow_dirty"] is True
    assert payload["model_names"] == ["qwen2.5:14b"]
    assert payload["temperature"] == 0.0
    assert payload["seed"] == 0
    assert payload["prompt_sha256"] == ["ff" * 32]


def test_envelope_clean_tree_has_empty_diff_hash(monkeypatch):
    import research_output as ro

    monkeypatch.setattr(ro, "git_is_dirty", lambda root: False)
    monkeypatch.setattr(ro, "git_diff_sha256", lambda root: "should-not-be-used")
    monkeypatch.setattr(ro, "git_sha_full", lambda root: "aa" * 20)
    monkeypatch.setattr(ro, "git_revision", lambda root: "aabbcc")
    monkeypatch.setattr(ro, "git_branch", lambda root: "thesis-research")

    payload = envelope("e1", "clean", {"n": 0})
    assert payload["git_dirty"] is False
    assert payload["git_diff_sha256"] == ""


def test_require_clean_tree_exits_when_dirty(monkeypatch):
    import research_output as ro

    monkeypatch.setattr(ro, "git_is_dirty", lambda root: True)
    with pytest.raises(SystemExit) as exc:
        require_clean_tree(False)
    assert exc.value.code == 2


def test_require_clean_tree_records_allow_dirty(monkeypatch):
    import research_output as ro

    monkeypatch.setattr(ro, "git_is_dirty", lambda root: True)
    monkeypatch.setattr(ro, "git_diff_sha256", lambda root: "diffhash")
    monkeypatch.setattr(ro, "git_sha_full", lambda root: "bb" * 20)
    monkeypatch.setattr(ro, "git_revision", lambda root: "bbbbbb")
    monkeypatch.setattr(ro, "git_branch", lambda root: "thesis-research")

    require_clean_tree(True)
    payload = envelope("e1", "dirty_ok", {"n": 0})
    assert payload["allow_dirty"] is True
    assert payload["git_dirty"] is True
