"""Open Library Covers API helpers (M1.74.3 / M1.7c.3b).

Store URLs / keys on catalog later — do not download or host image blobs.
``?default=false`` makes missing covers return HTTP 404 instead of a placeholder.

ISBN-derived URLs often 404 even when OL has a cover for the work — prefer
``cover_i`` / edition OLID from search when verifying or looking up.

Cover safety rules:
- Never accept an OL search hit whose title is a different book.
- Prefer English-language editions when choosing among valid matches.
- Do not trust truncated / checksum-invalid ISBNs.
- Do not prefer non-English ISBN covers (e.g. German 978-3…) when a title
  search can find an English edition.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Literal

CoverSize = Literal["S", "M", "L"]

_OL_COVERS = "https://covers.openlibrary.org/b"
_ISBN_DIGITS = re.compile(r"\D+")
_OLID_RE = re.compile(r"^OL\d+[MW]$", re.I)
_COVER_ID_RE = re.compile(r"^\d+$")
# GS1 / ISBN registration groups commonly used for English editions.
_ENGLISH_ISBN_PREFIXES = ("9780", "9781", "9798")
# Common non-English registration groups we should not pin covers to.
_NON_ENGLISH_ISBN_PREFIXES = (
    "9782",  # French
    "9783",  # German
    "9784",  # Japan
    "9785",  # Russia / former USSR
    "9787",  # China
    "97884",  # Spain
    "97885",  # Brazil
    "97888",  # Italy
    "97890",  # Netherlands
    "97891",  # Sweden
)

logger = logging.getLogger(__name__)


def isbn_checksum_valid(digits: str) -> bool:
    """True when ``digits`` is a valid ISBN-10 or ISBN-13 checksum."""
    raw = _ISBN_DIGITS.sub("", str(digits or ""))
    if len(raw) == 13 and raw.isdigit():
        total = sum((int(d) if i % 2 == 0 else int(d) * 3) for i, d in enumerate(raw[:12]))
        check = (10 - (total % 10)) % 10
        return check == int(raw[12])
    if len(raw) == 10:
        body, check_ch = raw[:9], raw[9].upper()
        if not body.isdigit():
            return False
        total = sum(int(d) * (10 - i) for i, d in enumerate(body))
        check = 11 - (total % 11)
        if check == 10:
            expect = "X"
        elif check == 11:
            expect = "0"
        else:
            expect = str(check)
        return check_ch == expect
    return False


def normalize_isbn13(isbn: str | None) -> str | None:
    """Return ISBN-10/13 digits only when length and checksum are valid.

    Truncated ISBN-13 fragments (e.g. ``9780230766``) are rejected so we do not
    pin covers (or OL ISBN searches) to garbage keys.
    """
    if not isbn:
        return None
    digits = _ISBN_DIGITS.sub("", str(isbn))
    if len(digits) == 10:
        # Truncated ISBN-13 often looks like a 10-digit string starting 978/979.
        if digits.startswith(("978", "979")):
            return None
        return digits if isbn_checksum_valid(digits) else None
    if len(digits) == 13:
        return digits if isbn_checksum_valid(digits) else None
    return None


def isbn_likely_english(isbn: str | None) -> bool | None:
    """True/False from ISBN registration group; None when unknown."""
    digits = normalize_isbn13(isbn)
    if not digits:
        raw = _ISBN_DIGITS.sub("", str(isbn or ""))
        digits = raw if len(raw) in {10, 13} else None
    if not digits or len(digits) < 4:
        return None
    if digits.startswith(_ENGLISH_ISBN_PREFIXES):
        return True
    if digits.startswith(_NON_ENGLISH_ISBN_PREFIXES):
        return False
    return None


def is_isbn_cover_url(url: str | None) -> bool:
    raw = (url or "").strip().casefold()
    return "/b/isbn/" in raw or "/isbn/" in raw


def normalize_olid(olid: str | None) -> str | None:
    if not olid:
        return None
    raw = str(olid).strip()
    if raw.startswith("/books/"):
        raw = raw.rsplit("/", 1)[-1]
    if raw.startswith("/works/"):
        # Work keys are not cover ids; covers API wants edition OLID (…M) mostly.
        return None
    if _OLID_RE.match(raw):
        return raw.upper()
    return None


def normalize_cover_id(cover_id: Any) -> str | None:
    if cover_id is None:
        return None
    raw = str(cover_id).strip()
    if _COVER_ID_RE.match(raw):
        return raw
    return None


def openlibrary_cover_url(
    *,
    isbn13: str | None = None,
    olid: str | None = None,
    cover_id: str | int | None = None,
    size: CoverSize = "M",
) -> str | None:
    """Build a Covers API URL, or None when no usable key exists.

    Preference for callers that pass multiple keys: cover_id → edition OLID → ISBN.
    """
    size = size if size in {"S", "M", "L"} else "M"
    cid = normalize_cover_id(cover_id)
    if cid:
        return f"{_OL_COVERS}/id/{cid}-{size}.jpg?default=false"
    ol = normalize_olid(olid)
    if ol:
        return f"{_OL_COVERS}/olid/{ol}-{size}.jpg?default=false"
    isbn = normalize_isbn13(isbn13)
    if isbn:
        return f"{_OL_COVERS}/isbn/{isbn}-{size}.jpg?default=false"
    return None


def resolve_cover_url(book: dict[str, Any] | None, *, size: CoverSize = "M") -> str | None:
    """Prefer a stored cover_url; else derive from cover_id / olid / isbn."""
    if not book:
        return None
    stored = (book.get("cover_url") or "").strip()
    if stored.startswith("http://") or stored.startswith("https://"):
        return stored
    return openlibrary_cover_url(
        cover_id=book.get("cover_id") or book.get("cover_i"),
        olid=book.get("cover_olid") or book.get("olid") or book.get("edition_olid")
        or book.get("cover_edition_key"),
        isbn13=book.get("isbn13") or book.get("isbn"),
        size=size,
    )


def cover_url_reachable(url: str | None, *, timeout: float = 5.0) -> bool:
    """True when OL (or other) cover URL returns an image (not 404 placeholder)."""
    if not url or not url.startswith("http"):
        return False
    try:
        from app.openlibrary_client import ol_get, ol_http_client

        with ol_http_client(timeout=timeout) as client:
            # Single attempt — card UX must not stall on OL outages.
            resp = ol_get(client, url, attempts=1)
            if resp.status_code != 200:
                return False
            ctype = (resp.headers.get("content-type") or "").lower()
            if "image" in ctype:
                return True
            # Some edges omit content-type; accept non-tiny bodies.
            return len(resp.content) > 1000
    except Exception:
        logger.debug("cover probe failed url=%s", url, exc_info=True)
        return False


def _doc_languages(doc: dict[str, Any]) -> list[str]:
    raw = doc.get("language") or doc.get("languages") or []
    if isinstance(raw, str):
        return [raw.casefold()]
    out: list[str] = []
    for item in raw:
        if isinstance(item, str):
            out.append(item.casefold())
        elif isinstance(item, dict):
            key = str(item.get("key") or item.get("code") or "").casefold()
            if key.startswith("/languages/"):
                key = key.rsplit("/", 1)[-1]
            if key:
                out.append(key)
    return out


def _doc_is_english(doc: dict[str, Any]) -> bool:
    """True when doc is English, or language is unknown (OL often omits it)."""
    langs = _doc_languages(doc)
    if not langs:
        return True
    return any(lang in {"eng", "en", "english"} or lang.endswith("/eng") for lang in langs)


def _doc_is_explicitly_non_english(doc: dict[str, Any]) -> bool:
    langs = _doc_languages(doc)
    if not langs:
        return False
    return not any(
        lang in {"eng", "en", "english"} or lang.endswith("/eng") for lang in langs
    )


def _doc_isbn_language_score(doc: dict[str, Any]) -> int:
    """Score ISBNs on a search doc for English preference.

    Returns:
      2 — has at least one likely-English ISBN
      0 — no usable ISBN signal
     -1 — has ISBNs and all usable ones look non-English (Italian/German/…)
    """
    raw = doc.get("isbn") or []
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list) or not raw:
        return 0
    saw_eng = False
    saw_non_eng = False
    for item in raw:
        digits = _ISBN_DIGITS.sub("", str(item or ""))
        if len(digits) not in {10, 13}:
            continue
        verdict = isbn_likely_english(digits)
        if verdict is True:
            saw_eng = True
        elif verdict is False:
            saw_non_eng = True
    if saw_eng:
        return 2
    if saw_non_eng:
        return -1
    return 0


def _primary_author_token(author: str | None) -> str:
    raw = (author or "").strip().casefold()
    if not raw or raw == "unknown":
        return ""
    # First author only; drop trailing roles.
    primary = re.split(r"[,;/]| and ", raw, maxsplit=1)[0].strip()
    parts = [p for p in re.split(r"\s+", primary) if p]
    return parts[-1] if parts else ""


def _author_compatible(query_author: str | None, doc: dict[str, Any]) -> bool:
    needle = _primary_author_token(query_author)
    if not needle or len(needle) < 3:
        return True  # no author constraint
    names = doc.get("author_name") or []
    if isinstance(names, str):
        names = [names]
    blob = " ".join(str(n) for n in names).casefold()
    return needle in blob


def _title_compatible(query_title: str | None, doc_title: str | None) -> bool:
    """Reject clearly different books; allow subtitle / article variants."""
    from app.list_match_utils import title_matches_query

    q = (query_title or "").strip()
    t = (doc_title or "").strip()
    if not q or not t:
        return False
    if title_matches_query(q, t) or title_matches_query(t, q):
        return True
    # Subtitle editions: "Energy and Civilization" vs "…: A History"
    q_core = q.split(":", 1)[0].strip()
    t_core = t.split(":", 1)[0].strip()
    if q_core and t_core and (
        title_matches_query(q_core, t_core) or title_matches_query(t_core, q_core)
    ):
        return True
    return False


def pick_openlibrary_cover_doc(
    docs: list[dict[str, Any]],
    *,
    title: str | None,
    author: str | None = None,
) -> dict[str, Any] | None:
    """Pick the best OL search doc for a cover — never a wrong-title / non-English hit.

    Locked product rule: English covers only — no cover is better than a
    German/French/Italian/etc. edition image.

    Hole we close here: OL often omits ``language`` on search docs while still
    attaching a non-English ``cover_edition_key`` / ISBN list. Prefer docs with
    English ISBNs; reject docs whose only ISBN signal is non-English.
    """
    scored: list[tuple[tuple[int, int, int], dict[str, Any]]] = []
    for doc in docs:
        if not isinstance(doc, dict):
            continue
        if title and not _title_compatible(title, str(doc.get("title") or "")):
            continue
        if not _author_compatible(author, doc):
            continue
        if _doc_is_explicitly_non_english(doc):
            continue
        if not _doc_is_english(doc):
            continue
        isbn_score = _doc_isbn_language_score(doc)
        if isbn_score < 0:
            # Language omitted + only Italian/German/… ISBNs → refuse this cover.
            continue
        cover_i = normalize_cover_id(doc.get("cover_i"))
        edition = normalize_olid(doc.get("cover_edition_key"))
        if not cover_i and not edition:
            continue
        langs = _doc_languages(doc)
        explicit_eng = 1 if langs else 0
        has_cover_i = 1 if cover_i else 0
        scored.append(((isbn_score, explicit_eng, has_cover_i), doc))
    if not scored:
        return None
    scored.sort(key=lambda item: item[0], reverse=True)
    return scored[0][1]


def _keys_from_doc(doc: dict[str, Any]) -> dict[str, str | None]:
    cover_i = normalize_cover_id(doc.get("cover_i"))
    edition = normalize_olid(doc.get("cover_edition_key"))
    if not cover_i and not edition:
        return {}
    return {
        "cover_id": cover_i,
        "cover_olid": edition,
        "cover_url": openlibrary_cover_url(cover_id=cover_i, olid=edition, size="M"),
    }


def lookup_openlibrary_cover_keys(
    *,
    title: str | None,
    author: str | None = None,
    isbn13: str | None = None,
) -> dict[str, str | None]:
    """Resolve cover_i / edition OLID via OL search with title/author guards.

    Prefers English editions. Never returns a cover from a different title
    (e.g. *Energy in World History* for *Energy and Civilization*).
    """
    title = (title or "").strip()
    isbn = normalize_isbn13(isbn13)
    if not title and not isbn:
        return {}
    try:
        from app.openlibrary_client import SEARCH_URL, ol_get, ol_http_client

        query = title
        if author and str(author).strip() and str(author).strip().lower() != "unknown":
            query = f"{title} {author.strip()}" if title else author.strip()

        fields = "key,title,author_name,isbn,cover_i,cover_edition_key,language"
        # Keep cover enrichment patient enough for a good English hit, but
        # still fail closed (no infinite hang) — card UI shows a progress ping.
        with ol_http_client(timeout=12.0) as client:
            docs: list[dict[str, Any]] = []

            # Title search first — more reliable for English cover selection and
            # avoids ISBN→wrong-edition / wrong-sibling artwork.
            if title:
                resp = ol_get(
                    client,
                    SEARCH_URL,
                    attempts=1,
                    params={"q": query, "limit": 8, "fields": fields},
                )
                resp.raise_for_status()
                docs.extend(resp.json().get("docs") or [])

            picked = pick_openlibrary_cover_doc(docs, title=title or None, author=author)
            if picked:
                return _keys_from_doc(picked)

            # ISBN search only when checksum-valid; still require title match when
            # we know the expected title (blocks sibling / wrong-work covers).
            if isbn:
                resp = ol_get(
                    client,
                    SEARCH_URL,
                    attempts=1,
                    params={"isbn": isbn, "limit": 5, "fields": fields},
                )
                resp.raise_for_status()
                isbn_docs = resp.json().get("docs") or []
                picked = pick_openlibrary_cover_doc(
                    isbn_docs, title=title or None, author=author
                )
                if picked:
                    return _keys_from_doc(picked)
                # No title known — accept first ISBN hit with a cover.
                if not title:
                    for doc in isbn_docs:
                        keys = _keys_from_doc(doc)
                        if keys:
                            return keys
    except Exception:
        logger.debug(
            "OL cover lookup failed title=%r author=%r", title, author, exc_info=True
        )
    return {}
