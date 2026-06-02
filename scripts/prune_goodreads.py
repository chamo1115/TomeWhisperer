#!/usr/bin/env python3
"""
Stream-parse UCSD goodreads_books.json (JSONL) and write a slim catalog.

Does NOT load the full file into memory or pandas — processes one line at a time.

Filter strategy (defaults):
  - Require book_id + title
  - Description >= 45 chars OR ratings_count >= 500 (popular bypass)
  - avg_rating >= 3.0, ratings_count >= 25
  - language_code kept on row; --english-only keeps eng + blank, drops tagged non-English
  - similar_books: Goodreads graph IDs for later rec boost (orphans resolved at query time)
  - Weighted reservoir sample to --max-books (default 80k, --sample-by popularity)

Example:
  python scripts/prune_goodreads.py \\
    --input data/goodreads_books.json \\
    --authors data/goodreads_book_authors.json \\
    --output data/books_catalog.jsonl \\
    --max-books 80000

Then load into SQLite:
  python scripts/init_db.py --jsonl data/books_catalog.jsonl
"""

from __future__ import annotations

import argparse
import gzip
import heapq
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Shelves that are user behavior, not genre/topic
ENGLISH_LANG_CODES = frozenset({"eng", "en", "en-us", "en-gb", "en-ca", "en-au"})

SKIP_SHELVES = frozenset(
    {
        "to-read",
        "currently-reading",
        "owned",
        "owned-books",
        "books-i-own",
        "i-own",
        "my-library",
        "library",
        "ebook",
        "e-books",
        "kindle",
        "default",
        "favorites",
        "wish-list",
        "my-wish-list",
        "to-buy",
        "audio",
        "audiobook",
        "audiobooks",
    }
)


def _parse_line(raw: str) -> dict | None:
    line = raw.strip()
    if not line:
        return None
    # Some exports prefix the first line with a stray "b" (bytes repr artifact)
    if line.startswith("b{") and line[1] == "{":
        line = line[1:]
    try:
        return json.loads(line)
    except json.JSONDecodeError:
        return None


def _safe_float(val) -> float | None:
    try:
        return float(val) if val not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _safe_int(val) -> int | None:
    try:
        return int(float(val)) if val not in (None, "") else None
    except (TypeError, ValueError):
        return None


def genres_from_shelves(shelves: list[dict] | None, top_n: int = 8) -> str:
    if not shelves:
        return ""
    ranked: list[tuple[int, str]] = []
    for item in shelves:
        name = (item.get("name") or "").strip().lower()
        if not name or name in SKIP_SHELVES:
            continue
        try:
            count = int(item.get("count") or 0)
        except (TypeError, ValueError):
            count = 0
        ranked.append((count, name))
    ranked.sort(reverse=True)
    seen: set[str] = set()
    tags: list[str] = []
    for _, name in ranked:
        if name in seen:
            continue
        seen.add(name)
        tags.append(name)
        if len(tags) >= top_n:
            break
    return ",".join(tags)


def primary_bucket(genres: str) -> str:
    if not genres:
        return "unknown"
    return genres.split(",")[0]


def parse_similar_books(raw: list | None) -> list[int]:
    """Goodreads 'similar_books' edges as integer book_ids (may include pruned-out IDs)."""
    if not raw:
        return []
    ids: list[int] = []
    for item in raw:
        bid = _safe_int(item)
        if bid is not None:
            ids.append(bid)
    return ids


def author_name(record: dict, author_map: dict[str, str]) -> str:
    authors = record.get("authors") or []
    names: list[str] = []
    for a in authors:
        if not isinstance(a, dict):
            continue
        if a.get("name"):
            names.append(str(a["name"]).strip())
            continue
        aid = str(a.get("author_id") or "").strip()
        if aid and aid in author_map:
            names.append(author_map[aid])
    return ", ".join(names) if names else "Unknown"


def slim_book(record: dict, author_map: dict[str, str]) -> dict:
    book_id = _safe_int(record.get("book_id"))
    desc = (record.get("description") or "").strip()
    isbn13 = (record.get("isbn13") or record.get("isbn") or "").strip() or None
    genres = genres_from_shelves(record.get("popular_shelves"))
    return {
        "book_id": book_id,
        "goodreads_id": book_id,
        "title": (record.get("title") or record.get("title_without_series") or "").strip(),
        "author": author_name(record, author_map),
        "isbn13": isbn13,
        "genres": genres or None,
        "avg_rating": _safe_float(record.get("average_rating")),
        "ratings_count": _safe_int(record.get("ratings_count")),
        "page_count": _safe_int(record.get("num_pages")),
        "language_code": (record.get("language_code") or "").strip().lower() or None,
        "description": desc or None,
        "similar_books": parse_similar_books(record.get("similar_books")),
        "genre_bucket": primary_bucket(genres),
    }


