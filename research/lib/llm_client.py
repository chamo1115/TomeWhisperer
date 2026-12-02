"""Cached, logged LLM client for thesis experiments.

Providers:
  - ollama (default): OLLAMA_HOST, default http://127.0.0.1:11434
  - api: LLM_API_KIND=anthropic|openai, key from ANTHROPIC_API_KEY / OPENAI_API_KEY /
    LLM_API_KEY. OpenAI-compatible base URL: OPENAI_BASE_URL or LLM_API_BASE.

Never hardcode keys. Call logs must not include secrets.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CACHE_DIR = ROOT / "research" / "cache"
DEFAULT_OLLAMA_HOST = "http://127.0.0.1:11434"


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def cache_key(
    *,
    provider: str,
    model: str,
    messages: list[dict],
    temperature: float,
    seed: int,
    max_tokens: int | None,
    response_format: Any = None,
) -> str:
    payload = {
        "provider": provider,
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "seed": seed,
        "max_tokens": max_tokens,
        "response_format": response_format,
    }
    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


def estimate_cost_usd(
    prompt_tokens: int,
    completion_tokens: int,
    *,
    prompt_usd_per_1m: float | None = None,
    completion_usd_per_1m: float | None = None,
) -> float:
    p = prompt_usd_per_1m
    c = completion_usd_per_1m
    if p is None:
        p = float(os.getenv("RESEARCH_PROMPT_USD_PER_1M", "0") or 0)
    if c is None:
        c = float(os.getenv("RESEARCH_COMPLETION_USD_PER_1M", "0") or 0)
    return (prompt_tokens / 1_000_000.0) * p + (completion_tokens / 1_000_000.0) * c


class LLMClient:
    def __init__(
        self,
        *,
        provider: str | None = None,
        cache_dir: Path | None = None,
        use_cache: bool = True,
        timeout_s: float = 120.0,
        max_retries: int = 3,
        ollama_host: str | None = None,
        api_kind: str | None = None,
        api_base: str | None = None,
        api_key: str | None = None,
    ) -> None:
        self.provider = (provider or os.getenv("LLM_PROVIDER") or "ollama").strip().lower()
        if self.provider not in {"ollama", "api"}:
            raise ValueError(f"Unknown LLM provider: {self.provider}")
        self.cache_dir = Path(cache_dir) if cache_dir else DEFAULT_CACHE_DIR
        self.use_cache = use_cache
        self.timeout_s = timeout_s
        self.max_retries = max_retries
        self.ollama_host = (ollama_host or os.getenv("OLLAMA_HOST") or DEFAULT_OLLAMA_HOST).rstrip("/")
        self.api_kind = (api_kind or os.getenv("LLM_API_KIND") or os.getenv("LLM_API_PROVIDER") or "openai").strip().lower()
        self.api_base = (
            api_base
            or os.getenv("LLM_API_BASE")
            or os.getenv("OPENAI_BASE_URL")
            or "https://api.openai.com"
        ).rstrip("/")
        self._api_key = api_key or os.getenv("LLM_API_KEY") or os.getenv("ANTHROPIC_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
        self._calls: list[dict[str, Any]] = []

    def chat(
        self,
        messages: list[dict],
        model: str,
        temperature: float = 0.0,
        seed: int = 0,
        max_tokens: int | None = 1024,
        response_format: Any = None,
    ) -> dict[str, Any]:
        key = cache_key(
            provider=self.provider,
            model=model,
            messages=messages,
            temperature=temperature,
            seed=seed,
            max_tokens=max_tokens,
            response_format=response_format,
        )
        if self.use_cache:
            cached = self._read_cache(key)
            if cached is not None:
                out = dict(cached)
                out["cached"] = True
                self._record(out, cache_hit=True, model=model)
                return out

        started = time.perf_counter()
        body = self._request_with_retries(messages, model, temperature, seed, max_tokens, response_format)
        latency_s = time.perf_counter() - started
        parsed = self._parse_response(body)
        result = {
            "text": parsed["text"],
            "prompt_tokens": parsed["prompt_tokens"],
            "completion_tokens": parsed["completion_tokens"],
            "latency_s": latency_s,
            "cached": False,
            "model": model,
            "provider": self.provider,
            "cache_key": key,
        }
        if self.use_cache:
            self._write_cache(key, result)
        self._record(result, cache_hit=False, model=model)
        return result

    def summary(self) -> dict[str, Any]:
        prompt = sum(int(c.get("prompt_tokens") or 0) for c in self._calls if not c.get("cache_hit"))
        completion = sum(int(c.get("completion_tokens") or 0) for c in self._calls if not c.get("cache_hit"))
        wall = sum(float(c.get("latency_s") or 0) for c in self._calls if not c.get("cache_hit"))
        hits = sum(1 for c in self._calls if c.get("cache_hit"))
        return {
            "calls": len(self._calls),
            "cache_hits": hits,
            "network_calls": len(self._calls) - hits,
            "prompt_tokens": prompt,
            "completion_tokens": completion,
            "wall_time_s": wall,
            "estimated_cost_usd": estimate_cost_usd(prompt, completion),
        }

    def _cache_path(self, key: str) -> Path:
        return self.cache_dir / f"{key}.json"

    def _read_cache(self, key: str) -> dict[str, Any] | None:
        path = self._cache_path(key)
        if not path.is_file():
            return None
        try:
            return json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            return None

    def _write_cache(self, key: str, result: dict[str, Any]) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        stored = {k: result[k] for k in ("text", "prompt_tokens", "completion_tokens", "latency_s", "model", "provider", "cache_key") if k in result}
        stored["cached"] = False
        self._cache_path(key).write_text(json.dumps(stored, indent=2) + "\n")

    def _record(self, result: dict[str, Any], *, cache_hit: bool, model: str) -> None:
        row = {
            "ts": time.time(),
            "provider": self.provider,
            "model": model,
            "cache_hit": cache_hit,
            "prompt_tokens": result.get("prompt_tokens"),
            "completion_tokens": result.get("completion_tokens"),
            "latency_s": 0.0 if cache_hit else result.get("latency_s"),
            "cache_key": result.get("cache_key"),
        }
        self._calls.append(row)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        log_path = self.cache_dir / "calls.jsonl"
        with log_path.open("a") as fh:
            fh.write(json.dumps(row) + "\n")

    def _request_with_retries(
        self,
        messages: list[dict],
        model: str,
        temperature: float,
        seed: int,
        max_tokens: int | None,
        response_format: Any,
    ) -> bytes:
        last_err: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                return self._http_post_chat(messages, model, temperature, seed, max_tokens, response_format)
            except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
                last_err = exc
                time.sleep(2**attempt)
        raise RuntimeError(f"LLM request failed after {self.max_retries} retries: {last_err}") from last_err

    def _http_post_chat(
        self,
        messages: list[dict],
        model: str,
        temperature: float,
        seed: int,
        max_tokens: int | None,
        response_format: Any,
    ) -> bytes:
        url, headers, payload = self._build_request(messages, model, temperature, seed, max_tokens, response_format)
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST", headers=headers)
        with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
            return resp.read()

    def _build_request(
        self,
        messages: list[dict],
        model: str,
        temperature: float,
        seed: int,
        max_tokens: int | None,
        response_format: Any,
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        if self.provider == "ollama":
            options: dict[str, Any] = {"temperature": temperature, "seed": seed}
            if max_tokens is not None:
                options["num_predict"] = max_tokens
            payload: dict[str, Any] = {
                "model": model,
                "messages": messages,
                "stream": False,
                "options": options,
            }
            if response_format == "json" or (isinstance(response_format, dict) and response_format.get("type") == "json_object"):
                payload["format"] = "json"
            return f"{self.ollama_host}/api/chat", {"Content-Type": "application/json"}, payload

        if self.api_kind == "anthropic":
            if not self._api_key:
                raise RuntimeError("ANTHROPIC_API_KEY or LLM_API_KEY is not set")
            system = "\n".join(m["content"] for m in messages if m.get("role") == "system")
            user_msgs = [m for m in messages if m.get("role") != "system"]
            payload = {
                "model": model,
                "messages": user_msgs,
                "temperature": temperature,
                "max_tokens": max_tokens or 1024,
            }
            if system:
                payload["system"] = system
            headers = {
                "Content-Type": "application/json",
                "x-api-key": self._api_key,
                "anthropic-version": "2023-06-01",
            }
            return "https://api.anthropic.com/v1/messages", headers, payload

        if not self._api_key:
            raise RuntimeError("OPENAI_API_KEY or LLM_API_KEY is not set")
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "seed": seed,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        if response_format is not None:
            payload["response_format"] = response_format
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._api_key}",
        }
        return f"{self.api_base}/v1/chat/completions", headers, payload

    def _parse_response(self, body: bytes) -> dict[str, Any]:
        data = json.loads(body.decode("utf-8"))
        if self.provider == "ollama":
            msg = data.get("message") or {}
            return {
                "text": msg.get("content") or "",
                "prompt_tokens": int(data.get("prompt_eval_count") or 0),
                "completion_tokens": int(data.get("eval_count") or 0),
            }
        if self.api_kind == "anthropic":
            parts = data.get("content") or []
            text = "".join(p.get("text") or "" for p in parts if isinstance(p, dict))
            usage = data.get("usage") or {}
            return {
                "text": text,
                "prompt_tokens": int(usage.get("input_tokens") or 0),
                "completion_tokens": int(usage.get("output_tokens") or 0),
            }
        choices = data.get("choices") or [{}]
        msg = (choices[0] or {}).get("message") or {}
        usage = data.get("usage") or {}
        return {
            "text": msg.get("content") or "",
            "prompt_tokens": int(usage.get("prompt_tokens") or 0),
            "completion_tokens": int(usage.get("completion_tokens") or 0),
        }
