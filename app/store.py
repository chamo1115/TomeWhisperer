"""SQLite storage layer for books, users, lists, and interactions."""

from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, AsyncIterator

import aiosqlite
import numpy as np

from app.catalog_config import (
    BOOKS_TABLE_OPENLIBRARY,
    books_table,
    using_openlibrary_catalog,
    vector_candidate_pool_size,
)
from app.catalog_hygiene import filter_catalog_rows
from app.list_match_utils import title_matches_query

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "tomewhisperer.db"


def get_db_path() -> Path:
    return Path(os.getenv("DATABASE_PATH", DEFAULT_DB_PATH))


def embedding_to_blob(vec: np.ndarray) -> bytes:
    return vec.astype(np.float32).tobytes()


def blob_to_embedding(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)


SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id INTEGER PRIMARY KEY,
    goodreads_id INTEGER,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    isbn13 TEXT,
    genres TEXT,
    avg_rating REAL,
    page_count INTEGER,
    description TEXT,
    embedding BLOB NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    phone TEXT PRIMARY KEY,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    profile_json TEXT DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS read_list (
    user_phone TEXT,
    book_id INTEGER,
    finished_at DATETIME,
    rating INTEGER,
    read_note TEXT,
    PRIMARY KEY (user_phone, book_id),
    FOREIGN KEY (book_id) REFERENCES books(id)
);

CREATE TABLE IF NOT EXISTS want_list (
    user_phone TEXT,
    book_id INTEGER,
    added_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    want_note TEXT,
    PRIMARY KEY (user_phone, book_id),
    FOREIGN KEY (book_id) REFERENCES books(id)
);

CREATE TABLE IF NOT EXISTS read_list_custom (
    user_phone TEXT NOT NULL,
    title TEXT NOT NULL,
    author TEXT,
    finished_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    rating INTEGER,
    read_note TEXT,
    PRIMARY KEY (user_phone, title)
);

CREATE TABLE IF NOT EXISTS want_list_custom (
    user_phone TEXT NOT NULL,
    title TEXT NOT NULL,
    author TEXT,
    added_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    want_note TEXT,
    PRIMARY KEY (user_phone, title)
);