def passes_description_filter(
    book: dict,
    *,
    min_description_len: int,
    popular_ratings_threshold: int,
) -> bool:
    """Keep if enough text for embeddings, or clearly popular (short/empty blurb OK)."""
    desc = book.get("description") or ""
    if len(desc) >= min_description_len:
        return True
    if popular_ratings_threshold > 0 and (book.get("ratings_count") or 0) >= popular_ratings_threshold:
        return True
    return False


def passes_filters(
    book: dict,
    *,
    min_description_len: int,
    popular_ratings_threshold: int,
    min_rating: float | None,
    min_ratings_count: int,
    languages: set[str] | None,
    english_only: bool,
) -> bool:
    if not book["book_id"] or not book["title"]:
        return False
    if not passes_description_filter(
        book,
        min_description_len=min_description_len,
        popular_ratings_threshold=popular_ratings_threshold,
    ):
        return False
    rating = book.get("avg_rating")
    if min_rating is not None and rating is not None and rating < min_rating:
        return False
    count = book.get("ratings_count") or 0
    if count < min_ratings_count:
        return False
    lang = book.get("language_code") or ""
    if languages and lang and lang not in languages:
        return False
    # Keep English-tagged and blank language_code; drop only clear non-English tags.
    if english_only and lang and lang not in ENGLISH_LANG_CODES:
        return False
    return True


def load_author_map(path: Path | None) -> dict[str, str]:
    if not path or not path.exists():
        return {}
    print(f"Loading author names from {path.name}...")
    author_map: dict[str, str] = {}
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", errors="replace") as f:
        for raw in f:
            rec = _parse_line(raw)
            if not rec:
                continue
            aid = str(rec.get("author_id") or "").strip()
            name = (rec.get("name") or "").strip()
            if aid and name:
                author_map[aid] = name
    print(f"  {len(author_map):,} authors loaded")
    return author_map


def iter_books(input_path: Path, author_map: dict[str, str]):
    with input_path.open(encoding="utf-8", errors="replace") as f:
        for lineno, raw in enumerate(f, 1):
            rec = _parse_line(raw)
            if rec is None:
                continue
            yield lineno, slim_book(rec, author_map)


def popularity_weight(book: dict) -> float:
    """Higher = more famous/trusted: avg_rating * log1p(ratings_count)."""
    rating = book.get("avg_rating")
    if rating is None:
        rating = 3.0
    count = book.get("ratings_count") or 0
    return max(rating * math.log1p(count), 1e-6)


class Reservoir:
    """Fixed-size uniform random sample over a stream (Algorithm R)."""

    def __init__(self, max_books: int, seed: int = 42):
        self.max_books = max_books
        self.rng = random.Random(seed)
        self.items: list[dict] = []
        self.seen = 0

    def offer(self, book: dict) -> None:
        self.seen += 1
        if len(self.items) < self.max_books:
            self.items.append(book)
            return
        j = self.rng.randint(0, self.seen - 1)
        if j < self.max_books:
            self.items[j] = book

    def finalize(self) -> list[dict]:
        return self.items


class WeightedReservoir:
    """Weighted reservoir (Efraimidis–Spirakis): favors high popularity_weight."""

    def __init__(self, max_books: int, seed: int = 42):
        self.max_books = max_books
        self.rng = random.Random(seed)
        # Min-heap on key; keep the k largest keys (root = smallest kept)
        self.heap: list[tuple[float, int, dict]] = []
        self.tie = 0
        self.seen = 0

    def offer(self, book: dict) -> None:
        self.seen += 1
        weight = popularity_weight(book)
        key = self.rng.random() ** (1.0 / weight)
        self.tie += 1
        if len(self.heap) < self.max_books:
            heapq.heappush(self.heap, (key, self.tie, book))
            return
        if key > self.heap[0][0]:
            heapq.heapreplace(self.heap, (key, self.tie, book))

    def finalize(self) -> list[dict]:
        return [book for _, _, book in self.heap]


def make_sampler(sample_by: str, max_books: int, seed: int) -> Reservoir | WeightedReservoir:
    if sample_by == "popularity":
        return WeightedReservoir(max_books, seed=seed)
    if sample_by == "random":
        return Reservoir(max_books, seed=seed)
    raise ValueError(f"Unknown sample-by mode: {sample_by}")


