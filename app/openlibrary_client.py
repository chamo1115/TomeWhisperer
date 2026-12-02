"""Minimal Open Library HTTP client for M1.75 ingest."""

from __future__ import annotations

import os
import re
import time
from typing import Any

import httpx

from app.author_normalize import normalize_author_field
from app.catalog_text_hygiene import sanitize_catalog_row
from app.subject_clean import clean_subjects_field, strip_spam_description

SEARCH_URL = "https://openlibrary.org/search.json"
OL_JSON_URL = "https://openlibrary.org{path}.json"
USER_AGENT = "TomeWhisperer/0.1 (catalog-ingest; contact: local-dev)"
DEFAULT_OL_TIMEOUT_S = 45.0
OL_CONNECT_ATTEMPTS = 3

# Open Library work ids end in W; edition/book ids end in M (sometimes mis-tagged in search).
_OL_WORK_ID_RE = re.compile(r"^OL\d+W$", re.IGNORECASE)
_OL_EDITION_ID_RE = re.compile(r"^OL\d+M$", re.IGNORECASE)

_FICTION_SUBJECT_HINTS = (
    "fiction",
    "novel",
    "fantasy",
    "science fiction",
    "mystery",
    "thriller",
    "romance",
    "horror",
    "literary",
    "adventure",
)


def _sleep_rate(limit_s: float) -> None:
    if limit_s > 0:
        time.sleep(limit_s)


def ol_http_proxy() -> str:
    """Proxy for OL API — reuse Telegram/VPN SOCKS when direct OL is blocked."""
    for key in ("OL_HTTP_PROXY", "TELEGRAM_HTTP_PROXY", "HTTPS_PROXY", "HTTP_PROXY"):
        value = os.getenv(key, "").strip()
        if value:
            return value
    return ""


def ol_http_client(**kwargs: Any) -> httpx.Client:
    """
    OL HTTP client.

    trust_env=False avoids broken macOS system proxy entries; set OL_HTTP_PROXY
    or TELEGRAM_HTTP_PROXY (e.g. socks5://127.0.0.1:1097) when OL times out.
    """
    timeout = kwargs.pop("timeout", DEFAULT_OL_TIMEOUT_S)
    proxy = ol_http_proxy()
    base = {
        "timeout": timeout,
        "headers": {"User-Agent": USER_AGENT},
        "follow_redirects": True,
        "trust_env": False,
    }
    base.update(kwargs)
    if proxy:
        return httpx.Client(proxy=proxy, **base)
    return httpx.Client(**base)


def ol_get(
    client: httpx.Client,
    url: str,
    *,
    attempts: int | None = None,
    **kwargs: Any,
) -> httpx.Response:
    """GET with retries on transient connect/timeouts (VPN split tunnel)."""
    last_exc: Exception | None = None
    n = OL_CONNECT_ATTEMPTS if attempts is None else max(1, int(attempts))
    for attempt in range(n):
        try:
            return client.get(url, **kwargs)
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout) as exc:
            last_exc = exc
            if attempt + 1 >= n:
                break
            time.sleep(2.0 * (2**attempt))
    assert last_exc is not None
    raise last_exc


def extract_ol_description(raw: Any) -> str:
    if raw is None:
        return ""
    if isinstance(raw, str):
        return raw.strip()
    if isinstance(raw, dict):
        return str(raw.get("value") or "").strip()
    return ""


def is_valid_work_key(work_key: str) -> bool:
    """True when path is /works/OL…W (not an edition id under /works/)."""
    if not work_key or not work_key.startswith("/works/"):
        return False
    ol_id = work_key.rsplit("/", 1)[-1]
    return bool(_OL_WORK_ID_RE.match(ol_id))


def normalize_work_key(key: str) -> str:
    key = (key or "").strip()
    if not key:
        return ""
    if key.startswith("/works/"):
        ol_id = key.rsplit("/", 1)[-1]
        if _OL_EDITION_ID_RE.match(ol_id):
            return f"/books/{ol_id}"
        if is_valid_work_key(key):
            return key
        return ""
    if key.startswith("/books/"):
        return key
    if key.startswith("OL") and key.endswith("W"):
        return f"/works/{key}"
    if key.startswith("OL") and key.endswith("M"):
        return f"/books/{key}"
    return key


