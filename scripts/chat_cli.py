#!/usr/bin/env python3
"""Interactive terminal chat — same user/phone across turns."""

from __future__ import annotations

import asyncio
import os
import select
import sys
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


async def _read_user_message() -> str:
    """
    Read one user turn.

    Uses prompt_toolkit async API so multiline paste stays intact and we do not
    nest asyncio.run() inside chat_cli's existing event loop.
    """
    global _PROMPT_SESSION

    if not sys.stdin.isatty():
        return sys.stdin.readline().strip()

    if _PROMPT_SESSION is None:
        from prompt_toolkit import PromptSession

        _PROMPT_SESSION = PromptSession()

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
    print("Tip: paste multiple titles (one per line), then press Enter once to send.\n")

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
