from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path

from research.lib.llm_client import LLMClient, cache_key


class _FakeResponse:
    def __init__(self, payload: dict):
        self._buf = BytesIO(json.dumps(payload).encode("utf-8"))

    def read(self) -> bytes:
        return self._buf.getvalue()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None


def test_cache_hit_avoids_second_http_call(tmp_path: Path, monkeypatch):
    calls = {"n": 0}

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        return _FakeResponse(
            {
                "message": {"content": "ok"},
                "prompt_eval_count": 11,
                "eval_count": 3,
            }
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    client = LLMClient(provider="ollama", cache_dir=tmp_path, use_cache=True, timeout_s=5)
    messages = [{"role": "user", "content": "hi"}]
    first = client.chat(messages, model="qwen2.5:14b", temperature=0.0, seed=0)
    second = client.chat(messages, model="qwen2.5:14b", temperature=0.0, seed=0)
    assert first["cached"] is False
    assert second["cached"] is True
    assert second["text"] == "ok"
    assert calls["n"] == 1
    assert client.summary()["cache_hits"] == 1
    assert client.summary()["network_calls"] == 1
    log = (tmp_path / "calls.jsonl").read_text()
    assert "qwen2.5:14b" in log
    assert "sk-" not in log
    assert "api-key" not in log.lower()


def test_different_seeds_give_different_cache_keys():
    messages = [{"role": "user", "content": "hi"}]
    a = cache_key(
        provider="ollama",
        model="qwen2.5:14b",
        messages=messages,
        temperature=0.0,
        seed=0,
        max_tokens=128,
    )
    b = cache_key(
        provider="ollama",
        model="qwen2.5:14b",
        messages=messages,
        temperature=0.0,
        seed=1,
        max_tokens=128,
    )
    assert a != b


def test_no_cache_option_always_hits_network(tmp_path: Path, monkeypatch):
    calls = {"n": 0}

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        return _FakeResponse({"message": {"content": "x"}, "prompt_eval_count": 1, "eval_count": 1})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    client = LLMClient(provider="ollama", cache_dir=tmp_path, use_cache=False)
    messages = [{"role": "user", "content": "hi"}]
    client.chat(messages, "m", seed=0)
    client.chat(messages, "m", seed=0)
    assert calls["n"] == 2
