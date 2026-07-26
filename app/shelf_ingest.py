"""Shelf catalog ingest helpers (playtest / personal list enrichment)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ShelfEntry:
    title: str
    author: str | None
    book_id: int | None = None
    sources: set[str] = field(default_factory=set)


def author_or_none(raw: str | None) -> str | None:
    text = (raw or "").strip()
    if not text or text.lower() == "unknown":
        return None
    return text


def catalog_is_enriched(book: dict) -> bool:
    blob = str(book.get("search_text_blob") or "").strip()
    pitch = str(book.get("llm_pitch_snippet") or "").strip()
    return bool(blob or pitch)


# Common shelf typos / alt titles → local catalog + Goodreads search.
SHELF_TITLE_ALIASES: dict[str, tuple[str, str | None]] = {
    "anna kanerina": ("Anna Karenina", "Leo Tolstoy"),
    "art of war": ("The Art of War", "Sun Tzu"),
    "davincii code": ("The Da Vinci Code", "Dan Brown"),
    "noted from underground": ("Notes from Underground", "Fyodor Dostoevsky"),
    "notes from underground": ("Notes from Underground", "Fyodor Dostoevsky"),
    "brothers karamazov": ("The Brothers Karamazov", "Fyodor Dostoevsky"),
    "el amor en los tiempos del colera": (
        "Love in the Time of Cholera",
        "Gabriel Garcia Marquez",
    ),
    "the subtle art of not giving a fuck": (
        "The Subtle Art of Not Giving a F*ck",
        "Mark Manson",
    ),
    "designing data intensive applications": (
        "Designing Data-Intensive Applications",
        "Martin Kleppmann",
    ),
    "at the existentialist cafe": (
        "At the Existentialist Café",
        "Sarah Bakewell",
    ),
    "ai engineering": (
        "AI Engineering: Building Applications with Foundation Models",
        "Chip Huyen",
    ),
    "bolivar: american liberator": (
        "Bolívar: American Liberator",
        "Marie Arana",
    ),
    "chip war": (
        "Chip War: The Fight for the World's Most Critical Technology",
        "Chris Miller",
    ),
    "deep learning": (
        "Deep Learning: A Hands-On Introduction",
        "John D. Kelleher",
    ),
    "the genius biographies": ("Leonardo da Vinci", "Walter Isaacson"),
    "how big things get done": ("How Big Things Get Done", "Bent Flyvbjerg"),
    "the world for sale": ("The World for Sale", "Javier Blas"),
    "why fish don't exist": ("Why Fish Don't Exist", "Lulu Miller"),
    "material world": ("Material World", "Ed Conway"),
    "man's search for meaning": ("Man's Search for Meaning", "Viktor E. Frankl"),
    "the alchemist": ("The Alchemist", "Paulo Coelho"),
    "sophie's world": ("Sophie's World", "Jostein Gaarder"),
    "frankenstein": ("Frankenstein", "Mary Shelley"),
    "the $100 startup": ("The $100 Startup", "Chris Guillebeau"),
    "understanding deep learning": ("Understanding Deep Learning", "Simon J.D. Prince"),
    "a brief history of time": ("A Brief History of Time", "Stephen Hawking"),
    "zero to one": ("Zero to One", "Peter Thiel"),
    "the lean startup": ("The Lean Startup", "Eric Ries"),
    "blue ocean strategy": ("Blue Ocean Strategy", "W. Chan Kim"),
    "the mom test": ("The Mom Test", "Rob Fitzpatrick"),
    "why we sleep": ("Why We Sleep", "Matthew Walker"),
    "sapiens: a brief history of humankind": (
        "Sapiens: A Brief History of Humankind",
        "Yuval Noah Harari",
    ),
    "homo deus: a brief history of tomorrow": (
        "Homo Deus: A Brief History of Tomorrow",
        "Yuval Noah Harari",
    ),
}


def _normalize_shelf_text(text: str) -> str:
    """Normalize curly quotes/apostrophes so shelf titles match Goodreads ASCII."""
    return (
        (text or "")
        .replace("\u00a0", " ")
        .replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2013", "-")
        .replace("\u2014", "-")
    )


def search_title_author_for_entry(entry: ShelfEntry) -> tuple[str, str | None]:
    """Title/author to use for catalog/OL/Goodreads search (alias-corrected)."""
    title = _normalize_shelf_text(entry.title or "").strip()
    key = title.lower()
    if key in SHELF_TITLE_ALIASES:
        return SHELF_TITLE_ALIASES[key]
    author = _normalize_shelf_text(entry.author) if entry.author else None
    if author and "hawkings" in author.lower():
        author = author.replace("Hawkings", "Hawking").replace("hawkings", "Hawking")
    if author and "dostoyevsky" in author.lower():
        author = (
            author.replace("Dostoyevsky", "Dostoevsky").replace("dostoyevsky", "Dostoevsky")
        )
    if author and "sun tau" in author.lower():
        author = "Sun Tzu"
    if author and "theil" in author.lower() and "thiel" not in author.lower():
        author = author.replace("Theil", "Thiel").replace("theil", "Thiel")
    if author and "paolo coelho" in author.lower():
        author = "Paulo Coelho"
    if author and "mary shelby" in author.lower():
        author = "Mary Shelley"
    if author and "josteen" in author.lower():
        author = author.replace("Josteen", "Jostein").replace("josteen", "Jostein")
        author = author.replace("Gardner", "Gaarder").replace("gardner", "Gaarder")
    if author and "herman hesse" in author.lower() and "hermann" not in author.lower():
        author = author.replace("Herman", "Hermann").replace("herman", "Hermann")
    return title, author_or_none(author)


async def resolve_import_catalog_match(
    store: Any,
    title: str,
    author: str | None = None,
) -> dict[str, Any] | None:
    """
    Catalog match for paste/import and batch list writes.

    Applies shelf aliases + author typo fixes, then the same looser local
    matcher used by shelf ingest (subtitle editions, title-only fallback).
    """
    search_title, search_author = search_title_author_for_entry(
        ShelfEntry(title=title, author=author)
    )
    return await find_local_catalog_match(store, search_title, search_author)


def filter_shelf_entries_by_titles(
    entries: list[ShelfEntry], titles_csv: str | None
) -> list[ShelfEntry]:
    """Keep entries whose title contains any comma-separated substring (case-insensitive)."""
    if not titles_csv or not str(titles_csv).strip():
        return entries
    needles = [t.strip().lower() for t in str(titles_csv).split(",") if t.strip()]
    if not needles:
        return entries
    return [
        e
        for e in entries
        if any(n in (e.title or "").lower() for n in needles)
    ]


async def find_local_catalog_match(
    store: Any, title: str, author: str | None
) -> dict[str, Any] | None:
    """
    Resolve a shelf title against books_ol without hitting Open Library.

    Tries author-filtered search, then title-only. Uses the looser shelf
    picker so subtitle editions (Why We Sleep: …) still match.
    """
    from app.book_match import pick_exact_title_match

    matches_author: list[dict[str, Any]] = []
    if author:
        matches_author = await store.search_books_by_title_author(title, author, limit=12)
        best = pick_goodreads_for_shelf(title, matches_author, author)
        if best:
            return best

    matches_title = await store.search_books_by_title_author(title, None, limit=12)
    if not matches_title:
        return None

    best = pick_goodreads_for_shelf(title, matches_title, author)
    if best:
        return best

    # Duplicate exact titles — prefer enriched.
    exact_hits: list[dict[str, Any]] = []
    for book in matches_title:
        if pick_exact_title_match(title, [book]) is not None:
            exact_hits.append(book)
    if not exact_hits:
        for book in matches_title:
            if pick_exact_title_match(f"The {title}", [book]) is not None:
                exact_hits.append(book)
    if not exact_hits:
        return None
    exact_hits.sort(
        key=lambda b: (
            1 if catalog_is_enriched(b) else 0,
            float(b.get("avg_rating") or 0.0),
            int(b.get("id") or 0),
        ),
        reverse=True,
    )
    return exact_hits[0]


def _normalize_author_for_key(author: str | None) -> str:
    return (author or "").strip().lower()


def entry_key(title: str, author: str | None) -> tuple[str, str]:
    from app.list_match_utils import normalize_title_key

    return normalize_title_key(title), _normalize_author_for_key(author)


def goodreads_ol_work_key(goodreads_id: int | str) -> str:
    """Synthetic unique key so GR-sourced rows can live in books_ol."""
    return f"/works/GR{int(goodreads_id)}W"


def goodreads_row_to_ol_seed(row: dict[str, Any]) -> dict[str, Any]:
    """Map a local Goodreads `books` / JSONL row into books_ol / enrich JSONL shape."""
    from datetime import datetime, timezone

    gid = row.get("goodreads_id") or row.get("id") or row.get("book_id")
    if gid is None:
        raise ValueError("Goodreads row missing goodreads_id/id")
    gid_int = int(gid)
    key = goodreads_ol_work_key(gid_int)
    genres = row.get("genres") or ""
    if isinstance(genres, list):
        genres = ", ".join(str(g) for g in genres if g)
    now = datetime.now(timezone.utc).isoformat()
    avg = row.get("avg_rating")
    try:
        avg_f = float(avg) if avg is not None and str(avg).strip() != "" else None
    except (TypeError, ValueError):
        avg_f = None
    pages = row.get("page_count")
    try:
        pages_i = int(pages) if pages is not None and str(pages).strip() != "" else None
    except (TypeError, ValueError):
        pages_i = None
    return {
        "ol_work_key": key,
        "goodreads_id": gid_int,
        "title": (row.get("title") or "Untitled").strip(),
        "author": (row.get("author") or "Unknown").strip() or "Unknown",
        "isbn13": row.get("isbn13"),
        "genres": genres,
        "subjects": genres,
        "avg_rating": avg_f,
        "page_count": pages_i,
        "description": row.get("description"),
        "language_code": row.get("language_code") or "eng",
        "source": "goodreads_local",
        "source_id": str(gid_int),
        "source_priority": 2,
        "ingested_at": now,
        "updated_at": now,
        "raw_source_json": {
            "goodreads_id": gid_int,
            "title": row.get("title"),
            "author": row.get("author"),
        },
    }


def pick_goodreads_for_shelf(
    title: str,
    matches: list[dict[str, Any]],
    author: str | None,
) -> dict[str, Any] | None:
    """
    Looser than pick_best_match for shelving known titles from GR.

    Allows subtitle editions (Why We Sleep: …) and near-tie duplicates
    (multiple Animal Farm rows) when the author/title score is still confident.
    """
    from app.book_match import (
        MIN_CONFIDENT_MATCH_SCORE,
        pick_best_match,
        score_title_match,
        _normalize,
    )

    if not matches:
        return None

    best = pick_best_match(title, matches, author)
    if best:
        return best

    # Prefer author-aware scores before a title-only pick (subtitle editions
    # often fail MIN_TITLE_SCORE_WITH_AUTHOR, and title-only can prefer junk).
    scored = [(score_title_match(title, author, b), b) for b in matches]
    scored.sort(key=lambda pair: pair[0], reverse=True)
    top_score, _ = scored[0]
    qn = _normalize(title)

    if top_score >= MIN_CONFIDENT_MATCH_SCORE:
        peers = [b for s, b in scored if s >= top_score - 1.0]

        def tie_key(book: dict[str, Any]) -> tuple:
            tn = _normalize(book.get("title") or "")
            has_desc = 1 if str(book.get("description") or "").strip() else 0
            return (
                0 if tn == qn else 1,
                0 if tn.startswith(qn) else 1,
                -has_desc,
                len(book.get("title") or ""),
                -float(book.get("avg_rating") or 0.0),
            )

        peers.sort(key=tie_key)
        return peers[0]

    for score, book in scored:
        tn = _normalize(book.get("title") or "")
        if qn and tn.startswith(qn) and score >= 40.0:
            return book

    return pick_best_match(title, matches, None)


async def search_goodreads_books_table(
    store: Any,
    title: str,
    author: str | None = None,
    *,
    limit: int = 12,
) -> list[dict[str, Any]]:
    """Search the Goodreads `books` table (ignores CATALOG_SOURCE / books_ol)."""
    title = (title or "").strip()
    if not title:
        return []
    title_lower = title.lower()
    conditions = ["LOWER(title) LIKE ?"]
    params: list[Any] = [f"%{title_lower}%"]
    if author:
        token = author.split(",")[0].strip().split()[-1]
        if token:
            conditions.append("LOWER(author) LIKE ?")
            params.append(f"%{token.lower()}%")
    where = " AND ".join(conditions)
    sql = f"""
        SELECT id, goodreads_id, title, author, isbn13, genres,
               avg_rating, page_count, description
        FROM books
        WHERE {where}
        ORDER BY
            CASE
                WHEN LOWER(title) = ? THEN 0
                WHEN LOWER(title) LIKE ? THEN 1
                ELSE 2
            END,
            LENGTH(title) ASC,
            avg_rating IS NULL,
            avg_rating DESC
        LIMIT ?
    """
    async with store.connection() as conn:
        cur = await conn.execute(
            sql,
            (*params, title_lower, f"{title_lower}%", limit),
        )
        return [dict(row) for row in await cur.fetchall()]


async def find_goodreads_match(
    store: Any, title: str, author: str | None
) -> dict[str, Any] | None:
    """Resolve shelf title against local Goodreads `books` rows."""
    matches: list[dict[str, Any]] = []
    if author:
        matches = await search_goodreads_books_table(store, title, author, limit=12)
        best = pick_goodreads_for_shelf(title, matches, author)
        if best:
            return best
    matches = await search_goodreads_books_table(store, title, None, limit=12)
    return pick_goodreads_for_shelf(title, matches, author)


def collect_shelf_entries(read_rows: list[dict], want_rows: list[dict]) -> list[ShelfEntry]:
    merged: dict[tuple[str, str], ShelfEntry] = {}

    def add(row: dict, source: str) -> None:
        title = str(row.get("title") or "").strip()
        if not title:
            return
        author = author_or_none(row.get("author"))
        key = entry_key(title, author)
        book_id = row.get("id")
        bid = int(book_id) if book_id is not None else None
        if key not in merged:
            merged[key] = ShelfEntry(title=title, author=author, book_id=bid, sources={source})
            return
        entry = merged[key]
        entry.sources.add(source)
        if bid is not None:
            entry.book_id = bid

    for row in read_rows:
        add(row, "read_catalog" if row.get("id") is not None else "read_custom")
    for row in want_rows:
        add(row, "want_catalog" if row.get("id") is not None else "want_custom")

    return sorted(merged.values(), key=lambda e: e.title.lower())
