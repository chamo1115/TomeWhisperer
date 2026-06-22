"""Terminal streaming helpers for chat CLI."""

from __future__ import annotations

import sys
from typing import Protocol


class ReplyStream(Protocol):
    """Optional sink for live bot output (CLI)."""

    @property
    def enabled(self) -> bool: ...

    @property
    def reply_started(self) -> bool: ...

    def status(self, message: str) -> None: ...

    def start_reply(self) -> None: ...

    def write(self, text: str) -> None: ...

    def end_reply(self) -> None: ...

    def emit_message(self, text: str) -> str: ...


class TerminalReplyStream:
    """Write status to stderr and bot tokens to stdout."""

    def __init__(self, *, enabled: bool = True, word_chunk: int = 2) -> None:
        self._enabled = enabled
        self._word_chunk = max(1, word_chunk)
        self._reply_started = False
        self._parts: list[str] = []
        self._stream_line_count = 0

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def reply_started(self) -> bool:
        return self._reply_started

    @property
    def full_reply(self) -> str:
        return "".join(self._parts)

    def status(self, message: str) -> None:
        if not self._enabled:
            return
        print(f"… {message}", file=sys.stderr, flush=True)

    def start_reply(self) -> None:
        if not self._enabled or self._reply_started:
            return
        self._reply_started = True
        self._stream_line_count = 1
        print("\nBot: ", end="", flush=True)

    def write(self, text: str) -> None:
        if not self._enabled or not text:
            return
        self.start_reply()
        print(text, end="", flush=True)
        self._parts.append(text)
        self._stream_line_count += text.count("\n")

    def clear_reply(self) -> None:
        """Erase a live streamed reply from the terminal (e.g. before catalog rerender)."""
        if not self._enabled or not self._reply_started:
            self.reset_reply()
            return
        # Leading blank line from start_reply() + streamed lines (Bot: line + continuations).
        lines_to_clear = 1 + self._stream_line_count
        for _ in range(lines_to_clear):
            sys.stdout.write("\033[F\033[K")
        sys.stdout.flush()
        self.reset_reply()

    def end_reply(self) -> None:
        if not self._enabled:
            return
        if self._reply_started:
            print("\n", flush=True)
        else:
            print("", flush=True)

    def reset_reply(self) -> None:
        """Clear in-progress reply (e.g. after streaming JSON before formatted output)."""
        self._reply_started = False
        self._parts = []
        self._stream_line_count = 0

    def emit_message(self, text: str) -> str:
        """Stream a pre-built reply; preserve newlines for list-style output."""
        if not self._enabled:
            return text
        self.start_reply()
        if "\n" in text:
            print(text, end="", flush=True)
            self._parts.append(text)
        else:
            words = text.split()
            for i in range(0, len(words), self._word_chunk):
                chunk_words = words[i : i + self._word_chunk]
                prefix = "" if i == 0 else " "
                self.write(prefix + " ".join(chunk_words))
        self.end_reply()
        return text


class NullReplyStream:
    """No-op stream for tests and API paths."""

    enabled = False
    reply_started = False

    def status(self, message: str) -> None:
        pass

    def start_reply(self) -> None:
        pass

    def write(self, text: str) -> None:
        pass

    def end_reply(self) -> None:
        pass

    def reset_reply(self) -> None:
        pass

    def clear_reply(self) -> None:
        pass

    def emit_message(self, text: str) -> str:
        return text