def resolve_work_key(client: httpx.Client, path_key: str) -> str | None:
    """
    Return a canonical /works/OL…W key.
    Search sometimes returns /works/OL…M; OL 301s to /books/… — follow and read works[].
    """
    path_key = (path_key or "").strip()
    if is_valid_work_key(path_key):
        return path_key

    edition_path = path_key
    if path_key.startswith("/works/"):
        ol_id = path_key.rsplit("/", 1)[-1]
        if _OL_EDITION_ID_RE.match(ol_id):
            edition_path = f"/books/{ol_id}"
        else:
            return None
    elif not path_key.startswith("/books/"):
        return None

    url = OL_JSON_URL.format(path=edition_path)
    resp = ol_get(client, url)
    if resp.status_code == 404:
        return None
    if resp.status_code >= 400:
        return None
    try:
        edition = resp.json()
    except Exception:
        return None

    works = edition.get("works") or []
    for item in works:
        if isinstance(item, dict):
            wk = normalize_work_key(str(item.get("key") or ""))
        else:
            wk = normalize_work_key(str(item))
        if is_valid_work_key(wk):
            return wk
    return None


def is_english_doc(doc: dict[str, Any]) -> bool:
    langs = doc.get("language") or []
    if isinstance(langs, str):
        langs = [langs]
    langs_lower = {str(x).lower() for x in langs}
    if "eng" in langs_lower or "en" in langs_lower:
        return True
    # Search often omits language; allow if no language listed (filtered later on work)
    return not langs_lower


def looks_like_fiction(doc: dict[str, Any]) -> bool:
    subjects = doc.get("subject") or []
    if isinstance(subjects, str):
        subjects = [subjects]
    blob = " ".join(str(s).lower() for s in subjects)
    if any(hint in blob for hint in _FICTION_SUBJECT_HINTS):
        return True
    # Search query already targets fiction; keep rows with edition_count
    return bool(doc.get("edition_count"))


def pick_isbn13(isbns: list[str] | None) -> str | None:
    """Prefer a checksum-valid English-registration ISBN-13 when OL lists many.

    Open Library work docs often mix DE/FR/JP edition ISBNs with English ones.
    Taking the first 13-digit string pinned German covers (e.g. Overstory).
    """
    if not isbns:
        return None
    from app.covers import isbn_checksum_valid, isbn_likely_english

    candidates: list[str] = []
    for raw in isbns:
        digits = re.sub(r"\D", "", str(raw))
        if len(digits) == 13 and isbn_checksum_valid(digits):
            candidates.append(digits)
    if not candidates:
        return None
    for digits in candidates:
        if isbn_likely_english(digits) is True:
            return digits
    # No clear English registration group — skip rather than lock a DE/FR ISBN.
    for digits in candidates:
        if isbn_likely_english(digits) is not False:
            return digits
    return None


def doc_to_seed_row(doc: dict[str, Any]) -> dict[str, Any] | None:
    work_key = normalize_work_key(str(doc.get("key") or ""))
    if not work_key:
        return None
    if not (work_key.startswith("/works/") or work_key.startswith("/books/")):
        return None
    if not is_english_doc(doc) and doc.get("language"):
        return None
    if not looks_like_fiction(doc):
        return None

    title = (doc.get("title") or "").strip()
    if not title:
        return None

    authors = doc.get("author_name") or []
    if isinstance(authors, str):
        authors = [authors]
    author = normalize_author_field(authors)

    year = doc.get("first_publish_year")
    try:
        first_publish_year = int(year) if year is not None else None
    except (TypeError, ValueError):
        first_publish_year = None

    rating = doc.get("ratings_average")
    try:
        avg_rating = float(rating) if rating is not None else None
    except (TypeError, ValueError):
        avg_rating = None

    cleaned_subjects = clean_subjects_field(doc.get("subject"))

    return {
        "ol_work_key": work_key,
        "title": title,
        "author": author,
        "isbn13": pick_isbn13(doc.get("isbn")),
        "genres": cleaned_subjects,
        "subjects": cleaned_subjects,
        "avg_rating": avg_rating,
        "first_publish_year": first_publish_year,
        "source": "openlibrary",
        "source_id": work_key,
        "search_doc": doc,
    }


def doc_to_shelf_seed_row(doc: dict[str, Any]) -> dict[str, Any] | None:
    """Seed row from OL search — no fiction-only filter (shelf / playtest ingest)."""
    work_key = normalize_work_key(str(doc.get("key") or ""))
    if not work_key:
        return None
    if not (work_key.startswith("/works/") or work_key.startswith("/books/")):
        return None

    title = (doc.get("title") or "").strip()
    if not title:
        return None

    authors = doc.get("author_name") or []
    if isinstance(authors, str):
        authors = [authors]
    author = normalize_author_field(authors)

    year = doc.get("first_publish_year")
    try:
        first_publish_year = int(year) if year is not None else None
    except (TypeError, ValueError):
        first_publish_year = None

    rating = doc.get("ratings_average")
    try:
        avg_rating = float(rating) if rating is not None else None
    except (TypeError, ValueError):
        avg_rating = None

    cleaned_subjects = clean_subjects_field(doc.get("subject"))

    return {
        "ol_work_key": work_key,
        "title": title,
        "author": author,
        "isbn13": pick_isbn13(doc.get("isbn")),
        "genres": cleaned_subjects,
        "subjects": cleaned_subjects,
        "avg_rating": avg_rating,
        "first_publish_year": first_publish_year,
        "source": "openlibrary",
        "source_id": work_key,
        "search_doc": doc,
    }