def run_prune(args: argparse.Namespace) -> None:
    input_path: Path = args.input
    output_path: Path = args.output
    author_map = load_author_map(args.authors)

    languages: set[str] | None = None
    if args.languages:
        languages = {x.strip().lower() for x in args.languages.split(",") if x.strip()}

    if not args.max_books:
        # Pass-through mode: write every row that passes filters
        kept = 0
        scanned = 0
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as out:
            for lineno, book in iter_books(input_path, author_map):
                scanned += 1
                if not passes_filters(
                    book,
                    min_description_len=args.min_description_len,
                    popular_ratings_threshold=args.popular_ratings_threshold,
                    min_rating=args.min_rating,
                    min_ratings_count=args.min_ratings_count,
                    languages=languages,
                    english_only=args.english_only,
                ):
                    continue
                out.write(json.dumps(book, ensure_ascii=False) + "\n")
                kept += 1
                if args.limit_scan and scanned >= args.limit_scan:
                    break
                if lineno % 100_000 == 0:
                    print(f"  scanned {lineno:,} — kept {kept:,}")
        print(f"Done: kept {kept:,} / scanned {scanned:,} → {output_path}")
        return

    sampler = make_sampler(args.sample_by, args.max_books, args.seed)
    print(f"Sampling mode: {args.sample_by} (cap {args.max_books:,})")
    scanned = 0
    eligible = 0
    for lineno, book in iter_books(input_path, author_map):
        scanned += 1
        if not passes_filters(
            book,
            min_description_len=args.min_description_len,
            popular_ratings_threshold=args.popular_ratings_threshold,
            min_rating=args.min_rating,
            min_ratings_count=args.min_ratings_count,
            languages=languages,
            english_only=args.english_only,
        ):
            continue
        eligible += 1
        sampler.offer(book)
        if args.limit_scan and scanned >= args.limit_scan:
            break
        if lineno % 100_000 == 0:
            print(f"  scanned {lineno:,} — eligible {eligible:,}")

    final = sampler.finalize()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as out:
        for book in final:
            out.write(json.dumps(book, ensure_ascii=False) + "\n")

    counts = sorted((b.get("ratings_count") or 0) for b in final)
    ratings = sorted((b.get("avg_rating") or 0) for b in final)
    mid = len(final) // 2
    print(f"Done: {len(final):,} books (eligible {eligible:,} / scanned {scanned:,}) → {output_path}")
    if final:
        print(
            f"  median ratings_count={counts[mid]:,}, median avg_rating={ratings[mid]:.2f} "
            f"(min count={counts[0]:,}, max count={counts[-1]:,})"
        )
    if author_map:
        unknown = sum(1 for b in final if b.get("author") == "Unknown")
        print(f"  authors resolved: {len(final) - unknown:,} / {len(final):,} (Unknown: {unknown:,})")
    else:
        print("  Tip: pass --authors goodreads_book_authors.json.gz to fill author names.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Stream-prune UCSD Goodreads JSONL catalog")
    parser.add_argument(
        "--input",
        type=Path,
        default=ROOT / "data" / "goodreads_books.json",
        help="JSONL file (one book JSON object per line)",
    )
    parser.add_argument(
        "--authors",
        type=Path,
        default=ROOT / "data" / "goodreads_book_authors.json",
        help="goodreads_book_authors.json(.gz) for author_id → name",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "data" / "books_catalog.jsonl",
        help="Slim JSONL output",
    )
    parser.add_argument("--max-books", type=int, default=80_000, help="Cap catalog size (0 = no cap)")
    parser.add_argument(
        "--min-description-len",
        type=int,
        default=45,
        help="Min description chars unless popular bypass applies",
    )
    parser.add_argument(
        "--popular-ratings-threshold",
        type=int,
        default=500,
        help="Keep books below min description if ratings_count >= this (0 = disable)",
    )
    parser.add_argument("--min-rating", type=float, default=3.0, help="Drop below this avg (None to skip)")
    parser.add_argument("--min-ratings-count", type=int, default=25)
    parser.add_argument(
        "--english-only",
        action="store_true",
        help="Drop rows with a non-English language_code; keep English-tagged and blank",
    )
    parser.add_argument("--languages", type=str, default="", help="Comma list e.g. eng,spa")
    parser.add_argument(
        "--sample-by",
        choices=("popularity", "random"),
        default="popularity",
        help="How to cap at --max-books: popularity=weighted by rating*log(count)",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--limit-scan", type=int, default=0, help="Debug: stop after N lines")
    args = parser.parse_args()
    if args.min_rating is not None and args.min_rating < 0:
        args.min_rating = None

    if not args.input.exists():
        raise SystemExit(f"Input not found: {args.input}")

    run_prune(args)


if __name__ == "__main__":
    main()
