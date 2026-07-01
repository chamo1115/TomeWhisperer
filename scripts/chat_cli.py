#!/usr/bin/env python3
"""Interactive terminal chat — same user/phone across turns."""

from __future__ import annotations

import asyncio
import os
import select
import sys
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from app.embedder import warmup_embedding_model
from app.graph import run_agent
from app.reranker import reranker_enabled, warmup_reranker
from app.streaming import TerminalReplyStream

_PROMPT_SESSION = None


def _streaming_enabled() -> bool:
    return os.getenv("STREAM", "1").lower() not in ("0", "false", "no", "off")


def _use_prompt_toolkit() -> bool:
    """Opt-in only — prompt_toolkit often breaks multiline paste in Cursor's terminal."""
    return os.getenv("CHAT_PROMPT_TOOLKIT", "").lower() in ("1", "true", "yes")


def _stdin_has_pending() -> bool:
    if not sys.stdin.isatty():
        return False
    ready, _, _ = select.select([sys.stdin], [], [], 0)
    return bool(ready)


def _flush_pending_stdin() -> None:
    """Discard keystrokes pasted while models were loading (before first prompt)."""
    if not sys.stdin.isatty():
        return
    fd = sys.stdin.fileno()
    while True:
        ready, _, _ = select.select([fd], [], [], 0)
        if not ready:
            break
        if not os.read(fd, 65536):
            break


def collect_message_from_lines(
    first_line: str,
    *,
    has_pending: Callable[[], bool],
    read_line: Callable[[], str],
) -> str:
    """
    Build one user turn from the first line plus any lines already buffered (paste burst).

    Single-line commands: one readline, no pending data → return immediately.
    Multiline paste: terminal often fills stdin with many lines at once — drain them here
    so prompt_toolkit / readline does not swallow or hide later lines.
    """
    lines: list[str] = []
    if first_line.endswith("\n"):
        first_line = first_line[:-1]
    if first_line.strip():
        lines.append(first_line)

    while has_pending():
        extra = read_line()
        if extra == "":
            break
        if extra.endswith("\n"):
            extra = extra[:-1]
        lines.append(extra)

    return "\n".join(lines).strip()


def read_user_message_sync() -> str:
    """TTY-safe reader for Cursor / VS Code integrated terminals."""
    print("You: ", end="", flush=True)
    try:
        first = sys.stdin.readline()
    except KeyboardInterrupt:
        raise EOFError from None
    if first == "":
        raise EOFError
    return collect_message_from_lines(
        first,
        has_pending=_stdin_has_pending,
        read_line=sys.stdin.readline,
    )


async def _read_user_message() -> str:
    """
    Read one user turn (single line or multiline paste).

    Default: plain stdin with paste-burst draining (reliable in Cursor).
    Set CHAT_PROMPT_TOOLKIT=1 for prompt_toolkit (multiline: paste, then Esc+Enter).
    """
    global _PROMPT_SESSION

    if not sys.stdin.isatty():
        return sys.stdin.read().strip()

    if not _use_prompt_toolkit():
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, read_user_message_sync)

    if _PROMPT_SESSION is None:
        from prompt_toolkit import PromptSession

        _PROMPT_SESSION = PromptSession(multiline=True)

    return (await _PROMPT_SESSION.prompt_async("You: ")).strip()


async def main() -> None:
    # User id: argv > CHAT_PHONE env > default (must match curl /chat phone for same history)
    phone = (
        sys.argv[1]
        if len(sys.argv) > 1
        else os.getenv("CHAT_PHONE", "+15551234567")
    )
    use_stream = _streaming_enabled()
    os.environ.setdefault("LOG_LATENCY", "1")
    print("TomeWhisperer — interactive chat")
    print(f"User (phone): {phone}")
    if use_stream:
        print("Streaming: on (set STREAM=0 to wait for full replies)")
    print("Latency: on — per-turn breakdown printed as [latency] … (retrieve = search pipeline)")
    print("Loading embedding model (cached locally after first run)...")
    warmup_embedding_model()
    if reranker_enabled():
        warmup_reranker()
    _flush_pending_stdin()
    print("Ready.")
    print("Commands: quit | exit | Ctrl+C")
    if _use_prompt_toolkit():
        print("Tip: multiline paste — paste all lines, then Esc+Enter to send.\n")
    else:
        print(
            "Tip: paste your full book list in one go, then wait — "
            "all lines are captured automatically.\n"
        )

    while True:
        try:
            user_msg = await _read_user_message()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break

        if not user_msg:
            continue
        if user_msg.lower() in {"quit", "exit", "q"}:
            print("Bye!")
            break

        stream = TerminalReplyStream(enabled=use_stream)
        try:
            reply = await run_agent(phone, user_msg, stream=stream)
        except Exception as exc:
            print(f"\nBot: Error — {exc}\n")
            continue

        if not use_stream or not stream.reply_started:
            print(f"\nBot: {reply}\n")
        elif not stream.full_reply:
            print(f"\nBot: {reply}\n")


if __name__ == "__main__":
    asyncio.run(main())
