"""Exclusive lock so only one local Telegram long-poller can run.

Telegram allows only one getUpdates consumer. Two local pollers produce 409
Conflict and duplicate replies — this lock fails the second process before it
loads models or polls.
"""

from __future__ import annotations

import fcntl
import os
from pathlib import Path

DEFAULT_LOCK_PATH = (
    Path(__file__).resolve().parent.parent / "data" / "telegram_polling.lock"
)


class PollingAlreadyRunning(RuntimeError):
    def __init__(self, lock_path: Path, holder_pid: str | None = None) -> None:
        self.lock_path = lock_path
        self.holder_pid = holder_pid
        if holder_pid:
            detail = f" (pid {holder_pid})"
        else:
            detail = ""
        super().__init__(
            f"Telegram polling is already running{detail}.\n"
            f"Stop the other process first, then retry.\n"
            f"Lock: {lock_path}"
        )


def read_lock_holder_pid(lock_path: Path) -> str | None:
    try:
        text = lock_path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not text:
        return None
    pid = text.splitlines()[0].strip()
    return pid or None


def acquire_polling_lock(lock_path: Path | None = None):
    """Acquire a non-blocking exclusive flock. Keep the returned file open."""
    path = Path(lock_path) if lock_path is not None else DEFAULT_LOCK_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(path, "a+", encoding="utf-8")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        holder = read_lock_holder_pid(path)
        fh.close()
        raise PollingAlreadyRunning(path, holder_pid=holder) from exc
    fh.seek(0)
    fh.truncate()
    fh.write(f"{os.getpid()}\n")
    fh.flush()
    return fh
