"""US deep-link builders for the find_book route (M1.69)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote_plus

from app.utils import amazon_link

PROTOTYPE_DISCLAIMER = (
    "Note: This is a prototype — these are search and catalog links only, "
    "and we have no affiliations with the providers listed."
)


@dataclass(frozen=True)
class LinkEntry:
    label: str
    url: str


@dataclass(frozen=True)
class LinkSection:
    heading: str
    links: tuple[LinkEntry, ...]


@dataclass(frozen=True)
class BookAcquisitionTarget:
    title: str
    author: str | None = None
    isbn13: str | None = None
    ol_work_key: str | None = None
    first_publish_year: int | None = None
    in_catalog: bool = False
    book_id: int | None = None


BEST_FIRST_CLICK = "If you have a library card, try Libby first."

FORMAT_NUDGE = (
    "Quick map: ebook → Amazon or Apple Books · "
    "audiobook → Audible or Spotify · free → Libby or Open Library first."
)


def _search_query(title: str, author: str | None = None) -> str:
    title = (title or "").strip()
    author = (author or "").strip()
    if title and author:
        return f"{title} {author}"
    return title


def _valid_isbn13(isbn: str | None) -> str | None:
    if not isbn:
        return None
    digits = re.sub(r"\D", "", str(isbn))
    if len(digits) == 13:
        return digits
    return None


def _valid_ol_work_key(key: str | None) -> str | None:
    if not key:
        return None
    key = str(key).strip()
    if key.startswith("/works/"):
        return key
    if key.startswith("OL") and key.endswith("W"):
        return f"/works/{key}"
    return None


def _tier_url(exact: str | None, search: str, home: str) -> str:
    if exact and exact.startswith("http"):
        return exact
    if search and search.startswith("http"):
        return search
    return home


def libby_url(title: str, author: str | None = None) -> str:
    q = quote_plus(_search_query(title, author))
    return _tier_url(
        None,
        f"https://libbyapp.com/search/library/all?query={q}",
        "https://libbyapp.com",
    )


def open_library_url(title: str, author: str | None = None, ol_work_key: str | None = None) -> str:
    work = _valid_ol_work_key(ol_work_key)
    if work:
        return _tier_url(None, f"https://openlibrary.org{work}", "https://openlibrary.org")
    q = quote_plus(_search_query(title, author))
    return _tier_url(
        None,
        f"https://openlibrary.org/search?q={q}",
        "https://openlibrary.org",
    )


def gutenberg_url(title: str) -> str:
    q = quote_plus((title or "").strip())
    return _tier_url(
        None,
        f"https://www.gutenberg.org/ebooks/search/?query={q}",
        "https://www.gutenberg.org",
    )


def internet_archive_url(title: str, author: str | None = None) -> str:
    q = quote_plus(_search_query(title, author))
    return _tier_url(
        None,
        f"https://archive.org/search?query={q}",
        "https://archive.org",
    )


def apple_books_url(title: str, author: str | None = None) -> str:
    q = quote_plus(_search_query(title, author))
    return _tier_url(
        None,
        f"https://books.apple.com/us/search?term={q}",
        "https://books.apple.com/us/genre/books/id38",
    )


def barnes_noble_url(title: str, author: str | None = None) -> str:
    q = quote_plus(_search_query(title, author))
    return _tier_url(
        None,
        f"https://www.barnesandnoble.com/s/{q}",
        "https://www.barnesandnoble.com",
    )


def audible_url(title: str, author: str | None = None) -> str:
    q = quote_plus(_search_query(title, author))
    return _tier_url(
        None,
        f"https://www.audible.com/search?keywords={q}",
        "https://www.audible.com",
    )


def spotify_audiobooks_url(title: str, author: str | None = None) -> str:
    q = quote_plus(_search_query(title, author))
    return _tier_url(
        None,
        f"https://open.spotify.com/search/{q}/audiobooks",
        "https://open.spotify.com/genre/audiobooks-web-player",
    )


def target_from_book_dict(book: dict[str, Any], *, in_catalog: bool = True) -> BookAcquisitionTarget:
    year = book.get("first_publish_year")
    try:
        year_int = int(year) if year is not None else None
    except (TypeError, ValueError):
        year_int = None
    return BookAcquisitionTarget(
        title=(book.get("title") or "").strip() or "Unknown title",
        author=(book.get("author") or "").strip() or None,
        isbn13=_valid_isbn13(book.get("isbn13")),
        ol_work_key=book.get("ol_work_key"),
        first_publish_year=year_int,
        in_catalog=in_catalog,
        book_id=int(book["id"]) if book.get("id") is not None else None,
    )


def is_likely_public_domain(first_publish_year: int | None) -> bool:
    return first_publish_year is not None and first_publish_year < 1929


def build_acquisition_sections(target: BookAcquisitionTarget) -> tuple[LinkSection, ...]:
    title = target.title
    author = target.author
    isbn = _valid_isbn13(target.isbn13)

    free_links: list[LinkEntry] = [
        LinkEntry("Libby", libby_url(title, author)),
        LinkEntry(
            "Open Library",
            open_library_url(title, author, target.ol_work_key),
        ),
        LinkEntry("Project Gutenberg", gutenberg_url(title)),
    ]
    if is_likely_public_domain(target.first_publish_year):
        free_links.append(
            LinkEntry("Internet Archive", internet_archive_url(title, author))
        )

    free = LinkSection(heading="Free / library", links=tuple(free_links))
    buy = LinkSection(
        heading="Buy / ebooks",
        links=(
            LinkEntry("Amazon / Kindle", amazon_link(isbn, _search_query(title, author))),
            LinkEntry("Apple Books", apple_books_url(title, author)),
            LinkEntry("Barnes & Noble", barnes_noble_url(title, author)),
        ),
    )
    audio = LinkSection(
        heading="Audiobooks",
        links=(
            LinkEntry("Audible", audible_url(title, author)),
            LinkEntry("Spotify Audiobooks", spotify_audiobooks_url(title, author)),
            LinkEntry("Apple Books (audio)", apple_books_url(title, author)),
        ),
    )
    return (free, buy, audio)


def public_domain_callout(target: BookAcquisitionTarget) -> str | None:
    if is_likely_public_domain(target.first_publish_year):
        return (
            "This looks like a public-domain classic — "
            "try Project Gutenberg before buying."
        )
    return None


def find_book_follow_ups(target: BookAcquisitionTarget) -> tuple[str, str]:
    title = target.title
    want_line = (
        f'Want me to save it to your want list? '
        f'Say add "{title}" to my want list.'
    )
    rec_line = (
        f"Want recommendations in the same vein? "
        f'Try something like "{title}".'
    )
    return want_line, rec_line


def build_shareable_snippet(target: BookAcquisitionTarget) -> str:
    author_bit = f" by {target.author}" if target.author else ""
    lines = [f"Where to find {target.title}{author_bit}:", ""]
    for section in build_acquisition_sections(target):
        for entry in section.links:
            lines.append(f"{entry.label}: {entry.url}")
    return "\n".join(lines)


def format_find_book_reply(
    target: BookAcquisitionTarget,
    *,
    next_ordinal_hint: int | None = None,
) -> str:
    author_bit = f" by {target.author}" if target.author else ""
    lines = [f"Here's where to look for {target.title}{author_bit}:", ""]

    if not target.in_catalog:
        lines.append(
            "I don't have this title in my catalog yet — "
            "these links use the name you gave me."
        )
        lines.append("")

    lines.append(BEST_FIRST_CLICK)
    lines.append("")

    pd = public_domain_callout(target)
    if pd:
        lines.append(pd)
        lines.append("")

    for section in build_acquisition_sections(target):
        lines.append(section.heading)
        for entry in section.links:
            lines.append(f"• {entry.label}: {entry.url}")
        lines.append("")

    lines.append(FORMAT_NUDGE)
    lines.append("")
    lines.append(
        "Pages may show several editions — pick the one that matches what you want."
    )
    lines.append("")

    want_line, rec_line = find_book_follow_ups(target)
    lines.append(want_line)
    lines.append(rec_line)
    if next_ordinal_hint is not None:
        lines.append(f"Want the next pick? Say help me find #{next_ordinal_hint}.")
    lines.append("")
    lines.append(PROTOTYPE_DISCLAIMER)
    return "\n".join(lines).strip()
