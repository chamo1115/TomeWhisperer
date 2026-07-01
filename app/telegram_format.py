"""Telegram HTML formatting for bot replies (find_book only — rec path unchanged)."""

from __future__ import annotations

import html
import re
from typing import Literal

ParseMode = Literal["HTML"] | None

_FIND_BOOK_HEADER_RE = re.compile(r"^Here's where to look for ", re.I)


def escape_html(text: str) -> str:
    return html.escape(text or "", quote=False)


def escape_html_attr(url: str) -> str:
    return html.escape(url or "", quote=True)


def looks_like_find_book_reply(text: str) -> bool:
    return bool(text.strip()) and _FIND_BOOK_HEADER_RE.match(text.strip())


def telegram_parse_mode_for_reply(text: str) -> ParseMode:
    """Use HTML for find_book replies so links are tappable; plain text elsewhere."""
    if looks_like_find_book_reply(text) and "• " in text and "http" in text:
        return "HTML"
    return None


def markdown_to_telegram_html(text: str) -> str:
    """Convert **bold** and *italic* markdown to Telegram HTML."""
    if not text:
        return text
    if looks_like_find_book_reply(text) and "http" in text:
        return plain_find_book_to_html(text)

    import re

    parts: list[str] = []
    last = 0
    for match in re.finditer(r"\*\*(.+?)\*\*|\*(.+?)\*", text, flags=re.DOTALL):
        parts.append(escape_html(text[last : match.start()]))
        if match.group(1) is not None:
            parts.append(f"<b>{escape_html(match.group(1))}</b>")
        else:
            parts.append(f"<i>{escape_html(match.group(2))}</i>")
        last = match.end()
    parts.append(escape_html(text[last:]))
    return "".join(parts)


def telegram_parse_mode_for_agent_reply(text: str) -> ParseMode:
    """HTML when find_book links or markdown emphasis is present."""
    if telegram_parse_mode_for_reply(text) == "HTML":
        return "HTML"
    if "**" in text or re.search(r"(?<!\*)\*[^*\n]+\*(?!\*)", text):
        return "HTML"
    return None


def plain_find_book_to_html(text: str) -> str:
    """
    Convert plain find_book output (• Label: url) to Telegram HTML with <a href>.
    Leaves non-link lines as escaped plain text.
    """
    out: list[str] = []
    link_line = re.compile(r"^•\s+([^:]+):\s+(https?://\S+)\s*$")
    for line in text.split("\n"):
        m = link_line.match(line.strip())
        if m:
            label = escape_html(m.group(1).strip())
            url = escape_html_attr(m.group(2).strip())
            out.append(f"• <a href=\"{url}\">{label}</a>")
        elif line.strip():
            out.append(escape_html(line))
        else:
            out.append("")
    return "\n".join(out)
