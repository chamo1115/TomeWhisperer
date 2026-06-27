"""Helpers for list intent routing."""

from __future__ import annotations


def looks_like_list_request(user_msg: str) -> bool:
    """True when the user is clearly asking to see a saved list."""
    from app.paste_import import looks_like_import_intro_paste
    from app.taste import wants_rec_from_reading_history

    msg = user_msg.lower().strip()
    if msg in {"help", "?"}:
        return False

    # Multiline paste with read/want intro or title rows — import, not list.
    if looks_like_import_intro_paste(user_msg):
        return False

    # "Use my list of read books to recommend…" is rec, not list.
    if wants_rec_from_reading_history(user_msg):
        return False

    if any(w in msg for w in ("remove", "delete", "take off")) and (
        "want" in msg or "read" in msg
    ):
        return False

    import re

    # "add The Martian to my want list" is add_want, not list.
    if re.search(r"\b(add|save)\b", msg) and re.search(
        r"\b(want|wants|to-read|saved)\b", msg
    ):
        return False

    if re.search(r"\b(list|show|display)\s+(my\s+)?(read|want|saved)", msg):
        return True
    if re.search(r"\b(?:next|more|continue)\s+(?:read|want|page)\b", msg):
        return True
    if re.search(r"\b(?:read|want)\s+list\s+page\s+\d+\b", msg):
        return True
    if re.search(r"\bcan you list\b", msg):
        return True

    read_list_phrases = (
        "previous read",
        "books i've read",
        "books i read",
        "books i have read",
        "what have i read",
        "show my read",
        "my read list",
        "read list",
        "list books i've",
        "list books i have",
        "list my read",
        "can you list books",
    )
    want_list_phrases = (
        "want list",
        "my want",
        "saved books",
        "books i want",
        "to-read list",
    )
    if any(p in msg for p in read_list_phrases + want_list_phrases):
        return True

    show_verbs = ("show", "display", "tell me my", "what are my")
    if any(v in msg for v in show_verbs) and ("read" in msg or "want" in msg or "list" in msg):
        return True

    return False


def resolve_list_target(user_msg: str, entities: dict) -> str:
    """Return 'read', 'want', or 'both'."""
    target = entities.get("list_target")
    if target in ("read", "want", "both"):
        return target

    msg = user_msg.lower()
    read_signals = (
        "have read",
        "already read",
        "books i read",
        "books i've read",
        "previous read",
        "finished reading",
        "finished",
        "completed",
        "recently read",
        "read list",
        "read books",
    )
    want_signals = (
        "want list",
        "to read",
        "to-read",
        "wish list",
        "saved",
        "saved books",
        "queue",
    )
    read_hit = any(s in msg for s in read_signals) or (
        "read" in msg and "want" not in msg and "to read" not in msg
    )
    want_hit = any(s in msg for s in want_signals)

    if read_hit and not want_hit:
        return "read"
    if want_hit and not read_hit:
        return "want"
    return "both"