def search_works_by_title_author(
    title: str,
    author: str | None = None,
    *,
    limit: int = 12,
    rate_limit_s: float = 0.2,
) -> list[dict[str, Any]]:
    """Search OL for a specific title (optionally author) — one seed row per work."""
    title = (title or "").strip()
    if not title:
        return []

    query = title
    if author and str(author).strip() and str(author).strip().lower() != "unknown":
        query = f"{title} {author.strip()}"

    seen: set[str] = set()
    rows: list[dict[str, Any]] = []

    with ol_http_client() as client:
        params: dict[str, Any] = {
            "q": query,
            "language": "eng",
            "limit": max(limit, 8),
            "fields": "key,title,author_name,first_publish_year,isbn,language,subject,"
            "ratings_average,edition_count",
        }
        resp = ol_get(client, SEARCH_URL, params=params)
        resp.raise_for_status()
        docs = resp.json().get("docs") or []

        for doc in docs:
            seed = doc_to_shelf_seed_row(doc)
            if not seed:
                continue
            wk = seed["ol_work_key"]
            if wk in seen:
                continue
            seen.add(wk)
            enriched = enrich_work(client, seed, rate_limit_s)
            rows.append(enriched)
            if len(rows) >= limit:
                break

    return rows


def search_fiction_works(
    *,
    max_works: int,
    min_year: int | None,
    page_size: int = 100,
    rate_limit_s: float = 0.2,
) -> list[dict[str, Any]]:
    """Paginate OL search for English fiction works (one row per work)."""
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    offset = 0

    with ol_http_client() as client:
        while len(rows) < max_works:
            params: dict[str, Any] = {
                "q": "subject:fiction",
                "language": "eng",
                "limit": page_size,
                "offset": offset,
                "fields": "key,title,author_name,first_publish_year,isbn,language,subject,"
                "ratings_average,edition_count",
            }
            resp = ol_get(client, SEARCH_URL, params=params)
            resp.raise_for_status()
            payload = resp.json()
            docs = payload.get("docs") or []
            if not docs:
                break

            for doc in docs:
                if min_year is not None:
                    y = doc.get("first_publish_year")
                    try:
                        if y is not None and int(y) < min_year:
                            continue
                    except (TypeError, ValueError):
                        pass

                seed = doc_to_seed_row(doc)
                if not seed:
                    continue
                wk = seed["ol_work_key"]
                if wk in seen:
                    continue
                seen.add(wk)
                rows.append(seed)
                if len(rows) >= max_works:
                    break

            offset += page_size
            num_found = int(payload.get("numFound") or 0)
            if offset >= num_found:
                break
            _sleep_rate(rate_limit_s)

    return rows


def enrich_work(client: httpx.Client, seed: dict[str, Any], rate_limit_s: float) -> dict[str, Any]:
    """Fetch work JSON and merge description/subjects into seed row."""
    seed = dict(seed)
    work_key = resolve_work_key(client, seed["ol_work_key"])
    if not work_key:
        return seed
    seed["ol_work_key"] = work_key
    seed["source_id"] = work_key

    url = OL_JSON_URL.format(path=work_key)
    resp = ol_get(client, url)
    _sleep_rate(rate_limit_s)
    if resp.status_code >= 400:
        return seed
    try:
        work = resp.json()
    except Exception:
        return seed

    description = extract_ol_description(work.get("description"))
    if not description:
        # Sometimes description lives on excerpts
        excerpts = work.get("excerpts") or []
        if excerpts and isinstance(excerpts[0], dict):
            description = extract_ol_description(excerpts[0].get("text"))

    merged_subjects: list[str] = []
    for raw in (work.get("subjects"), seed.get("subjects"), seed.get("genres")):
        if isinstance(raw, list):
            merged_subjects.extend(str(s).strip() for s in raw if str(s).strip())
        elif isinstance(raw, str) and raw.strip():
            merged_subjects.extend(
                t.strip() for t in raw.split(",") if t.strip()
            )
    cleaned = clean_subjects_field(merged_subjects)

    seed["description"] = strip_spam_description(description) or None
    seed["subjects"] = cleaned
    seed["genres"] = cleaned
    if seed.get("first_publish_year") is None and work.get("first_publish_date"):
        m = re.search(r"(\d{4})", str(work.get("first_publish_date")))
        if m:
            seed["first_publish_year"] = int(m.group(1))
    seed["raw_source_json"] = {"search_doc": seed.pop("search_doc", {}), "work": work}
    return sanitize_catalog_row(seed)