CREATE TABLE IF NOT EXISTS interactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_phone TEXT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    user_msg TEXT,
    intent TEXT,
    bot_msg TEXT,
    book_ids_recommended TEXT,
    latency_ms INTEGER,
    parse_fail BOOL DEFAULT 0,
    affiliate_clicked BOOL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS reading_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_phone TEXT NOT NULL,
    book_id INTEGER,
    custom_title TEXT,
    custom_author TEXT,
    event_type TEXT NOT NULL,
    event_text TEXT,
    metadata_json TEXT,
    created_at TEXT NOT NULL
);
"""

BOOKS_OL_SCHEMA = """
CREATE TABLE IF NOT EXISTS books_ol (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ol_work_key TEXT NOT NULL UNIQUE,
    goodreads_id INTEGER,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    isbn13 TEXT,
    genres TEXT,
    subjects TEXT,
    avg_rating REAL,
    page_count INTEGER,
    description TEXT,
    language_code TEXT DEFAULT 'eng',
    publish_date TEXT,
    first_publish_year INTEGER,
    source TEXT NOT NULL DEFAULT 'openlibrary',
    source_id TEXT,
    source_priority INTEGER DEFAULT 1,
    ingested_at TEXT,
    updated_at TEXT,
    raw_source_json TEXT,
    embedding BLOB NOT NULL,
    target_audience TEXT,
    structural_complexity TEXT,
    content_intensity TEXT,
    pacing TEXT,
    tropes TEXT,
    themes TEXT,
    search_text_blob TEXT,
    llm_pitch_snippet TEXT,
    enrichment_version TEXT,
    enrichment_source TEXT,
    enrichment_tier TEXT,
    work_origin TEXT,
    franchise_key TEXT
);
CREATE INDEX IF NOT EXISTS idx_books_ol_title ON books_ol(title);
CREATE INDEX IF NOT EXISTS idx_books_ol_author ON books_ol(author);
CREATE INDEX IF NOT EXISTS idx_books_ol_year ON books_ol(first_publish_year);
"""


class Store:
    def __init__(self, db_path: Path | None = None):
        self.db_path = db_path or get_db_path()

    @staticmethod
    def _books_tbl() -> str:
        return books_table()

    def _normalize_catalog_row(self, row: dict[str, Any]) -> dict[str, Any]:
        if self._books_tbl() != BOOKS_TABLE_OPENLIBRARY:
            return dict(row)
        from app.author_normalize import normalize_author_field
        from app.books_ol_enrichment import normalize_enrichment_fields

        out = normalize_enrichment_fields(dict(row))
        out["author"] = normalize_author_field(out.get("author"))
        return out

    def _catalog_pool_columns(self) -> str:
        base = "id, title, author, isbn13, genres, avg_rating, description, embedding"
        if self._books_tbl() == BOOKS_TABLE_OPENLIBRARY:
            from app.books_ol_enrichment import BOOKS_OL_POOL_EXTRA_COLUMNS

            extra = ", ".join(BOOKS_OL_POOL_EXTRA_COLUMNS)
            return f"{base}, {extra}"
        return base

    async def connect(self) -> aiosqlite.Connection:
        """Open a connection (caller must close). Prefer `connection()` context manager."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = await aiosqlite.connect(self.db_path)
        conn.row_factory = aiosqlite.Row
        await conn.execute("PRAGMA foreign_keys = ON")
        return conn

    @asynccontextmanager
    async def connection(self) -> AsyncIterator[aiosqlite.Connection]:
        async with aiosqlite.connect(self.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            await conn.execute("PRAGMA foreign_keys = ON")
            yield conn

    async def init_schema(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        async with self.connection() as conn:
            await conn.executescript(SCHEMA)
            await conn.executescript(BOOKS_OL_SCHEMA)
            await self._migrate_interactions(conn)
            await self._migrate_read_note(conn)
            await self._migrate_list_tables_drop_book_fk(conn)
            await self._migrate_want_note(conn)
            await self._migrate_books_ol_enrichment(conn)
            await self._migrate_book_covers(conn)
            await self._migrate_reading_events(conn)
            await self._migrate_book_whispers(conn)
            await self._migrate_book_whispers_recipient(conn)
            await self._migrate_friend_recommendations(conn)
            await self._migrate_telegram_update_claims(conn)
            await conn.commit()

    async def _migrate_telegram_update_claims(self, conn: aiosqlite.Connection) -> None:
        """Dedupe Telegram updates across racing pollers / retries."""
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS telegram_update_claims (
                update_id INTEGER PRIMARY KEY,
                claimed_at TEXT NOT NULL,
                pid INTEGER
            )
            """
        )

    async def _migrate_reading_events(self, conn: aiosqlite.Connection) -> None:
        cur = await conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='reading_events'"
        )
        if await cur.fetchone():
            return
        await conn.execute(
            """
            CREATE TABLE reading_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_phone TEXT NOT NULL,
                book_id INTEGER,
                custom_title TEXT,
                custom_author TEXT,
                event_type TEXT NOT NULL,
                event_text TEXT,
                metadata_json TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_reading_events_user ON reading_events (user_phone)"
        )
        await conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_reading_events_user_book
            ON reading_events (user_phone, book_id)
            """
        )
        await conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_reading_events_user_title
            ON reading_events (user_phone, custom_title)
            """
        )

    async def _migrate_book_whispers(self, conn: aiosqlite.Connection) -> None:
        cur = await conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='book_whispers'"
        )
        if await cur.fetchone():
            return
        await conn.execute(
            """
            CREATE TABLE book_whispers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                whisper_token TEXT NOT NULL UNIQUE,
                sender_user_id TEXT NOT NULL,
                sender_display_name TEXT NOT NULL,
                book_id INTEGER,
                custom_title TEXT,
                custom_author TEXT,
                source TEXT NOT NULL,
                sender_note TEXT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                redeemed_at TEXT,
                redeemed_by_user_id TEXT,
                recipient_tg_user_id TEXT
            )
            """
        )
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_book_whispers_sender ON book_whispers (sender_user_id)"
        )
        await conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_book_whispers_expires
            ON book_whispers (expires_at)
            """
        )

    async def _migrate_book_whispers_recipient(self, conn: aiosqlite.Connection) -> None:
        cur = await conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='book_whispers'"
        )
        if not await cur.fetchone():
            return
        cur = await conn.execute("PRAGMA table_info(book_whispers)")
        columns = {row[1] for row in await cur.fetchall()}
        if "recipient_tg_user_id" not in columns:
            await conn.execute(
                "ALTER TABLE book_whispers ADD COLUMN recipient_tg_user_id TEXT"
            )

    async def _migrate_friend_recommendations(self, conn: aiosqlite.Connection) -> None:
        cur = await conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='friend_recommendations'"
        )
        if await cur.fetchone():
            return
        await conn.execute(
            """
            CREATE TABLE friend_recommendations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_phone TEXT NOT NULL,
                receiver_phone TEXT NOT NULL,
                book_id INTEGER,
                custom_title TEXT,
                custom_author TEXT,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        await conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_friend_recs_receiver
            ON friend_recommendations (receiver_phone)
            """
        )
        await conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_friend_recs_sender
            ON friend_recommendations (sender_phone)
            """
        )

    async def _migrate_books_ol_enrichment(self, conn: aiosqlite.Connection) -> None:
        from app.books_ol_enrichment import ENRICHMENT_DB_COLUMNS

        cur = await conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='books_ol'"
        )
        if not await cur.fetchone():
            return
        cur = await conn.execute("PRAGMA table_info(books_ol)")
        existing = {row[1] for row in await cur.fetchall()}
        for col in ENRICHMENT_DB_COLUMNS:
            if col not in existing:
                await conn.execute(f"ALTER TABLE books_ol ADD COLUMN {col} TEXT")

    async def _migrate_book_covers(self, conn: aiosqlite.Connection) -> None:
        """M1.74.3 — store cover URL / edition OLID keys (not image blobs)."""
        for table in ("books", "books_ol"):
            cur = await conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                (table,),
            )
            if not await cur.fetchone():
                continue
            cur = await conn.execute(f"PRAGMA table_info({table})")
            existing = {row[1] for row in await cur.fetchall()}
            if "cover_url" not in existing:
                await conn.execute(f"ALTER TABLE {table} ADD COLUMN cover_url TEXT")
            if "cover_olid" not in existing:
                await conn.execute(f"ALTER TABLE {table} ADD COLUMN cover_olid TEXT")

    async def _migrate_list_tables_drop_book_fk(self, conn: aiosqlite.Connection) -> None:
        """Allow read/want lists to reference either books or books_ol ids (catalog cutover)."""
        for table in ("read_list", "want_list"):
            cur = await conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
                (table,),
            )
            row = await cur.fetchone()
            if not row or not row[0] or "REFERENCES books" not in str(row[0]):
                continue
            await conn.execute("PRAGMA foreign_keys=OFF")
            if table == "read_list":
                await conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS read_list_new (
                        user_phone TEXT,
                        book_id INTEGER,
                        finished_at DATETIME,
                        rating INTEGER,
                        read_note TEXT,
                        PRIMARY KEY (user_phone, book_id)
                    )
                    """
                )
                await conn.execute(
                    "INSERT OR IGNORE INTO read_list_new SELECT * FROM read_list"
                )
                await conn.execute("DROP TABLE read_list")
                await conn.execute("ALTER TABLE read_list_new RENAME TO read_list")
            else:
                await conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS want_list_new (
                        user_phone TEXT,
                        book_id INTEGER,
                        added_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        want_note TEXT,
                        PRIMARY KEY (user_phone, book_id)
                    )
                    """
                )
                cur = await conn.execute("PRAGMA table_info(want_list)")
                want_cols = {row[1] for row in await cur.fetchall()}
                if "want_note" in want_cols:
                    await conn.execute(
                        """
                        INSERT OR IGNORE INTO want_list_new
                            (user_phone, book_id, added_at, want_note)
                        SELECT user_phone, book_id, added_at, want_note FROM want_list
                        """
                    )
                else:
                    await conn.execute(
                        """
                        INSERT OR IGNORE INTO want_list_new
                            (user_phone, book_id, added_at, want_note)
                        SELECT user_phone, book_id, added_at, NULL FROM want_list
                        """
                    )
                await conn.execute("DROP TABLE want_list")
                await conn.execute("ALTER TABLE want_list_new RENAME TO want_list")
            await conn.execute("PRAGMA foreign_keys=ON")

    async def _migrate_interactions(self, conn: aiosqlite.Connection) -> None:
        cur = await conn.execute("PRAGMA table_info(interactions)")
        columns = {row[1] for row in await cur.fetchall()}
        migrations: list[tuple[str, str]] = [
            ("node_timings_ms", "TEXT"),
            ("action_plan_json", "TEXT"),
            ("entities_json", "TEXT"),
            ("user_feedback", "TEXT"),
            ("weak_match", "BOOL DEFAULT 0"),
            ("discuss_guard_triggered", "BOOL DEFAULT 0"),
        ]
        for col, col_type in migrations:
            if col not in columns:
                await conn.execute(f"ALTER TABLE interactions ADD COLUMN {col} {col_type}")
        if "read_list_custom" not in {
            row[0] for row in await (await conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )).fetchall()
        }:
            await conn.execute(
                """
                CREATE TABLE read_list_custom (
                    user_phone TEXT NOT NULL,
                    title TEXT NOT NULL,
                    author TEXT,
                    finished_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    rating INTEGER,
                    read_note TEXT,
                    PRIMARY KEY (user_phone, title)
                )
                """
            )
        if "want_list_custom" not in {
            row[0] for row in await (await conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )).fetchall()
        }:
            await conn.execute(
                """
                CREATE TABLE want_list_custom (
                    user_phone TEXT NOT NULL,
                    title TEXT NOT NULL,
                    author TEXT,
                    added_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    want_note TEXT,
                    PRIMARY KEY (user_phone, title)
                )
                """
            )

    async def _migrate_read_note(self, conn: aiosqlite.Connection) -> None:
        """Per-read optional note text and rating on custom rows (M1.68 / D17)."""
        cur = await conn.execute("PRAGMA table_info(read_list)")
        read_list_cols = {row[1] for row in await cur.fetchall()}
        if read_list_cols and "read_note" not in read_list_cols:
            await conn.execute("ALTER TABLE read_list ADD COLUMN read_note TEXT")

        cur = await conn.execute("PRAGMA table_info(read_list_custom)")
        custom_cols = {row[1] for row in await cur.fetchall()}
        if not custom_cols:
            return
        if "read_note" not in custom_cols:
            await conn.execute("ALTER TABLE read_list_custom ADD COLUMN read_note TEXT")
        if "rating" not in custom_cols:
            await conn.execute("ALTER TABLE read_list_custom ADD COLUMN rating INTEGER")

    async def _migrate_want_note(self, conn: aiosqlite.Connection) -> None:
        """Optional per-want note text (M1.68)."""
        cur = await conn.execute("PRAGMA table_info(want_list)")
        want_cols = {row[1] for row in await cur.fetchall()}
        if want_cols and "want_note" not in want_cols:
            await conn.execute("ALTER TABLE want_list ADD COLUMN want_note TEXT")

        cur = await conn.execute("PRAGMA table_info(want_list_custom)")
        custom_cols = {row[1] for row in await cur.fetchall()}
        if custom_cols and "want_note" not in custom_cols:
            await conn.execute("ALTER TABLE want_list_custom ADD COLUMN want_note TEXT")

    async def book_exists(self, book_id: int) -> bool:
        async with self.connection() as conn:
            tbl = self._books_tbl()
            cur = await conn.execute(f"SELECT 1 FROM {tbl} WHERE id = ?", (book_id,))
            return await cur.fetchone() is not None

    async def validate_book_ids(self, book_ids: list[int]) -> list[int]:
        if not book_ids:
            return []
        async with self.connection() as conn:
            placeholders = ",".join("?" * len(book_ids))
            tbl = self._books_tbl()
            cur = await conn.execute(
                f"SELECT id FROM {tbl} WHERE id IN ({placeholders})",
                book_ids,
            )
            valid = {row["id"] for row in await cur.fetchall()}
        missing = set(book_ids) - valid
        if missing:
            raise ValueError(f"Invalid book_ids not in books table: {sorted(missing)}")
        return book_ids

    async def get_or_create_user(self, phone: str) -> dict[str, Any]:
        async with self.connection() as conn:
            cur = await conn.execute(
                "SELECT phone, created_at, profile_json FROM users WHERE phone = ?",
                (phone,),
            )
            row = await cur.fetchone()
            if row:
                return {
                    "phone": row["phone"],
                    "created_at": row["created_at"],
                    "profile_json": json.loads(row["profile_json"] or "{}"),
                }
            await conn.execute(
                "INSERT INTO users (phone) VALUES (?)",
                (phone,),
            )
            await conn.commit()
            return {"phone": phone, "created_at": datetime.utcnow().isoformat(), "profile_json": {}}

    async def claim_telegram_update(self, update_id: int) -> bool:
        """Return True if this process should handle the update (first claim wins)."""
        now = datetime.utcnow().isoformat()
        cutoff = (datetime.utcnow() - timedelta(days=2)).isoformat()
        pid = os.getpid()
        async with self.connection() as conn:
            try:
                await conn.execute(
                    """
                    INSERT INTO telegram_update_claims (update_id, claimed_at, pid)
                    VALUES (?, ?, ?)
                    """,
                    (int(update_id), now, pid),
                )
                await conn.execute(
                    "DELETE FROM telegram_update_claims WHERE claimed_at < ?",
                    (cutoff,),
                )
                await conn.commit()
                return True
            except aiosqlite.IntegrityError:
                return False

    async def user_exists(self, phone: str) -> bool:
        async with self.connection() as conn:
            cur = await conn.execute(
                "SELECT 1 FROM users WHERE phone = ?",
                (phone,),
            )
            return await cur.fetchone() is not None

    async def update_profile(self, phone: str, profile: dict[str, Any]) -> None:
        async with self.connection() as conn:
            await conn.execute(
                "UPDATE users SET profile_json = ? WHERE phone = ?",
                (json.dumps(profile), phone),
            )
            await conn.commit()

    async def _mark_reader_state_stale(self, phone: str) -> None:
        from app.reader_state import mark_reader_state_stale

        await mark_reader_state_stale(self, phone)

    def _alt_books_tbl(self) -> str:
        """Opposite catalog table — want/read ids may point either side after cutover."""
        from app.catalog_config import BOOKS_TABLE_GOODREADS, BOOKS_TABLE_OPENLIBRARY

        primary = self._books_tbl()
        if primary == BOOKS_TABLE_OPENLIBRARY:
            return BOOKS_TABLE_GOODREADS
        return BOOKS_TABLE_OPENLIBRARY

    @staticmethod
    def _catalog_titles_conflict(a: dict[str, Any] | None, b: dict[str, Any] | None) -> bool:
        """True when both rows exist but name different books (dual-catalog id clash)."""
        if not a or not b:
            return False
        from app.list_match_utils import title_matches_query

        ta = str(a.get("title") or "").strip()
        tb = str(b.get("title") or "").strip()
        if not ta or not tb:
            return False
        return not (
            title_matches_query(ta, tb) or title_matches_query(tb, ta)
        )

    async def _fetch_catalog_row(
        self, conn: aiosqlite.Connection, table: str, book_id: int
    ) -> dict[str, Any] | None:
        cur = await conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
            (table,),
        )
        if not await cur.fetchone():
            return None
        cur = await conn.execute(f"SELECT * FROM {table} WHERE id = ?", (book_id,))
        row = await cur.fetchone()
        return self._normalize_catalog_row(dict(row)) if row else None

    async def _resolve_catalog_row_for_id(
        self,
        conn: aiosqlite.Connection,
        book_id: int,
        *,
        phone: str | None = None,
        prefer_title: str | None = None,
    ) -> tuple[dict[str, Any] | None, str | None]:
        """Resolve a catalog id, handling Goodreads/OL numeric id collisions.

        When the same id maps to different titles in ``books`` vs ``books_ol``,
        prefer the row matching ``prefer_title`` / recent reading-event custom
        titles for ``phone``, else prefer ``books_ol`` (newer import source).
        """
        from app.catalog_config import BOOKS_TABLE_OPENLIBRARY

        primary_tbl = self._books_tbl()
        alt_tbl = self._alt_books_tbl()
        primary = await self._fetch_catalog_row(conn, primary_tbl, book_id)
        alt = await self._fetch_catalog_row(conn, alt_tbl, book_id)
        if primary and not alt:
            return primary, primary_tbl
        if alt and not primary:
            return alt, alt_tbl
        if not primary and not alt:
            return None, None
        if not self._catalog_titles_conflict(primary, alt):
            return primary, primary_tbl

        candidates = ((primary, primary_tbl), (alt, alt_tbl))

        def _match(title: str | None, row: dict[str, Any]) -> bool:
            from app.list_match_utils import title_matches_query

            q = (title or "").strip()
            t = str(row.get("title") or "").strip()
            if not q or not t:
                return False
            return title_matches_query(q, t) or title_matches_query(t, q)

        if prefer_title:
            for row, tbl in candidates:
                if _match(prefer_title, row):
                    return row, tbl

        if phone:
            cur = await conn.execute(
                """
                SELECT custom_title FROM reading_events
                WHERE user_phone = ? AND book_id = ?
                  AND custom_title IS NOT NULL AND TRIM(custom_title) != ''
                ORDER BY created_at DESC
                LIMIT 8
                """,
                (phone, book_id),
            )
            for ev in await cur.fetchall():
                custom = str(ev["custom_title"] or "").strip()
                for row, tbl in candidates:
                    if _match(custom, row):
                        return row, tbl

        # Newer photo/paste imports write books_ol ids that collide with legacy
        # Goodreads rows — prefer Open Library on unresolved clashes.
        for row, tbl in candidates:
            if tbl == BOOKS_TABLE_OPENLIBRARY:
                return row, tbl
        return primary, primary_tbl

    async def _list_rows_joined_primary_or_alt(
        self,
        conn: aiosqlite.Connection,
        *,
        list_table: str,
        list_columns: str,
        select_aliases: str,
        phone: str,
    ) -> list[dict[str, Any]]:
        """JOIN list rows to the active catalog, then recover orphans via the alt table.

        Whisper → TBR often stores ``books_ol`` ids while ``CATALOG_SOURCE=goodreads``
        (or the reverse). A hard JOIN on only the active table hides those rows and
        breaks Why/Who memory queries.

        Also repairs dual-catalog **id collisions** (same numeric id, different
        titles in ``books`` vs ``books_ol``) using reading-event custom titles.
        """
        _ = select_aliases  # kept for call-site compatibility
        cur = await conn.execute(
            f"""
            SELECT lst.book_id, {list_columns}
            FROM {list_table} lst
            WHERE lst.user_phone = ? AND lst.book_id IS NOT NULL
            """,
            (phone,),
        )
        list_rows = await cur.fetchall()
        rows: list[dict[str, Any]] = []
        seen_ids: set[int] = set()

        for lst in list_rows:
            bid = int(lst["book_id"])
            if bid in seen_ids:
                continue
            book_d, _src = await self._resolve_catalog_row_for_id(
                conn, bid, phone=phone
            )
            if not book_d:
                continue
            row = {
                "id": book_d["id"],
                "title": book_d.get("title"),
                "author": book_d.get("author") or "Unknown",
                "isbn13": book_d.get("isbn13"),
            }
            for key in lst.keys():
                if key == "book_id":
                    continue
                row[key] = lst[key]
            # Prefer cover fields from the resolved catalog row when present.
            for key in ("cover_url", "cover_olid", "ol_work_key", "description", "genres"):
                if book_d.get(key) and key not in row:
                    row[key] = book_d[key]
            rows.append(row)
            seen_ids.add(bid)
        return rows

    async def get_read_list(self, phone: str) -> list[dict[str, Any]]:
        async with self.connection() as conn:
            catalog_rows = await self._list_rows_joined_primary_or_alt(
                conn,
                list_table="read_list",
                list_columns="lst.finished_at, lst.rating, lst.read_note",
                select_aliases=(
                    "b.id, b.title, b.author, b.isbn13, "
                    "lst.finished_at, lst.rating, lst.read_note"
                ),
                phone=phone,
            )

            cur = await conn.execute(
                """
                SELECT NULL AS id, title, COALESCE(author, 'Unknown') AS author,
                       NULL AS isbn13, finished_at, rating, read_note
                FROM read_list_custom
                WHERE user_phone = ?
                ORDER BY finished_at DESC
                """,
                (phone,),
            )
            custom_rows = [dict(row) for row in await cur.fetchall()]

        combined = catalog_rows + custom_rows
        combined.sort(key=lambda r: r.get("finished_at") or "", reverse=True)
        return combined

    async def get_want_list(self, phone: str) -> list[dict[str, Any]]:
        await self.prune_want_list_read_overlap(phone)
        async with self.connection() as conn:
            catalog_rows = await self._list_rows_joined_primary_or_alt(
                conn,
                list_table="want_list",
                list_columns="lst.added_at, lst.want_note",
                select_aliases=(
                    "b.id, b.title, b.author, b.isbn13, lst.added_at, lst.want_note"
                ),
                phone=phone,
            )

            cur = await conn.execute(
                """
                SELECT NULL AS id, title, COALESCE(author, 'Unknown') AS author,
                       NULL AS isbn13, added_at, want_note
                FROM want_list_custom
                WHERE user_phone = ?
                ORDER BY added_at DESC
                """,
                (phone,),
            )
            custom_rows = [dict(row) for row in await cur.fetchall()]

        combined = catalog_rows + custom_rows
        combined.sort(key=lambda r: r.get("added_at") or "", reverse=True)
        return combined

    async def find_want_list_row(
        self,
        phone: str,
        title: str,
        author: str | None = None,
    ) -> dict[str, Any] | None:
        """Match a want-list row by title (catalog or custom)."""
        from app.list_match_utils import title_matches_query

        for row in await self.get_want_list(phone):
            row_title = (row.get("title") or "").strip()
            if not row_title or not title_matches_query(title, row_title):
                continue
            if author and row.get("author") and row["author"] != "Unknown":
                if author.lower() not in row["author"].lower():
                    continue
            return row
        return None

    async def promote_want_row_to_read(
        self,
        phone: str,
        want_row: dict[str, Any],
        *,
        rating: int | None = None,
        read_note: str | None = None,
    ) -> tuple[bool, bool, str, str]:
        """
        Move a want-list row to read list, preserving the saved title/author/notes.
        Returns (newly_added, removed_from_want, display_title, display_author).
        """
        title = (want_row.get("title") or "").strip()
        author = (want_row.get("author") or "").strip() or None
        note = read_note.strip() if read_note and read_note.strip() else None
        if not note:
            note = (want_row.get("want_note") or "").strip() or None
        display_author = author or "Unknown"
        book_id = want_row.get("id")
        if book_id is not None:
            if await self.is_on_read_list(phone, int(book_id)):
                await self.remove_want_for_read_book(phone, int(book_id))
                return False, True, title, display_author
            added, removed = await self.add_to_read_list(phone, int(book_id), rating, note)
            return added, removed, title, display_author
        if await self.has_read_title(phone, title):
            await self.remove_want_matching_title(phone, title)
            return False, True, title, display_author
        await self.add_custom_read(phone, title, author, read_note=note, rating=rating)
        return True, True, title, display_author

    async def get_want_list_ids(self, phone: str) -> list[int]:
        async with self.connection() as conn:
            cur = await conn.execute(
                "SELECT book_id FROM want_list WHERE user_phone = ?",
                (phone,),
            )
            return [row["book_id"] for row in await cur.fetchall()]

    async def is_on_read_list(self, phone: str, book_id: int) -> bool:
        async with self.connection() as conn:
            cur = await conn.execute(
                "SELECT 1 FROM read_list WHERE user_phone = ? AND book_id = ?",
                (phone, book_id),
            )
            return await cur.fetchone() is not None

    async def is_on_want_list(self, phone: str, book_id: int) -> bool:
        async with self.connection() as conn:
            cur = await conn.execute(
                "SELECT 1 FROM want_list WHERE user_phone = ? AND book_id = ?",
                (phone, book_id),
            )
            return await cur.fetchone() is not None

    async def has_custom_read_title(self, phone: str, title: str) -> bool:
        async with self.connection() as conn:
            cur = await conn.execute(
                """
                SELECT 1 FROM read_list_custom
                WHERE user_phone = ? AND LOWER(title) = LOWER(?)
                """,
                (phone, title),
            )
            return await cur.fetchone() is not None

    async def has_read_title(
        self,
        phone: str,
        title: str,
        author: str | None = None,
    ) -> bool:
        """True when any read-list row (catalog or custom) fuzzy-matches the title."""
        for row in await self.get_read_list(phone):
            if not title_matches_query(title, row.get("title") or ""):
                continue
            row_author = (row.get("author") or "").strip()
            if author and row_author and row_author != "Unknown":
                if author.lower() not in row_author.lower():
                    continue
            return True
        return False

    async def has_want_title(
        self,
        phone: str,
        title: str,
        author: str | None = None,
    ) -> bool:
        """True when any want-list row (catalog or custom) fuzzy-matches the title."""
        for row in await self.get_want_list(phone):
            if not title_matches_query(title, row.get("title") or ""):
                continue
            row_author = (row.get("author") or "").strip()
            if author and row_author and row_author != "Unknown":
                if author.lower() not in row_author.lower():
                    continue
            return True
        return False

    async def find_matching_custom_read(
        self,
        phone: str,
        title: str,
    ) -> dict[str, Any] | None:
        for row in await self.get_read_list(phone):
            if row.get("id") is None and title_matches_query(title, row.get("title") or ""):
                return row
        return None

    async def find_matching_custom_want(
        self,
        phone: str,
        title: str,
    ) -> dict[str, Any] | None:
        for row in await self.get_want_list(phone):
            if row.get("id") is None and title_matches_query(title, row.get("title") or ""):
                return row
        return None

    async def remove_custom_reads_matching_title(self, phone: str, title: str) -> int:
        removed = 0
        async with self.connection() as conn:
            cur = await conn.execute(
                "SELECT title FROM read_list_custom WHERE user_phone = ?",
                (phone,),
            )
            for row in await cur.fetchall():
                row_title = row["title"]
                if title_matches_query(title, row_title):
                    cur = await conn.execute(
                        """
                        DELETE FROM read_list_custom
                        WHERE user_phone = ? AND LOWER(title) = LOWER(?)
                        """,
                        (phone, row_title),
                    )
                    removed += cur.rowcount
            await conn.commit()
        return removed

    async def remove_custom_wants_matching_title(self, phone: str, title: str) -> int:
        removed = 0
        async with self.connection() as conn:
            cur = await conn.execute(
                "SELECT title FROM want_list_custom WHERE user_phone = ?",
                (phone,),
            )
            for row in await cur.fetchall():
                row_title = row["title"]
                if title_matches_query(title, row_title):
                    cur = await conn.execute(
                        """
                        DELETE FROM want_list_custom
                        WHERE user_phone = ? AND LOWER(title) = LOWER(?)
                        """,
                        (phone, row_title),
                    )
                    removed += cur.rowcount
            await conn.commit()
        return removed

    async def prune_want_list_read_overlap(self, phone: str) -> int:
        """Drop want-list rows already on read list (by book_id or matching title)."""
        removed = 0
        tbl = self._books_tbl()
        async with self.connection() as conn:
            cur = await conn.execute(
                """
                DELETE FROM want_list
                WHERE user_phone = ?
                  AND book_id IN (
                    SELECT book_id FROM read_list WHERE user_phone = ?
                  )
                """,
                (phone, phone),
            )
            removed += cur.rowcount

            cur = await conn.execute(
                f"""
                SELECT b.title FROM read_list r
                JOIN {tbl} b ON b.id = r.book_id
                WHERE r.user_phone = ?
                """,
                (phone,),
            )
            read_titles = [row["title"] for row in await cur.fetchall()]
            cur = await conn.execute(
                "SELECT title FROM read_list_custom WHERE user_phone = ?",
                (phone,),
            )
            read_titles.extend(row["title"] for row in await cur.fetchall())

            if read_titles:
                cur = await conn.execute(
                    f"""
                    SELECT w.book_id, b.title
                    FROM want_list w
                    JOIN {tbl} b ON b.id = w.book_id
                    WHERE w.user_phone = ?
                    """,
                    (phone,),
                )
                for want_row in await cur.fetchall():
                    for read_title in read_titles:
                        if title_matches_query(read_title, want_row["title"]):
                            cur = await conn.execute(
                                """
                                DELETE FROM want_list
                                WHERE user_phone = ? AND book_id = ?
                                """,
                                (phone, want_row["book_id"]),
                            )
                            removed += cur.rowcount
                            break

            cur = await conn.execute(
                "SELECT title FROM want_list_custom WHERE user_phone = ?",
                (phone,),
            )
            custom_want_titles = [row["title"] for row in await cur.fetchall()]
            if read_titles and custom_want_titles:
                for want_title in custom_want_titles:
                    for read_title in read_titles:
                        if title_matches_query(read_title, want_title):
                            cur = await conn.execute(
                                """
                                DELETE FROM want_list_custom
                                WHERE user_phone = ? AND title = ?
                                """,
                                (phone, want_title),
                            )
                            removed += cur.rowcount
                            break

            await conn.commit()
        return removed

    async def remove_want_for_read_book(self, phone: str, book_id: int) -> bool:
        """Remove want rows for this read book (exact id or same title, different edition)."""
        tbl = self._books_tbl()
        async with self.connection() as conn:
            cur = await conn.execute(f"SELECT title FROM {tbl} WHERE id = ?", (book_id,))
            row = await cur.fetchone()
            read_title = row["title"] if row else ""

            cur = await conn.execute(
                f"""
                SELECT w.book_id, b.title
                FROM want_list w
                JOIN {tbl} b ON b.id = w.book_id
                WHERE w.user_phone = ?
                """,
                (phone,),
            )
            want_rows = await cur.fetchall()

            ids_to_remove: set[int] = set()
            for want_row in want_rows:
                wid = want_row["book_id"]
                if wid == book_id:
                    ids_to_remove.add(wid)
                elif read_title and title_matches_query(read_title, want_row["title"]):
                    ids_to_remove.add(wid)

            removed = False
            for wid in ids_to_remove:
                cur = await conn.execute(
                    "DELETE FROM want_list WHERE user_phone = ? AND book_id = ?",
                    (phone, wid),
                )
                if cur.rowcount > 0:
                    removed = True
            await conn.commit()
        return removed

    async def add_to_read_list(
        self,
        phone: str,
        book_id: int,
        rating: int | None = None,
        read_note: str | None = None,
        *,
        finished_at: str | None = None,
    ) -> tuple[bool, bool]:
        """Returns (newly_added, removed_from_want). Upgrades matching custom rows to catalog."""
        book = await self.get_book_by_id(book_id)
        custom = (
            await self.find_matching_custom_read(phone, book["title"])
            if book
            else None
        )

        note = read_note.strip() if read_note and read_note.strip() else None
        if not note and custom and custom.get("read_note"):
            note = str(custom["read_note"]).strip() or None
        merged_rating = rating if rating is not None else custom.get("rating") if custom else None

        if await self.is_on_read_list(phone, book_id):
            if book:
                await self.remove_custom_reads_matching_title(phone, book["title"])
            return False, False

        if book:
            await self.remove_custom_reads_matching_title(phone, book["title"])

        finish_ts = (finished_at or "").strip() or datetime.utcnow().isoformat()
        async with self.connection() as conn:
            await conn.execute(
                """
                INSERT INTO read_list (user_phone, book_id, finished_at, rating, read_note)
                VALUES (?, ?, ?, ?, ?)
                """,
                (phone, book_id, finish_ts, merged_rating, note),
            )
            await conn.commit()
        removed = await self.remove_want_for_read_book(phone, book_id)
        await self._mark_reader_state_stale(phone)
        return True, removed

    async def add_custom_read(
        self,
        phone: str,
        title: str,
        author: str | None = None,
        read_note: str | None = None,
        rating: int | None = None,
        *,
        finished_at: str | None = None,
    ) -> bool:
        """Returns True if newly added. Prefers catalog row when a strong match exists."""
        from app.ingest_title import normalize_title_author_input, title_for_catalog_search
        from app.shelf_ingest import resolve_import_catalog_match

        title, author = normalize_title_author_input(title, author)
        if not title:
            return False
        search_title = title_for_catalog_search(title)

        if await self.has_read_title(phone, search_title, author) or await self.has_read_title(
            phone, title, author
        ):
            return False

        book = await resolve_import_catalog_match(self, search_title, author)
        if book is None and search_title != title:
            book = await resolve_import_catalog_match(self, title, author)
        if book is not None:
            added, _ = await self.add_to_read_list(
                phone,
                int(book["id"]),
                rating=rating,
                read_note=read_note,
                finished_at=finished_at,
            )
            return added

        from app.book_match import pick_best_match

        matches = await self.search_books_by_title_author(search_title, author, limit=8)
        if matches:
            book = pick_best_match(search_title, matches, author)
            if book and title_matches_query(search_title, book["title"]):
                added, _ = await self.add_to_read_list(
                    phone,
                    int(book["id"]),
                    rating=rating,
                    read_note=read_note,
                    finished_at=finished_at,
                )
                return added

        note = read_note.strip() if read_note and read_note.strip() else None
        store_title = search_title or title
        finish_ts = (finished_at or "").strip() or datetime.utcnow().isoformat()
        async with self.connection() as conn:
            if await self.has_custom_read_title(phone, store_title):
                return False
            await conn.execute(
                """
                INSERT INTO read_list_custom (user_phone, title, author, finished_at, rating, read_note)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (phone, store_title, author, finish_ts, rating, note),
            )
            await conn.commit()
        await self.remove_want_matching_title(phone, store_title)
        await self._mark_reader_state_stale(phone)
        return True

    async def remove_want_matching_title(self, phone: str, title: str) -> bool:
        """Remove want-list rows whose catalog title matches the given title."""
        if not title.strip():
            return False
        tbl = self._books_tbl()
        async with self.connection() as conn:
            cur = await conn.execute(
                f"""
                SELECT w.book_id, b.title
                FROM want_list w
                JOIN {tbl} b ON b.id = w.book_id
                WHERE w.user_phone = ?
                """,
                (phone,),
            )
            removed = False
            for row in await cur.fetchall():
                if title_matches_query(title, row["title"]):
                    cur = await conn.execute(
                        "DELETE FROM want_list WHERE user_phone = ? AND book_id = ?",
                        (phone, row["book_id"]),
                    )
                    if cur.rowcount > 0:
                        removed = True
            cur = await conn.execute(
                "SELECT title FROM want_list_custom WHERE user_phone = ?",
                (phone,),
            )
            for row in await cur.fetchall():
                if title_matches_query(title, row["title"]):
                    cur = await conn.execute(
                        """
                        DELETE FROM want_list_custom
                        WHERE user_phone = ? AND LOWER(title) = LOWER(?)
                        """,
                        (phone, row["title"]),
                    )
                    if cur.rowcount > 0:
                        removed = True
            await conn.commit()
        return removed

    async def has_custom_want_title(self, phone: str, title: str) -> bool:
        async with self.connection() as conn:
            cur = await conn.execute(
                """
                SELECT 1 FROM want_list_custom
                WHERE user_phone = ? AND LOWER(title) = LOWER(?)
                """,
                (phone, title),
            )
            return await cur.fetchone() is not None

    async def add_custom_want(
        self,
        phone: str,
        title: str,
        author: str | None = None,
        want_note: str | None = None,
    ) -> bool:
        """Returns True if newly added. Prefers catalog row when a strong match exists."""
        from app.ingest_title import normalize_title_author_input, title_for_catalog_search
        from app.shelf_ingest import resolve_import_catalog_match

        title, author = normalize_title_author_input(title, author)
        if not title:
            return False
        search_title = title_for_catalog_search(title)

        if await self.has_want_title(phone, search_title, author) or await self.has_want_title(
            phone, title, author
        ):
            return False
        if await self.has_read_title(phone, search_title, author) or await self.has_read_title(
            phone, title, author
        ):
            return False

        book = await resolve_import_catalog_match(self, search_title, author)
        if book is None and search_title != title:
            book = await resolve_import_catalog_match(self, title, author)
        if book is not None:
            status = await self.add_to_want_list(
                phone,
                int(book["id"]),
                want_note=want_note,
            )
            return status == "added"

        from app.book_match import pick_best_match

        matches = await self.search_books_by_title_author(search_title, author, limit=8)
        if matches:
            book = pick_best_match(search_title, matches, author)
            if book and title_matches_query(search_title, book["title"]):
                status = await self.add_to_want_list(
                    phone,
                    int(book["id"]),
                    want_note=want_note,
                )
                return status == "added"

        note = want_note.strip() if want_note and want_note.strip() else None
        # Persist accent-folded title when it improves future matching; keep author separate.
        store_title = search_title or title
        async with self.connection() as conn:
            if await self.has_custom_want_title(phone, store_title):
                return False
            await conn.execute(
                """
                INSERT INTO want_list_custom (user_phone, title, author, added_at, want_note)
                VALUES (?, ?, ?, ?, ?)
                """,
                (phone, store_title, author, datetime.utcnow().isoformat(), note),
            )
            await conn.commit()
        await self._mark_reader_state_stale(phone)
        return True

    async def patch_custom_want_author(
        self, phone: str, title: str, author: str
    ) -> bool:
        """Backfill author on custom want rows when empty / Unknown."""
        from app.list_match_utils import title_matches_query

        author = (author or "").strip()
        if not author:
            return False
        async with self.connection() as conn:
            cur = await conn.execute(
                "SELECT title, author FROM want_list_custom WHERE user_phone = ?",
                (phone,),
            )
            for row in await cur.fetchall():
                if not title_matches_query(title, row["title"] or ""):
                    continue
                existing = (row["author"] or "").strip()
                if existing and existing.casefold() != "unknown":
                    return False
                await conn.execute(
                    """
                    UPDATE want_list_custom SET author = ?
                    WHERE user_phone = ? AND title = ?
                    """,
                    (author, phone, row["title"]),
                )
                await conn.commit()
                return True
        return False

    async def patch_custom_read_author(
        self, phone: str, title: str, author: str
    ) -> bool:
        from app.list_match_utils import title_matches_query

        author = (author or "").strip()
        if not author:
            return False
        async with self.connection() as conn:
            cur = await conn.execute(
                "SELECT title, author FROM read_list_custom WHERE user_phone = ?",
                (phone,),
            )
            for row in await cur.fetchall():
                if not title_matches_query(title, row["title"] or ""):
                    continue
                existing = (row["author"] or "").strip()
                if existing and existing.casefold() != "unknown":
                    return False
                await conn.execute(
                    """
                    UPDATE read_list_custom SET author = ?
                    WHERE user_phone = ? AND title = ?
                    """,
                    (author, phone, row["title"]),
                )
                await conn.commit()
                return True
        return False

    async def add_to_want_list(
        self,
        phone: str,
        book_id: int,
        want_note: str | None = None,
    ) -> str:
        """
        Returns:
            'added' — newly saved to want list
            'already_want' — duplicate on want list
            'on_read_list' — already finished; not added to want
        """
        book = await self.get_book_by_id(book_id)
        custom = (
            await self.find_matching_custom_want(phone, book["title"])
            if book
            else None
        )

        note = want_note.strip() if want_note and want_note.strip() else None
        if not note and custom and custom.get("want_note"):
            note = str(custom["want_note"]).strip() or None

        if book and await self.has_read_title(phone, book["title"]):
            await self.remove_custom_wants_matching_title(phone, book["title"])
            return "on_read_list"

        if await self.is_on_want_list(phone, book_id):
            if book:
                await self.remove_custom_wants_matching_title(phone, book["title"])
            return "already_want"

        if book:
            await self.remove_custom_wants_matching_title(phone, book["title"])

        async with self.connection() as conn:
            await conn.execute(
                """
                INSERT INTO want_list (user_phone, book_id, want_note)
                VALUES (?, ?, ?)
                """,
                (phone, book_id, note),
            )
            await conn.commit()
        await self._mark_reader_state_stale(phone)
        return "added"

    async def get_want_note(
        self,
        phone: str,
        *,
        book_id: int | None = None,
        custom_title: str | None = None,
        custom_author: str | None = None,
    ) -> str | None:
        """Return existing want_note for a catalog or custom want row."""
        async with self.connection() as conn:
            if book_id is not None:
                cur = await conn.execute(
                    "SELECT want_note FROM want_list WHERE user_phone = ? AND book_id = ?",
                    (phone, book_id),
                )
                row = await cur.fetchone()
                if row and row[0]:
                    return str(row[0]).strip() or None
            title = (custom_title or "").strip()
            if title:
                cur = await conn.execute(
                    """
                    SELECT want_note FROM want_list_custom
                    WHERE user_phone = ? AND lower(title) = lower(?)
                    """,
                    (phone, title),
                )
                row = await cur.fetchone()
                if row and row[0]:
                    return str(row[0]).strip() or None
        return None

    async def set_want_note(
        self,
        phone: str,
        note: str | None,
        *,
        book_id: int | None = None,
        custom_title: str | None = None,
    ) -> None:
        """Overwrite want_note on catalog or custom want (caller merges first)."""
        cleaned = note.strip() if note and note.strip() else None
        async with self.connection() as conn:
            if book_id is not None:
                await conn.execute(
                    """
                    UPDATE want_list SET want_note = ?
                    WHERE user_phone = ? AND book_id = ?
                    """,
                    (cleaned, phone, book_id),
                )
            elif custom_title and custom_title.strip():
                await conn.execute(
                    """
                    UPDATE want_list_custom SET want_note = ?
                    WHERE user_phone = ? AND lower(title) = lower(?)
                    """,
                    (cleaned, phone, custom_title.strip()),
                )
            await conn.commit()

    async def merge_want_note(
        self,
        phone: str,
        incoming: str | None,
        *,
        book_id: int | None = None,
        custom_title: str | None = None,
        custom_author: str | None = None,
    ) -> str | None:
        """Append incoming reason to existing want_note (never silent overwrite)."""
        from app.provenance import merge_reason_notes

        existing = await self.get_want_note(
            phone,
            book_id=book_id,
            custom_title=custom_title,
            custom_author=custom_author,
        )
        merged = merge_reason_notes(existing, incoming, append=True)
        if merged != existing:
            await self.set_want_note(
                phone,
                merged,
                book_id=book_id,
                custom_title=custom_title,
            )
        return merged

    async def get_read_note(
        self,
        phone: str,
        *,
        book_id: int | None = None,
        custom_title: str | None = None,
    ) -> str | None:
        async with self.connection() as conn:
            if book_id is not None:
                cur = await conn.execute(
                    "SELECT read_note FROM read_list WHERE user_phone = ? AND book_id = ?",
                    (phone, book_id),
                )
                row = await cur.fetchone()
                if row and row[0]:
                    return str(row[0]).strip() or None
            title = (custom_title or "").strip()
            if title:
                cur = await conn.execute(
                    """
                    SELECT read_note FROM read_list_custom
                    WHERE user_phone = ? AND lower(title) = lower(?)
                    """,
                    (phone, title),
                )
                row = await cur.fetchone()
                if row and row[0]:
                    return str(row[0]).strip() or None
        return None

    async def set_read_note(
        self,
        phone: str,
        note: str | None,
        *,
        book_id: int | None = None,
        custom_title: str | None = None,
    ) -> None:
        cleaned = note.strip() if note and note.strip() else None
        async with self.connection() as conn:
            if book_id is not None:
                await conn.execute(
                    """
                    UPDATE read_list SET read_note = ?
                    WHERE user_phone = ? AND book_id = ?
                    """,
                    (cleaned, phone, book_id),
                )
            elif custom_title and custom_title.strip():
                await conn.execute(
                    """
                    UPDATE read_list_custom SET read_note = ?
                    WHERE user_phone = ? AND lower(title) = lower(?)
                    """,
                    (cleaned, phone, custom_title.strip()),
                )
            await conn.commit()

    async def merge_read_note(
        self,
        phone: str,
        incoming: str | None,
        *,
        book_id: int | None = None,
        custom_title: str | None = None,
    ) -> str | None:
        from app.provenance import merge_reason_notes

        existing = await self.get_read_note(
            phone, book_id=book_id, custom_title=custom_title
        )
        merged = merge_reason_notes(existing, incoming, append=True)
        if merged != existing:
            await self.set_read_note(
                phone,
                merged,
                book_id=book_id,
                custom_title=custom_title,
            )
        return merged

    async def append_reading_event(
        self,
        phone: str,
        *,
        event_type: str,
        book_id: int | None = None,
        custom_title: str | None = None,
        custom_author: str | None = None,
        event_text: str | None = None,
        metadata: dict[str, Any] | None = None,
        created_at: str | None = None,
    ) -> int:
        note = event_text.strip() if event_text and event_text.strip() else None
        meta_json = json.dumps(metadata) if metadata else None
        ts = created_at or datetime.utcnow().isoformat()
        async with self.connection() as conn:
            cur = await conn.execute(
                """
                INSERT INTO reading_events (
                    user_phone, book_id, custom_title, custom_author,
                    event_type, event_text, metadata_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    phone,
                    book_id,
                    custom_title,
                    custom_author,
                    event_type,
                    note,
                    meta_json,
                    ts,
                ),
            )
            await conn.commit()
            event_id = int(cur.lastrowid)
        from app.reading_events import EVENT_ABANDONED, EVENT_FINISHED, EVENT_IMPORTED
        from app.reading_sessions import EVENT_CLEARED_STARTED, EVENT_STARTED_READING

        if event_type in (
            EVENT_STARTED_READING,
            EVENT_CLEARED_STARTED,
            EVENT_FINISHED,
            EVENT_IMPORTED,
            EVENT_ABANDONED,
        ):
            await self._mark_reader_state_stale(phone)
        return event_id

    @staticmethod
    def _row_to_book_whisper(row: aiosqlite.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "whisper_token": row["whisper_token"],
            "sender_user_id": row["sender_user_id"],
            "sender_display_name": row["sender_display_name"],
            "book_id": row["book_id"],
            "custom_title": row["custom_title"],
            "custom_author": row["custom_author"],
            "source": row["source"],
            "sender_note": row["sender_note"],
            "created_at": row["created_at"],
            "expires_at": row["expires_at"],
            "redeemed_at": row["redeemed_at"],
            "redeemed_by_user_id": row["redeemed_by_user_id"],
            "recipient_tg_user_id": row["recipient_tg_user_id"]
            if "recipient_tg_user_id" in row.keys()
            else None,
        }

    async def create_book_whisper(
        self,
        *,
        sender_user_id: str,
        sender_display_name: str,
        sender_note: str,
        source: str,
        whisper_token: str,
        expires_at: str,
        book_id: int | None = None,
        custom_title: str | None = None,
        custom_author: str | None = None,
        created_at: str | None = None,
        recipient_tg_user_id: str | None = None,
    ) -> dict[str, Any]:
        ts = created_at or datetime.utcnow().isoformat()
        async with self.connection() as conn:
            cur = await conn.execute(
                """
                INSERT INTO book_whispers (
                    whisper_token, sender_user_id, sender_display_name,
                    book_id, custom_title, custom_author,
                    source, sender_note, created_at, expires_at,
                    recipient_tg_user_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    whisper_token,
                    sender_user_id,
                    sender_display_name,
                    book_id,
                    custom_title,
                    custom_author,
                    source,
                    sender_note.strip(),
                    ts,
                    expires_at,
                    recipient_tg_user_id,
                ),
            )
            await conn.commit()
            whisper_id = int(cur.lastrowid)
        row = await self.get_book_whisper_by_id(whisper_id)
        assert row is not None
        return row

    async def get_book_whisper_by_id(self, whisper_id: int) -> dict[str, Any] | None:
        async with self.connection() as conn:
            cur = await conn.execute(
                "SELECT * FROM book_whispers WHERE id = ?",
                (whisper_id,),
            )
            row = await cur.fetchone()
        if not row:
            return None
        return self._row_to_book_whisper(row)

    async def get_book_whisper_by_token(self, whisper_token: str) -> dict[str, Any] | None:
        token = whisper_token.strip()
        if not token:
            return None
        async with self.connection() as conn:
            cur = await conn.execute(
                "SELECT * FROM book_whispers WHERE whisper_token = ?",
                (token,),
            )
            row = await cur.fetchone()
        if not row:
            return None
        return self._row_to_book_whisper(row)

    async def mark_whisper_redeemed(
        self,
        whisper_token: str,
        *,
        redeemed_by_user_id: str,
        redeemed_at: str | None = None,
    ) -> dict[str, Any] | None:
        ts = redeemed_at or datetime.utcnow().isoformat()
        async with self.connection() as conn:
            await conn.execute(
                """
                UPDATE book_whispers
                SET redeemed_at = ?, redeemed_by_user_id = ?
                WHERE whisper_token = ? AND redeemed_at IS NULL
                """,
                (ts, redeemed_by_user_id, whisper_token.strip()),
            )
            await conn.commit()
        return await self.get_book_whisper_by_token(whisper_token)

    async def update_book_whisper_recipient(
        self,
        whisper_token: str,
        recipient_tg_user_id: str,
    ) -> dict[str, Any] | None:
        token = whisper_token.strip()
        recipient = recipient_tg_user_id.strip()
        if not token or not recipient:
            return None
        async with self.connection() as conn:
            await conn.execute(
                """
                UPDATE book_whispers
                SET recipient_tg_user_id = ?
                WHERE whisper_token = ?
                """,
                (recipient, token),
            )
            await conn.commit()
        return await self.get_book_whisper_by_token(token)

    async def list_pending_whispers_for_recipient(
        self,
        recipient_tg_user_id: str,
        *,
        now: str | None = None,
    ) -> list[dict[str, Any]]:
        """Unredeemed, unexpired whispers addressed to this Telegram user."""
        recipient = recipient_tg_user_id.strip()
        if not recipient:
            return []
        ts = now or datetime.utcnow().isoformat()
        async with self.connection() as conn:
            cur = await conn.execute(
                """
                SELECT * FROM book_whispers
                WHERE recipient_tg_user_id = ?
                  AND redeemed_at IS NULL
                  AND expires_at > ?
                ORDER BY created_at ASC, id ASC
                """,
                (recipient, ts),
            )
            rows = await cur.fetchall()
        return [self._row_to_book_whisper(r) for r in rows]

    async def count_reading_events(self, phone: str) -> int:
        async with self.connection() as conn:
            cur = await conn.execute(
                "SELECT COUNT(*) AS n FROM reading_events WHERE user_phone = ?",
                (phone,),
            )
            row = await cur.fetchone()
            return int(row["n"]) if row else 0

    async def get_reading_events(
        self,
        phone: str,
        *,
        book_id: int | None = None,
        custom_title: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        clauses = ["user_phone = ?"]
        params: list[Any] = [phone]
        if book_id is not None:
            clauses.append("book_id = ?")
            params.append(book_id)
        if custom_title is not None:
            clauses.append("LOWER(custom_title) = LOWER(?)")
            params.append(custom_title)
        params.append(limit)
        sql = f"""
            SELECT *
            FROM reading_events
            WHERE {' AND '.join(clauses)}
            ORDER BY id ASC
            LIMIT ?
        """
        async with self.connection() as conn:
            cur = await conn.execute(sql, params)
            rows = await cur.fetchall()
        out: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            raw_meta = item.get("metadata_json")
            item["metadata"] = json.loads(raw_meta) if raw_meta else {}
            out.append(item)
        return out

    async def insert_friend_recommendation(
        self,
        *,
        sender_phone: str,
        receiver_phone: str,
        message: str,
        book_id: int | None = None,
        custom_title: str | None = None,
        custom_author: str | None = None,
        created_at: str | None = None,
    ) -> int:
        ts = created_at or datetime.utcnow().isoformat()
        note = message.strip()
        async with self.connection() as conn:
            cur = await conn.execute(
                """
                INSERT INTO friend_recommendations (
                    sender_phone, receiver_phone, book_id,
                    custom_title, custom_author, message, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sender_phone,
                    receiver_phone,
                    book_id,
                    custom_title,
                    custom_author,
                    note,
                    ts,
                ),
            )
            await conn.commit()
            return int(cur.lastrowid)

    async def list_friend_recommendations(
        self,
        receiver_phone: str,
        *,
        sender_phone: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        clauses = ["receiver_phone = ?"]
        params: list[Any] = [receiver_phone]
        if sender_phone is not None:
            clauses.append("sender_phone = ?")
            params.append(sender_phone)
        params.append(limit)
        sql = f"""
            SELECT *
            FROM friend_recommendations
            WHERE {' AND '.join(clauses)}
            ORDER BY id DESC
            LIMIT ?
        """
        async with self.connection() as conn:
            cur = await conn.execute(sql, params)
            return [dict(row) for row in await cur.fetchall()]

    async def get_latest_whisper_sender_display_name(
        self,
        sender_user_id: str,
    ) -> str | None:
        async with self.connection() as conn:
            cur = await conn.execute(
                """
                SELECT sender_display_name
                FROM book_whispers
                WHERE sender_user_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (sender_user_id,),
            )
            row = await cur.fetchone()
        if not row:
            return None
        name = str(row["sender_display_name"] or "").strip()
        return name or None

    async def remove_from_want_list(self, phone: str, book_id: int) -> bool:
        async with self.connection() as conn:
            cur = await conn.execute(
                "DELETE FROM want_list WHERE user_phone = ? AND book_id = ?",
                (phone, book_id),
            )
            await conn.commit()
        if cur.rowcount > 0:
            await self._mark_reader_state_stale(phone)
            return True
        return False

    async def remove_custom_want(self, phone: str, title: str) -> bool:
        async with self.connection() as conn:
            cur = await conn.execute(
                "DELETE FROM want_list_custom WHERE user_phone = ? AND LOWER(title) = LOWER(?)",
                (phone, title),
            )
            await conn.commit()
        if cur.rowcount > 0:
            await self._mark_reader_state_stale(phone)
            return True
        return False

    async def remove_from_read_list(self, phone: str, book_id: int) -> bool:
        async with self.connection() as conn:
            cur = await conn.execute(
                "DELETE FROM read_list WHERE user_phone = ? AND book_id = ?",
                (phone, book_id),
            )
            await conn.commit()
        if cur.rowcount > 0:
            await self._mark_reader_state_stale(phone)
            return True
        return False

    async def remove_custom_read(self, phone: str, title: str) -> bool:
        async with self.connection() as conn:
            cur = await conn.execute(
                "DELETE FROM read_list_custom WHERE user_phone = ? AND LOWER(title) = LOWER(?)",
                (phone, title),
            )
            await conn.commit()
        if cur.rowcount > 0:
            await self._mark_reader_state_stale(phone)
            return True
        return False

    async def get_book_by_id(
        self,
        book_id: int,
        *,
        phone: str | None = None,
        prefer_title: str | None = None,
    ) -> dict[str, Any] | None:
        async with self.connection() as conn:
            row, _tbl = await self._resolve_catalog_row_for_id(
                conn,
                int(book_id),
                phone=phone,
                prefer_title=prefer_title,
            )
            return row

    async def set_book_cover(
        self,
        book_id: int,
        *,
        cover_url: str | None = None,
        cover_olid: str | None = None,
        prefer_title: str | None = None,
    ) -> bool:
        """Persist cover keys on whichever catalog table owns ``book_id``."""
        url = (cover_url or "").strip() or None
        olid = (cover_olid or "").strip() or None
        if not url and not olid:
            return False
        sets: list[str] = []
        params: list[Any] = []
        if url:
            sets.append("cover_url = ?")
            params.append(url)
        if olid:
            sets.append("cover_olid = ?")
            params.append(olid)
        params.append(book_id)
        async with self.connection() as conn:
            _row, tbl = await self._resolve_catalog_row_for_id(
                conn, int(book_id), prefer_title=prefer_title
            )
            tables = [tbl] if tbl else []
            for candidate in (self._books_tbl(), self._alt_books_tbl()):
                if candidate not in tables:
                    tables.append(candidate)
            for table in tables:
                if not table:
                    continue
                cur = await conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                    (table,),
                )
                if not await cur.fetchone():
                    continue
                cur = await conn.execute(
                    f"UPDATE {table} SET {', '.join(sets)} WHERE id = ?",
                    params,
                )
                if cur.rowcount > 0:
                    await conn.commit()
                    return True
            return False

    async def get_books_by_ids(self, book_ids: list[int]) -> list[dict[str, Any]]:
        if not book_ids:
            return []
        tbl = self._books_tbl()
        async with self.connection() as conn:
            placeholders = ",".join("?" * len(book_ids))
            cur = await conn.execute(
                f"SELECT * FROM {tbl} WHERE id IN ({placeholders})",
                book_ids,
            )
            rows = await cur.fetchall()
            by_id = {row["id"]: self._normalize_catalog_row(dict(row)) for row in rows}
            return [by_id[bid] for bid in book_ids if bid in by_id]

    async def search_books_by_title_author(
        self,
        title: str | None = None,
        author: str | None = None,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        from app.ingest_title import title_for_catalog_search
        from app.list_match_utils import title_sql_like_needles

        tbl = self._books_tbl()
        async with self.connection() as conn:
            conditions: list[str] = []
            params: list[Any] = []
            order_params: list[Any] = []
            if title:
                # Fold accents so "Máster" still matches catalog "Master".
                # Also OR and/& needles so Angels and Demons hits Angels & Demons.
                needles = title_sql_like_needles(title)
                title_lower = needles[0] if needles else title_for_catalog_search(title).lower()
                if len(needles) <= 1:
                    conditions.append("LOWER(title) LIKE ?")
                    params.append(f"%{title_lower}%")
                else:
                    conditions.append(
                        "(" + " OR ".join("LOWER(title) LIKE ?" for _ in needles) + ")"
                    )
                    params.extend(f"%{n}%" for n in needles)
                order_params.extend([title_lower, f"{title_lower}%"])
            if author:
                author_lower = title_for_catalog_search(author).lower()
                conditions.append("LOWER(author) LIKE ?")
                params.append(f"%{author_lower}%")
            if not conditions:
                return []
            where = " AND ".join(conditions)
            order_clause = ""
            if title:
                order_clause = """
                    ORDER BY
                        CASE
                            WHEN LOWER(title) = ? THEN 0
                            WHEN LOWER(title) LIKE ? THEN 1
                            ELSE 2
                        END,
                        LENGTH(title) ASC,
                        avg_rating IS NULL,
                        avg_rating DESC
                """
            else:
                order_clause = "ORDER BY avg_rating IS NULL, avg_rating DESC"
            cur = await conn.execute(
                f"SELECT * FROM {tbl} WHERE {where} {order_clause} LIMIT ?",
                (*params, *order_params, limit),
            )
            return [self._normalize_catalog_row(dict(row)) for row in await cur.fetchall()]

    async def fetch_rating_pool(
        self,
        exclude_ids: set[int] | None = None,
        pool_size: int | None = None,
    ) -> list[dict[str, Any]]:
        """Load top-rated catalog rows (with embeddings) for retrieve pipeline."""
        exclude_ids = exclude_ids or set()
        if pool_size is None:
            pool_size = vector_candidate_pool_size()
        tbl = self._books_tbl()
        cols = self._catalog_pool_columns()
        async with self.connection() as conn:
            if exclude_ids and len(exclude_ids) < 400:
                placeholders = ",".join("?" * len(exclude_ids))
                sql = f"""
                    SELECT {cols}
                    FROM {tbl}
                    WHERE id NOT IN ({placeholders})
                    ORDER BY avg_rating IS NULL, avg_rating DESC
                    LIMIT ?
                """
                params: tuple[Any, ...] = (*exclude_ids, pool_size)
            else:
                sql = f"""
                    SELECT {cols}
                    FROM {tbl}
                    ORDER BY avg_rating IS NULL, avg_rating DESC
                    LIMIT ?
                """
                params = (pool_size,)
            cur = await conn.execute(sql, params)
            rows = await cur.fetchall()

        out: list[dict[str, Any]] = []
        for row in rows:
            bid = row["id"]
            if bid in exclude_ids:
                continue
            out.append(self._normalize_catalog_row(dict(row)))
        return filter_catalog_rows(out)

    async def fetch_similarity_pool(
        self,
        query_embedding: np.ndarray,
        exclude_ids: set[int] | None = None,
        pool_size: int | None = None,
    ) -> list[dict[str, Any]]:
        """Rank full catalog by embedding similarity (OL path — not rating-first)."""
        exclude_ids = exclude_ids or set()
        pool_size = pool_size or vector_candidate_pool_size()
        tbl = self._books_tbl()
        cols = self._catalog_pool_columns()

        query = query_embedding.astype(np.float32)
        query = query / (np.linalg.norm(query) + 1e-8)

        async with self.connection() as conn:
            cur = await conn.execute(f"SELECT {cols} FROM {tbl}")
            rows = await cur.fetchall()

        scored: list[tuple[float, dict[str, Any]]] = []
        for row in rows:
            book = dict(row)
            bid = book.get("id")
            if bid is None or bid in exclude_ids:
                continue
            blob = book.get("embedding")
            if not blob:
                continue
            vec = blob_to_embedding(blob).astype(np.float32)
            vec = vec / (np.linalg.norm(vec) + 1e-8)
            sim = float(np.dot(vec, query))
            scored.append((sim, book))

        scored.sort(key=lambda item: -item[0])
        out: list[dict[str, Any]] = []
        for sim, raw in scored[:pool_size]:
            book = self._normalize_catalog_row(raw)
            book["score"] = sim
            out.append(book)
        return filter_catalog_rows(out)

    async def fetch_retrieve_pool(
        self,
        query_embedding: np.ndarray,
        exclude_ids: set[int] | None = None,
        pool_size: int | None = None,
    ) -> list[dict[str, Any]]:
        """Similarity-ranked pool for OL; legacy rating pool for Goodreads."""
        if using_openlibrary_catalog():
            return await self.fetch_similarity_pool(
                query_embedding, exclude_ids=exclude_ids, pool_size=pool_size
            )
        return await self.fetch_rating_pool(exclude_ids=exclude_ids, pool_size=pool_size)

    async def vector_search(
        self,
        query_embedding: np.ndarray,
        exclude_ids: set[int] | None = None,
        top_k: int = 20,
    ) -> list[dict[str, Any]]:
        exclude_ids = exclude_ids or set()
        pool_size = vector_candidate_pool_size()
        tbl = self._books_tbl()
        async with self.connection() as conn:
            if exclude_ids and len(exclude_ids) < 400:
                placeholders = ",".join("?" * len(exclude_ids))
                sql = f"""
                    SELECT id, title, author, isbn13, genres, avg_rating, description, embedding
                    FROM {tbl}
                    WHERE id NOT IN ({placeholders})
                    ORDER BY avg_rating IS NULL, avg_rating DESC
                    LIMIT ?
                """
                params: tuple[Any, ...] = (*exclude_ids, pool_size)
            else:
                sql = f"""
                    SELECT id, title, author, isbn13, genres, avg_rating, description, embedding
                    FROM {tbl}
                    ORDER BY avg_rating IS NULL, avg_rating DESC
                    LIMIT ?
                """
                params = (pool_size,)
            cur = await conn.execute(sql, params)
            rows = await cur.fetchall()

        if not rows:
            return []

        ids: list[int] = []
        embeddings: list[np.ndarray] = []
        meta: list[dict[str, Any]] = []
        for row in rows:
            bid = row["id"]
            if bid in exclude_ids:
                continue
            ids.append(bid)
            embeddings.append(blob_to_embedding(row["embedding"]))
            meta.append(
                {
                    "id": bid,
                    "title": row["title"],
                    "author": row["author"],
                    "isbn13": row["isbn13"],
                    "genres": row["genres"],
                    "avg_rating": row["avg_rating"],
                    "description": row["description"],
                }
            )

        if not embeddings:
            return []

        matrix = np.vstack(embeddings)
        query = query_embedding.astype(np.float32)
        query_norm = query / (np.linalg.norm(query) + 1e-8)
        norms = np.linalg.norm(matrix, axis=1, keepdims=True) + 1e-8
        sims = (matrix / norms) @ query_norm
        top_indices = np.argsort(sims)[::-1][:top_k]

        results = []
        for idx in top_indices:
            book = meta[idx].copy()
            book["score"] = float(sims[idx])
            results.append(book)
        return results

    async def log_interaction(
        self,
        phone: str,
        user_msg: str,
        intent: str,
        bot_msg: str,
        book_ids_recommended: list[int] | None = None,
        latency_ms: int | None = None,
        parse_fail: bool = False,
        node_timings_ms: dict[str, int] | None = None,
        *,
        action_plan: list[str] | None = None,
        entities: dict[str, Any] | None = None,
        user_feedback: str | None = None,
        weak_match: bool = False,
        discuss_guard_triggered: bool = False,
    ) -> int:
        async with self.connection() as conn:
            cur = await conn.execute(
                """
                INSERT INTO interactions
                    (user_phone, user_msg, intent, bot_msg, book_ids_recommended,
                     latency_ms, parse_fail, node_timings_ms, action_plan_json,
                     entities_json, user_feedback, weak_match, discuss_guard_triggered)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    phone,
                    user_msg,
                    intent,
                    bot_msg,
                    json.dumps(book_ids_recommended or []),
                    latency_ms,
                    int(parse_fail),
                    json.dumps(node_timings_ms or {}),
                    json.dumps(action_plan or []),
                    json.dumps(entities or {}),
                    user_feedback,
                    int(weak_match),
                    int(discuss_guard_triggered),
                ),
            )
            await conn.commit()
            return cur.lastrowid or 0

    async def flag_last_interaction_feedback(self, phone: str, feedback: str) -> int | None:
        """Attach user feedback to the most recent turn (not the feedback message itself)."""
        async with self.connection() as conn:
            cur = await conn.execute(
                """
                SELECT id FROM interactions
                WHERE user_phone = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (phone,),
            )
            row = await cur.fetchone()
            if not row:
                return None
            interaction_id = row["id"]
            await conn.execute(
                "UPDATE interactions SET user_feedback = ? WHERE id = ?",
                (feedback, interaction_id),
            )
            await conn.commit()
            return interaction_id

    async def get_interaction_metrics(self) -> dict[str, Any]:
        """Aggregate stats for dashboard / review script."""
        async with self.connection() as conn:
            cur = await conn.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    COALESCE(AVG(parse_fail), 0) AS parse_fail_rate,
                    COALESCE(AVG(latency_ms), 0) AS avg_latency_ms,
                    COALESCE(SUM(CASE WHEN user_feedback IS NOT NULL THEN 1 ELSE 0 END), 0)
                        AS feedback_count,
                    COALESCE(SUM(CASE WHEN weak_match = 1 THEN 1 ELSE 0 END), 0)
                        AS weak_match_count,
                    COALESCE(SUM(CASE WHEN discuss_guard_triggered = 1 THEN 1 ELSE 0 END), 0)
                        AS discuss_guard_count
                FROM interactions
                """
            )
            summary = dict(await cur.fetchone())

            cur = await conn.execute(
                """
                SELECT latency_ms FROM interactions
                WHERE latency_ms IS NOT NULL
                ORDER BY latency_ms
                """
            )
            latencies = [r["latency_ms"] for r in await cur.fetchall()]
            if latencies:
                p95_idx = max(0, int(len(latencies) * 0.95) - 1)
                summary["p95_latency_ms"] = latencies[p95_idx]
            else:
                summary["p95_latency_ms"] = 0

            cur = await conn.execute(
                """
                SELECT intent, COUNT(*) AS cnt FROM interactions
                GROUP BY intent ORDER BY cnt DESC
                """
            )
            summary["by_intent"] = {r["intent"]: r["cnt"] for r in await cur.fetchall()}

            cur = await conn.execute(
                """
                SELECT action_plan_json, COUNT(*) AS cnt FROM interactions
                WHERE action_plan_json IS NOT NULL AND action_plan_json != '[]'
                GROUP BY action_plan_json
                ORDER BY cnt DESC
                LIMIT 15
                """
            )
            summary["by_action_plan"] = {
                r["action_plan_json"]: r["cnt"] for r in await cur.fetchall()
            }

            return summary

    async def list_interactions(
        self,
        *,
        limit: int = 50,
        phone: str | None = None,
        feedback_only: bool = False,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if phone:
            clauses.append("user_phone = ?")
            params.append(phone)
        if feedback_only:
            clauses.append("user_feedback IS NOT NULL")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        async with self.connection() as conn:
            cur = await conn.execute(
                f"""
                SELECT id, user_phone, timestamp, user_msg, intent, bot_msg,
                       book_ids_recommended, latency_ms, parse_fail, node_timings_ms,
                       action_plan_json, entities_json, user_feedback,
                       weak_match, discuss_guard_triggered
                FROM interactions
                {where}
                ORDER BY id DESC
                LIMIT ?
                """,
                params,
            )
            rows = await cur.fetchall()
        out: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["book_ids_recommended"] = json.loads(item.get("book_ids_recommended") or "[]")
            item["node_timings_ms"] = json.loads(item.get("node_timings_ms") or "{}")
            item["action_plan"] = json.loads(item.get("action_plan_json") or "[]")
            item["entities"] = json.loads(item.get("entities_json") or "{}")
            out.append(item)
        return out

    async def get_recent_interactions(self, phone: str, limit: int = 6) -> list[dict[str, Any]]:
        async with self.connection() as conn:
            cur = await conn.execute(
                """
                SELECT user_msg, bot_msg, intent, book_ids_recommended
                FROM interactions
                WHERE user_phone = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (phone, limit),
            )
            rows = await cur.fetchall()

        out: list[dict[str, Any]] = []
        for row in reversed(rows):
            out.append(
                {
                    "user_msg": row["user_msg"],
                    "bot_msg": row["bot_msg"],
                    "intent": row["intent"],
                    "book_ids_recommended": json.loads(row["book_ids_recommended"] or "[]"),
                }
            )
        return out

    async def get_last_recommendations(self, phone: str) -> list[int]:
        async with self.connection() as conn:
            cur = await conn.execute(
                """
                SELECT book_ids_recommended FROM interactions
                WHERE user_phone = ? AND book_ids_recommended IS NOT NULL AND book_ids_recommended != '[]'
                ORDER BY id DESC LIMIT 1
                """,
                (phone,),
            )
            row = await cur.fetchone()
            if not row or not row["book_ids_recommended"]:
                return []
            return json.loads(row["book_ids_recommended"])

    async def get_prior_recommended_books(self, phone: str, *, limit: int = 50) -> list[dict[str, Any]]:
        """All books recommended in recent turns (for session work exclusion)."""
        async with self.connection() as conn:
            cur = await conn.execute(
                """
                SELECT book_ids_recommended FROM interactions
                WHERE user_phone = ?
                  AND book_ids_recommended IS NOT NULL
                  AND book_ids_recommended != '[]'
                ORDER BY id DESC
                LIMIT ?
                """,
                (phone, limit),
            )
            rows = await cur.fetchall()

        all_ids: list[int] = []
        seen: set[int] = set()
        for row in rows:
            for bid in json.loads(row["book_ids_recommended"] or "[]"):
                if bid not in seen:
                    all_ids.append(int(bid))
                    seen.add(int(bid))
        if not all_ids:
            return []
        return await self.get_books_by_ids(all_ids)

    async def count_books(self) -> int:
        tbl = self._books_tbl()
        async with self.connection() as conn:
            cur = await conn.execute(f"SELECT COUNT(*) AS cnt FROM {tbl}")
            row = await cur.fetchone()
            return row["cnt"] if row else 0
