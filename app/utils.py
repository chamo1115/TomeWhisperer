"""Amazon affiliate link helper (placeholder — see app/purchase_links.py for Tavily hook)."""

from __future__ import annotations

import os


def amazon_link(isbn13: str | None, title: str | None = None) -> str:
    tag = os.getenv("AMAZON_AFFILIATE_TAG", "")
    if isbn13 and isbn13.strip():
        base = f"https://www.amazon.com/dp/{isbn13.strip()}"
    elif title:
        from urllib.parse import quote_plus

        base = f"https://www.amazon.com/s?k={quote_plus(title)}"
    else:
        return "https://www.amazon.com"
    if tag:
        sep = "&" if "?" in base else "?"
        return f"{base}{sep}tag={tag}"
    return base
