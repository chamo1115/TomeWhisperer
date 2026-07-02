"""Keep read list and want list mutually exclusive for catalog books."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ReadLogOutcome:
    newly_added: bool = False
    removed_from_want: bool = False
    already_on_read: bool = False
    title: str = ""
    dnf: bool = False


def _is_dnf(rating: int | None) -> bool:
    return rating == 2


def format_custom_read_reply(
    title: str,
    *,
    author: str | None = None,
    rating: int | None = None,
    only_log: bool = True,
    ambiguous_catalog: bool = False,
) -> str:
    """Reply when a title is saved to read_list_custom (not in catalog)."""
    if _is_dnf(rating):
        base = f"I've noted that you didn't finish *{title}*"
    else:
        base = f"I've noted that you finished *{title}*"
    if author:
        base += f" by {author}"
    base += " — it's not in my catalog yet, but I've saved it to your read list."
    if ambiguous_catalog:
        base += " (Several catalog matches — tell me the author if you want a specific edition.)"
    elif only_log and not _is_dnf(rating):
        base += ""
    return base


def format_single_read_reply(
    title: str,
    author: str,
    *,
    outcome: ReadLogOutcome,
    only_log: bool,
    rating: int | None = None,
) -> str:
    dnf = outcome.dnf or _is_dnf(rating)
    if outcome.already_on_read:
        if dnf:
            return f"*{title}* is already on your read list (marked as didn't finish)."
        return f"*{title}* is already on your read list."

    if outcome.removed_from_want:
        if dnf:
            return (
                f"Since you didn't finish *{title}*, I've logged it on your read list "
                "and removed it from your want list."
            )
        return (
            f"Since you finished *{title}*, I've added it to your read list "
            "and removed it from your want list."
        )

    if only_log:
        if dnf:
            return (
                f"I've logged that you didn't finish *{title}* by {author}. "
                "When you're ready, ask *what should I read next?* "
                "or tell me a mood or genre."
            )
        return (
            f"I've logged *{title}* by {author} for you. "
            "When you're ready, ask *what should I read next?* "
            "or tell me a mood or genre."
        )
    if dnf:
        return f"I've logged that you didn't finish *{title}* by {author}."
    return f"I've added *{title}* by {author} to your read list."


@dataclass
class BatchReadOutcome:
    logged: list[str] = field(default_factory=list)
    removed_from_want: list[str] = field(default_factory=list)
    already_on_read: list[str] = field(default_factory=list)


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
