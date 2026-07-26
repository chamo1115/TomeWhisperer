"""Helpers for list intent routing."""

from __future__ import annotations


def looks_like_list_request(user_msg: str) -> bool:
    """True when the user is clearly asking to see a saved list."""
    import re

    from app.paste_import import looks_like_import_intro_paste
    from app.whisper_share import looks_like_whisper_request

    if looks_like_whisper_request(user_msg):
        return False

    from app.discuss_utils import looks_like_justify_prior_pick

    if looks_like_justify_prior_pick(user_msg):
        return False

    msg = user_msg.lower().strip()
    if msg in {"help", "?"}:
        return False

    # Explicit list-display phrasing wins over backlog/rec heuristics that also match "want list".
    if msg in {
        "want list",
        "read list",
        "my want list",
        "my read list",
        "tbr",
        "my tbr",
        "tbrs",
        "my tbrs",
        "unread list",
        "my unread list",
    }:
        return True

    # list/show my TBR(s), unread, backlog, want/read/saved …
    if re.search(
        r"\b(list|show|display)\s+(?:me\s+)?(?:my\s+)?"
        r"(read|want|saved|tbrs?|unread|backlog|to[\s-]?reads?)\b",
        msg,
    ):
        return True
    if re.search(r"\b(list|show|display)\s+(my\s+)?(read|want|saved)", msg):
        return True
    if re.search(r"\b(?:next|more|continue)\s+(?:read|want)\s+(?:books|list|page)\b", msg):
        return True
    if re.search(r"\b(?:read|want)\s+list\s+page\s+\d+\b", msg):
        return True
    if re.search(r"\bcan you list\b", msg):
        return True

    from app.intent_utils import looks_like_rec_request
    from app.memory_retrieve import looks_like_backlog_rec_request, looks_like_memory_discuss_query
    from app.taste import wants_rec_from_reading_history

    if looks_like_rec_request(user_msg):
        return False

    # Multiline paste with read/want intro or title rows — import, not list.
    if looks_like_import_intro_paste(user_msg):
        return False

    # "Use my list of read books to recommend…" is rec, not list.
    if wants_rec_from_reading_history(user_msg):
        return False

    if any(w in msg for w in ("remove", "delete", "take off")) and (
        "want" in msg or "read" in msg or "tbr" in msg
    ):
        return False

    # "add The Martian to my want list" is add_want, not list.
    if re.search(r"\b(add|save)\b", msg) and re.search(
        r"\b(want|wants|to-read|saved)\b", msg
    ):
        return False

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
        "saved books",
        "books i want",
        "to-read list",
        "list my tbr",
        "list my tbrs",
        "show my tbr",
        "show my tbrs",
        "my tbr",
        "my tbrs",
        "list my unread",
        "show my unread",
        "list my backlog",
        "show my backlog",
    )

    if re.search(r"\b(add|save|put|log)\b", msg) and re.search(
        r"\b(want|wants|to-read|to read|saved|tbr|wishlist)\b", msg
    ):
        return False

    # "add Dune to my read list" is log_read, not list display.
    if re.search(r"\b(?:add|save|put|log)\b", msg) and re.search(
        r"\b(?:read\s+list|my\s+read|finished\s+list|books?\s+i'?ve?\s+read)\b", msg
    ):
        if not re.search(r"\bwant\b", msg):
            return False

    for phrase in read_list_phrases + want_list_phrases:
        if phrase in ("read list", "my read list"):
            if re.search(r"\bwant\b.{0,24}\b(?:to[\s-]?read|list)\b", msg):
                continue
            if re.search(r"\b(?:add|save|put|log)\b", msg):
                continue
        if phrase not in msg:
            continue
        return True

    show_verbs = ("show", "display", "tell me my", "what are my")
    if any(v in msg for v in show_verbs) and (
        "read" in msg or "want" in msg or "list" in msg or "tbr" in msg or "unread" in msg
    ):
        return True

    # Memory discuss / backlog rec — not a list display (after explicit list phrases).
    if looks_like_memory_discuss_query(user_msg):
        return False
    if looks_like_backlog_rec_request(user_msg):
        return False

    return False


def resolve_list_target(user_msg: str, entities: dict) -> str:
    """Return 'read', 'want', or 'both'."""
    import re

    target = entities.get("list_target")
    if target in ("read", "want", "both"):
        return target

    msg = user_msg.lower()

    # TBR / unread / backlog are want-list aliases (check before bare "read" in "unread").
    if re.search(r"\b(?:tbrs?|unread|backlog|to[\s-]?reads?|wishlist)\b", msg):
        return "want"

    # "want to read" / "want list" must win over bare "read" in the same phrase
    if re.search(r"\bwant\b", msg) and re.search(r"\bto[\s-]?read\b", msg):
        return "want"
    if any(
        s in msg
        for s in (
            "want list",
            "to-read list",
            "wish list",
            "saved books",
            "books i want",
            "my want",
        )
    ):
        return "want"

    read_signals = (
        "have read",
        "already read",
        "books i read",
        "books i've read",
        "previous read",
        "finished reading",
        "completed",
        "recently read",
        "read list",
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
    read_hit = any(s in msg for s in read_signals) or bool(
        re.search(r"\bread\b", msg)
        and not re.search(r"\b(?:want|unread|tbr)\b", msg)
        and not re.search(r"\bto[\s-]?read\b", msg)
    )
    want_hit = any(s in msg for s in want_signals)

    if read_hit and not want_hit:
        return "read"
    if want_hit and not read_hit:
        return "want"
    return "both"
