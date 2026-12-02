"""Shelf catalog ingest helpers (playtest / personal list enrichment)."""

from __future__ import annotations

import re
import unicodedata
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
# Keys are matched via `_alias_lookup_key` (accent-folded, punct-stripped).
SHELF_TITLE_ALIASES: dict[str, tuple[str, str | None]] = {
    "lore olympus volume one": ("Lore Olympus: Volume One", "Rachel Smythe"),
    "lore olympus": ("Lore Olympus: Volume One", "Rachel Smythe"),
    "anna kanerina": ("Anna Karenina", "Leo Tolstoy"),
    "anna karenina": ("Anna Karenina", "Leo Tolstoy"),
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
    "at the existent": (
        "At the Existentialist Café",
        "Sarah Bakewell",
    ),
    "ai engineering": (
        "AI Engineering: Building Applications with Foundation Models",
        "Chip Huyen",
    ),
    "with foundation models": (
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
    "lean startup": ("The Lean Startup", "Eric Ries"),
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
    # Photo-OCR fragments / alt titles (local catalog already has canonical rows).
    "energy and a history": (
        "Energy and Civilization: A History",
        "Vaclav Smil",
    ),
    "energy and civilization a history": (
        "Energy and Civilization: A History",
        "Vaclav Smil",
    ),
    "harry potter the prisoner of azkaban": (
        "Harry Potter and the Prisoner of Azkaban",
        "J.K. Rowling",
    ),
    "potter the prisoner of azkaban": (
        "Harry Potter and the Prisoner of Azkaban",
        "J.K. Rowling",
    ),
    "harry potter the chamber of secrets": (
        "Harry Potter and the Chamber of Secrets",
        "J.K. Rowling",
    ),
    "potter the chamber of secrets": (
        "Harry Potter and the Chamber of Secrets",
        "J.K. Rowling",
    ),
    "potter the chamber ge": (
        "Harry Potter and the Chamber of Secrets",
        "J.K. Rowling",
    ),
    "harry potter the philosopher s stone": (
        "Harry Potter and the Philosopher's Stone",
        "J.K. Rowling",
    ),
    "potter the philosopher s stone": (
        "Harry Potter and the Philosopher's Stone",
        "J.K. Rowling",
    ),
    # OCR typos → correct titles (also used once seed rows exist).
    "rochet boys": ("Rocket Boys", "Homer H. Hickam Jr."),
    "rocket boys": ("Rocket Boys", "Homer H. Hickam Jr."),
    "atomic habits": ("Atomic Habits", "James Clear"),
    "algorithms to live by": (
        "Algorithms to Live By",
        "Brian Christian",
    ),
    "into the magic shop": ("Into the Magic Shop", "James R. Doty"),
    "supercommunicators": ("Supercommunicators", "Charles Duhigg"),
    "educated": ("Educated", "Tara Westover"),
    "hands on machine learning with scikit learn keras and tensorflow": (
        "Hands-On Machine Learning with Scikit-Learn, Keras and TensorFlow",
        "Aurélien Géron",
    ),
    "the story of china": ("The Story of China", "Michael Wood"),
    "maoism a global history": ("Maoism: A Global History", "Julia Lovell"),
    "the age of surveillance capitalism": (
        "The Age of Surveillance Capitalism",
        "Shoshana Zuboff",
    ),
    "the age of surveillance capitalism the fight": (
        "The Age of Surveillance Capitalism",
        "Shoshana Zuboff",
    ),
    "how to make money in any market": (
        "How to Make Money in Any Market",
        "Jim Cramer",
    ),
    "how to make money in vny market jim": (
        "How to Make Money in Any Market",
        "Jim Cramer",
    ),
    "how to make money in vny market": (
        "How to Make Money in Any Market",
        "Jim Cramer",
    ),
    # Round-2 OCR forms (recurring mangling).
    "a man called ove": ("A Man Called Ove", "Fredrik Backman"),
    "fredrik backman a man called ove": ("A Man Called Ove", "Fredrik Backman"),
    "born a crime": ("Born a Crime", "Trevor Noah"),
    "born a crime trevor noah": ("Born a Crime", "Trevor Noah"),
    "my own words": ("My Own Words", "Ruth Bader Ginsburg"),
    "ruth bader ginsburg my own words": ("My Own Words", "Ruth Bader Ginsburg"),
    "strangers in the land": ("Strangers in the Land", "Michael Luo"),
    "the immortal life of henrietta lacks": (
        "The Immortal Life of Henrietta Lacks",
        "Rebecca Skloot",
    ),
    "the immortal life of henriette": (
        "The Immortal Life of Henrietta Lacks",
        "Rebecca Skloot",
    ),
    "the immortol life of": (
        "The Immortal Life of Henrietta Lacks",
        "Rebecca Skloot",
    ),
    "the immortol life of henrietta lacks": (
        "The Immortal Life of Henrietta Lacks",
        "Rebecca Skloot",
    ),
    "immortal life of henrietta": (
        "The Immortal Life of Henrietta Lacks",
        "Rebecca Skloot",
    ),
    "la fiesta del chivo": ("La Fiesta del Chivo", "Mario Vargas Llosa"),
    "vargas llosa la fiesta del chivo": (
        "La Fiesta del Chivo",
        "Mario Vargas Llosa",
    ),
    "brothers karamazoy": ("The Brothers Karamazov", "Fyodor Dostoevsky"),
    "the brothers karamazoy": ("The Brothers Karamazov", "Fyodor Dostoevsky"),
    "atomic habit": ("Atomic Habits", "James Clear"),
    "ll atomic habit": ("Atomic Habits", "James Clear"),
    "leo tolstoy anna karenina": ("Anna Karenina", "Leo Tolstoy"),
    "hooked": ("Hooked: How to Build Habit-Forming Products", "Nir Eyal"),
    "hooked how to build habit forming products": (
        "Hooked: How to Build Habit-Forming Products",
        "Nir Eyal",
    ),
    "chamber of the": (
        "Harry Potter and the Chamber of Secrets",
        "J.K. Rowling",
    ),
    "philosopher s the": (
        "Harry Potter and the Philosopher's Stone",
        "J.K. Rowling",
    ),
    "how to build habit forming": (
        "Hooked: How to Build Habit-Forming Products",
        "Nir Eyal",
    ),
    "how to build habit forming products": (
        "Hooked: How to Build Habit-Forming Products",
        "Nir Eyal",
    ),
    "nireyal hooked": ("Hooked: How to Build Habit-Forming Products", "Nir Eyal"),
    "rochet poys": ("Rocket Boys", "Homer H. Hickam Jr."),
    "rochet poys il": ("Rocket Boys", "Homer H. Hickam Jr."),
    "things get done": ("How Big Things Get Done", "Bent Flyvbjerg"),
    "why fish don t exist": ("Why Fish Don't Exist", "Lulu Miller"),
    "why fish don't exist": ("Why Fish Don't Exist", "Lulu Miller"),
}

# Authors that are clearly OCR spill from neighboring spines / non-author tokens.
_JUNK_AUTHOR_KEYS = frozenset(
    {
        "computer",
        "deep learning kelleher",
        "building applications",
        "al agents",
        "ai agents",
        "gabbie gargie",
        "gabbie- gargie",
        "seorcas year",
        "copperhead barbara kingsolver",
        "things get done",
        "supercommunicators charles duhigg",
        "updated completely",
    }
)

# Core phrases used to split glued multi-book OCR lines (generalizable pattern:
# if several known cores appear in one string, emit one candidate per core).
_OCR_CORE_TITLES: tuple[tuple[str, str, str | None], ...] = (
    ("brief history of time", "A Brief History of Time", "Stephen Hawking"),
    ("demon copperhead", "Demon Copperhead", "Barbara Kingsolver"),
    ("lean startup", "The Lean Startup", "Eric Ries"),
    ("brothers karamazov", "The Brothers Karamazov", "Fyodor Dostoevsky"),
    ("brothers karamazoy", "The Brothers Karamazov", "Fyodor Dostoevsky"),
    ("el amor en los tiempos del colera", "Love in the Time of Cholera", "Gabriel Garcia Marquez"),
    ("chip war", "Chip War", "Chris Miller"),
    ("maoism a global history", "Maoism: A Global History", "Julia Lovell"),
    ("rocket boys", "Rocket Boys", "Homer H. Hickam Jr."),
    ("rochet boys", "Rocket Boys", "Homer H. Hickam Jr."),
    ("a man called ove", "A Man Called Ove", "Fredrik Backman"),
    ("born a crime", "Born a Crime", "Trevor Noah"),
    ("immortal life of henrietta", "The Immortal Life of Henrietta Lacks", "Rebecca Skloot"),
    ("immortal life of henriette", "The Immortal Life of Henrietta Lacks", "Rebecca Skloot"),
    ("my own words", "My Own Words", "Ruth Bader Ginsburg"),
    ("anna karenina", "Anna Karenina", "Leo Tolstoy"),
    ("atomic habits", "Atomic Habits", "James Clear"),
    ("atomic habit", "Atomic Habits", "James Clear"),
    ("la fiesta del chivo", "La Fiesta del Chivo", "Mario Vargas Llosa"),
    ("strangers in the land", "Strangers in the Land", "Michael Luo"),
    ("supercommunicators", "Supercommunicators", "Charles Duhigg"),
    ("the stranger", "The Stranger", "Albert Camus"),
    ("zero to one", "Zero to One", "Peter Thiel"),
    ("psychology of money", "The Psychology of Money", "Morgan Housel"),
)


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


def _alias_lookup_key(text: str) -> str:
    """Accent-fold + strip punctuation for alias matching."""
    folded = unicodedata.normalize("NFKD", _normalize_shelf_text(text))
    folded = "".join(ch for ch in folded if not unicodedata.combining(ch))
    folded = folded.casefold()
    folded = re.sub(r"[^a-z0-9$]+", " ", folded)
    return re.sub(r"\s+", " ", folded).strip()


def _clean_ocr_title(title: str) -> str:
    """Strip trailing OCR junk (*i, glued author fragments, dangling punctuation)."""
    text = _normalize_shelf_text(title).strip()
    text = re.sub(r"\*+\s*[a-zA-Z]?\s*$", "", text).strip()
    text = text.strip(" -:=|_")
    text = _strip_glued_person_name(text)
    # Known titles glued with neighbors / authors — extract the core phrase.
    extractors = (
        (r"(?i)\b((?:the\s+)?lean\s+startup)\b", "The Lean Startup"),
        (r"(?i)\b((?:a\s+)?brief\s+history\s+of\s+time)\b", "A Brief History of Time"),
        (r"(?i)\b(demon\s+copperhead)\b", "Demon Copperhead"),
        (r"(?i)\b(a\s+man\s+called\s+ove)\b", "A Man Called Ove"),
        (r"(?i)\b(born\s+a\s+crime)\b", "Born a Crime"),
        (r"(?i)\b(anna\s+karenina)\b", "Anna Karenina"),
        (r"(?i)\b(my\s+own\s+words)\b", "My Own Words"),
        (r"(?i)\b(la\s+fiesta\s+del\s+chivo)\b", "La Fiesta del Chivo"),
        (r"(?i)\b(atomic\s+habits?)\b", "Atomic Habits"),
    )
    for pattern, canonical in extractors:
        if re.search(pattern, text) and len(_alias_lookup_key(text)) > len(
            _alias_lookup_key(canonical)
        ) + 2:
            return canonical
    text = re.sub(
        r"(?i)\b(eric\s+ries|stephen\s+hawking|barbara\s+kingsolver|"
        r"trevor\s+noah|fredrik\s+backman|leo\s+tolstoy|"
        r"ruth\s+bader\s+ginsburg|james\s+clear)\b.*$",
        "",
        text,
    ).strip()
    return text.strip(" -:,.=")


def _strip_glued_person_name(title: str) -> str:
    """Remove leading/trailing person names glued onto titles (general OCR pattern).

    Examples:
      'Leo Tolstoy Anna Karenina' → 'Anna Karenina'
      'RUTH BADER GINSBURG My Own Words' → 'My Own Words'
      'Born A Crime Trevor Noah' → 'Born A Crime'
      'VARGAS LLOSA La Fiesta del Chivo' → 'La Fiesta del Chivo'
    """
    text = (title or "").strip()
    if not text:
        return text

    _NOT_NAME = frozenset(
        {
            "of",
            "the",
            "and",
            "a",
            "an",
            "or",
            "in",
            "on",
            "to",
            "for",
            "from",
            "with",
            "by",
            "del",
            "los",
            "las",
            "la",
            "el",
        }
    )

    # Leading ALL-CAPS name block (2–4 tokens) then a mixed-case title.
    m = re.match(
        r"^([A-Z][A-Z'’.\-]*(?:\s+[A-Z][A-Z'’.\-]*){1,3})\s+([A-Z][a-z].+)$",
        text,
    )
    if m and len(m.group(2).split()) >= 2:
        return m.group(2).strip()

    # Leading Title-Case first+last (optionally middle) then remaining title.
    m = re.match(
        r"^([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\s+((?:The|A|An|La|El|My|Born|Anna|Into|Atomic|Zero)\b.+)$",
        text,
    )
    if m:
        name_toks = [t.casefold() for t in m.group(1).split()]
        if not any(t in _NOT_NAME for t in name_toks):
            return m.group(2).strip()

    # Trailing Firstname Lastname — only if leftover is a known title core/alias.
    # Prevents "Into The Magic Shop" → "Into The" and similar damage.
    m = re.match(
        r"^(.+?)\s+([A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+(?:\s+(?:Jr|MD|PhD)\.?)?)$",
        text,
    )
    if m and len(m.group(1).split()) >= 2:
        name_toks = [t.casefold() for t in re.findall(r"[A-Za-z]+", m.group(2))]
        leftover = m.group(1).strip(" -:,.")
        leftover_key = _alias_lookup_key(leftover)
        known = False
        for needle, _canonical, _auth in _OCR_CORE_TITLES:
            nkey = _alias_lookup_key(needle)
            if len(nkey) >= 8 and (leftover_key == nkey or nkey in leftover_key):
                known = True
                break
        if not known:
            for aka in SHELF_TITLE_ALIASES:
                akey = _alias_lookup_key(aka)
                if len(akey) >= 10 and (leftover_key == akey or akey in leftover_key):
                    known = True
                    break
        if (
            known
            and name_toks
            and name_toks[0] not in _NOT_NAME
            and not any(t in _NOT_NAME for t in name_toks)
        ):
            return leftover

    return text


def expand_glued_ocr_candidates(
    title: str,
    author: str | None = None,
    *,
    confidence: float = 0.5,
) -> list[tuple[str, str | None, float]]:
    """Split one OCR string into multiple title candidates when several known cores appear.

    Returns (title, author, confidence) tuples. Always includes at least the
    original title (after light cleanup) so we never drop signal.
    """
    blob = f"{title or ''} {author or ''}".strip()
    key = _alias_lookup_key(blob)
    hits: list[tuple[int, str, str | None]] = []
    for needle, canonical, auth in _OCR_CORE_TITLES:
        nkey = _alias_lookup_key(needle)
        if len(nkey) < 8:
            continue
        idx = key.find(nkey)
        if idx >= 0:
            hits.append((idx, canonical, auth))

    # De-dupe by canonical title, keep earliest occurrence.
    seen: set[str] = set()
    ordered: list[tuple[str, str | None]] = []
    for _, canonical, auth in sorted(hits, key=lambda h: h[0]):
        ck = canonical.casefold()
        if ck in seen:
            continue
        seen.add(ck)
        ordered.append((canonical, auth))

    if len(ordered) >= 2:
        return [(t, a, confidence) for t, a in ordered]

    # Also: author field holds the rest of a split title (Demon / Copperhead).
    title_l = (title or "").casefold()
    author_l = (author or "").casefold()
    if "demon" in title_l and "copperhead" in author_l:
        extras = [("Demon Copperhead", "Barbara Kingsolver", confidence)]
        cleaned = _clean_ocr_title(title)
        if cleaned and "demon" not in cleaned.casefold():
            extras.insert(0, (cleaned, None, confidence))
        return extras

    cleaned = _clean_ocr_title(title)
    return [(cleaned or title, author, confidence)]


def _lookup_title_alias(title: str) -> tuple[str, str | None] | None:
    key = _alias_lookup_key(title)
    if not key:
        return None
    # Exact key (aliases stored in folded form).
    folded_aliases = {_alias_lookup_key(k): v for k, v in SHELF_TITLE_ALIASES.items()}
    if key in folded_aliases:
        return folded_aliases[key]
    # Contained alias (OCR glued extra words), longest match wins.
    # Prefer alias-inside-OCR. Allow OCR-inside-alias only for near-complete
    # fragments (avoids "potter the" → Prisoner of Azkaban).
    candidates: list[tuple[int, tuple[str, str | None]]] = []
    for aka, resolved in folded_aliases.items():
        if len(aka) < 10:
            continue
        if aka in key:
            candidates.append((len(aka), resolved))
        elif key in aka and len(key) >= max(10, int(len(aka) * 0.72)):
            candidates.append((len(key), resolved))
    if candidates:
        candidates.sort(key=lambda item: item[0], reverse=True)
        return candidates[0][1]
    return None


def _author_is_junk(author: str | None) -> bool:
    if not author:
        return True
    key = _alias_lookup_key(author)
    if not key or key in _JUNK_AUTHOR_KEYS:
        return True
    # Title-like spill: contains "learning" / "startup" with no person-name shape.
    if any(tok in key for tok in ("learning", "startup", "agents", "foundation")):
        return True
    return False


def _author_token_overlap(query: str | None, catalog_author: str | None) -> bool:
    if not query or not catalog_author:
        return False
    q = set(_alias_lookup_key(query).split())
    c = set(_alias_lookup_key(catalog_author).split())
    # Ignore tiny tokens
    q = {t for t in q if len(t) > 2}
    c = {t for t in c if len(t) > 2}
    return bool(q & c)


# One-word OCR crumbs that exact-match unrelated catalog titles (e.g. Michael → Tony Bradman).
_AMBIGUOUS_SOLE_TITLE_NAMES = frozenset(
    {
        "michael",
        "james",
        "george",
        "robert",
        "david",
        "john",
        "william",
        "thomas",
        "daniel",
        "matthew",
        "andrew",
        "joseph",
        "charles",
        "christopher",
        "anthony",
        "steven",
        "brian",
        "kevin",
        "jason",
        "ryan",
        "eric",
        "jacob",
        "nathan",
        "samuel",
        "benjamin",
        "alexander",
        "morgan",
        "peter",
        "paul",
        "mark",
        "luke",
        "stephen",
        "richard",
        "edward",
        "henry",
        "frank",
        "jack",
        "sarah",
        "mary",
        "anna",
        "emma",
        "olivia",
        "sophia",
        "elizabeth",
        "jennifer",
        "linda",
        "barbara",
        "susan",
        "jessica",
        "emily",
        "amanda",
        "melissa",
        "nicole",
        "michelle",
        "laura",
        "kimberly",
        "tony",
        "chris",
        "alex",
        "sam",
        "ben",
        "tom",
        "jim",
        "joe",
        "bob",
        "bill",
        "dan",
        "matt",
        "mike",
        "nick",
        "kate",
        "amy",
        "lisa",
        "jane",
    }
)


def _is_ambiguous_sole_title_token(title: str) -> bool:
    """True for single-token titles that are unsafe to match without an author."""
    core = _alias_lookup_key((title or "").split(":")[0])
    tokens = [t for t in core.split() if t]
    if len(tokens) != 1:
        return False
    return tokens[0] in _AMBIGUOUS_SOLE_TITLE_NAMES


def search_title_author_for_entry(entry: ShelfEntry) -> tuple[str, str | None]:
    """Title/author to use for catalog/OL/Goodreads search (alias-corrected)."""
    raw = _normalize_shelf_text(entry.title or "").strip()
    title = _clean_ocr_title(raw)
    aliased = _lookup_title_alias(title)
    if aliased is not None:
        return aliased
    # Also try alias on the raw OCR string (author-glued forms).
    if raw != title:
        aliased = _lookup_title_alias(raw)
        if aliased is not None:
            return aliased
    stripped = _strip_glued_person_name(raw)
    if stripped not in (raw, title):
        aliased = _lookup_title_alias(stripped)
        if aliased is not None:
            return aliased
        title = _clean_ocr_title(stripped)
        aliased = _lookup_title_alias(title)
        if aliased is not None:
            return aliased
    author = _normalize_shelf_text(entry.author) if entry.author else None
    if _author_is_junk(author):
        author = None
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
    if author and "vaclay" in author.lower():
        author = author.replace("Vaclay", "Vaclav").replace("vaclay", "Vaclav")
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
    from app.ingest_title import normalize_title_author_input, title_for_catalog_search

    title, author = normalize_title_author_input(title, author)
    title = title_for_catalog_search(title)
    search_title, search_author = search_title_author_for_entry(
        ShelfEntry(title=title, author=author)
    )
    search_title = title_for_catalog_search(search_title)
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

    core = _alias_lookup_key((title or "").split(":")[0])
    # Fragments like "A Brief" / "At The" create catastrophic false matches.
    tokens = [t for t in core.split() if t]
    too_short = len(tokens) < 2 or len(core) <= 7
    if too_short and not author:
        # "Michael" alone must not become Tony Bradman's *Michael*.
        if _is_ambiguous_sole_title_token(title):
            return None
        matches_title = await store.search_books_by_title_author(title, None, limit=12)
        exact = pick_exact_title_match(title, matches_title) if matches_title else None
        if exact is None and matches_title:
            exact = pick_exact_title_match(f"The {title}", matches_title)
        return exact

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
        # Short ambiguous titles + explicit author: refuse wrong-author hits.
        if (
            author
            and len(core) <= 12
            and not _author_token_overlap(author, best.get("author"))
            and not matches_author
        ):
            best = None
        else:
            return best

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
    if author and len(core) <= 12:
        if not any(_author_token_overlap(author, b.get("author")) for b in exact_hits):
            return None
        exact_hits = [
            b for b in exact_hits if _author_token_overlap(author, b.get("author"))
        ]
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
