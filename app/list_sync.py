"""Keep read list and want list mutually exclusive for catalog books."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ReadLogOutcome:
    newly_added: bool = False
    removed_from_want: bool = False
    already_on_read: bool = False
    title: str = ""


@dataclass
class BatchReadOutcome:
    logged: list[str] = field(default_factory=list)
    removed_from_want: list[str] = field(default_factory=list)
    already_on_read: list[str] = field(default_factory=list)


def format_single_read_reply(
    title: str,
    author: str,
    *,
    outcome: ReadLogOutcome,
    only_log: bool,
) -> str:
    if outcome.already_on_read:
        return f"*{title}* is already on your read list."

    if outcome.removed_from_want:
        return (
            f"Since you finished *{title}*, I've added it to your read list "
            "and removed it from your want list."
        )

    if only_log:
        return (
            f"I've logged *{title}* by {author} for you. "
            "When you're ready, ask *what should I read next?* "
            "or tell me a mood or genre."
        )
    return f"I've added *{title}* by {author} to your read list."


def format_batch_read_reply(outcome: BatchReadOutcome, *, input_count: int) -> str:
    added = len(outcome.logged)
    if added == 0 and not outcome.already_on_read:
        return (
            "I couldn't match those titles in my catalog yet — "
            "try one book at a time with the author, or shorter titles."
        )

    lines: list[str] = []
    if added:
        if added == input_count and not outcome.already_on_read and not outcome.removed_from_want:
            lines.append(f"All {added} books were added to your read list.")
        else:
            lines.append(f"Added {added} book(s) to your read list:")
            for t in outcome.logged:
                lines.append(f"- *{t}*")

    if outcome.removed_from_want:
        names = ", ".join(f"*{t}*" for t in outcome.removed_from_want)
        lines.append(f"Removed from your want list (already finished): {names}.")

    if outcome.already_on_read:
        skipped = ", ".join(f"*{t}*" for t in outcome.already_on_read)
        lines.append(f"Already on your read list (skipped): {skipped}.")

    lines.append("Say *list my read books* to see everything saved.")
    return "\n".join(lines)
