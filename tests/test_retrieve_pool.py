"""Tests for read-list → catalog resolution and similarity pool."""

from __future__ import annotations

import numpy as np
import pytest

from app.read_list_catalog import resolve_catalog_books_for_read_list
from app.store import Store, embedding_to_blob


@pytest.mark.asyncio
async def test_resolve_unknown_author_by_title(tmp_path, monkeypatch):
    monkeypatch.setenv("CATALOG_SOURCE", "openlibrary")
    db = tmp_path / "t.db"
    store = Store(db)
    await store.init_schema()

    blob = embedding_to_blob(np.ones(384, dtype=np.float32))
    async with store.connection() as conn:
        await conn.execute(
            """
            INSERT INTO books_ol (
                ol_work_key, title, author, avg_rating, embedding,
                tropes, search_text_blob, llm_pitch_snippet
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "/works/OL451W",
                "Fahrenheit 451",
                "Ray Bradbury",
                4.5,
                blob,
                '["dystopian", "literary-fiction"]',
                "Fahrenheit 451 Ray Bradbury dystopian",
                "A fireman questions his role in a book-burning society.",
            ),
        )
        await conn.commit()

    read_list = [{"title": "Fahrenheit 451", "author": "Unknown"}]
    books = await resolve_catalog_books_for_read_list(store, read_list)
    assert len(books) == 1
    assert books[0]["title"] == "Fahrenheit 451"
    assert "Bradbury" in books[0]["author"]


@pytest.mark.asyncio
async def test_fetch_similarity_pool_ranks_by_embedding(tmp_path, monkeypatch):
    monkeypatch.setenv("CATALOG_SOURCE", "openlibrary")
    store = Store(tmp_path / "sim.db")
    await store.init_schema()

    close = np.zeros(384, dtype=np.float32)
    close[0] = 1.0
    far = np.zeros(384, dtype=np.float32)
    far[-1] = 1.0

    async with store.connection() as conn:
        await conn.execute(
            """
            INSERT INTO books_ol (
                ol_work_key, title, author, avg_rating, embedding, genres, description,
                search_text_blob, llm_pitch_snippet
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?), (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "/works/OL1W",
                "Popular Low Match",
                "Author A",
                5.0,
                embedding_to_blob(far),
                "fiction",
                "A novel about distant themes.",
                "Popular Low Match fiction",
                "A distant novel.",
                "/works/OL2W",
                "Literary Match",
                "Author B",
                3.0,
                embedding_to_blob(close),
                "fiction, literary fiction",
                "A literary novel with depth.",
                "Literary Match literary fiction",
                "A deep literary novel.",
            ),
        )
        await conn.commit()

    query = close / (np.linalg.norm(close) + 1e-8)
    pool = await store.fetch_similarity_pool(query, exclude_ids=set(), pool_size=2)
    assert pool[0]["title"] == "Literary Match"


@pytest.mark.asyncio
async def test_prior_recs_not_excluded_without_flag(tmp_path, monkeypatch):
    """Generic rec should not drop prior session picks from the pool."""
    monkeypatch.setenv("CATALOG_SOURCE", "openlibrary")
    from app.nodes import retrieve as retrieve_mod

    calls: dict[str, object] = {}

    class FakeStore:
        async def get_prior_recommended_books(self, phone):
            return [{"id": 99, "title": "Prior Pick", "author": "Someone"}]

        async def get_read_list(self, phone):
            return []

        async def get_want_list(self, phone):
            return []

        async def fetch_retrieve_pool(self, query_embedding, exclude_ids=None, pool_size=None):
            calls["exclude_ids"] = set(exclude_ids or set())
            return [{"id": 1, "title": "A", "embedding": b"", "avg_rating": 4.0}]

        async def get_books_by_ids(self, ids):
            return []

    async def fake_taste(store, read_list):
        return {
            "summary": "",
            "search_summary": "",
            "catalog_books": [{"title": "Animal Farm"}],
        }

    async def fake_query_ctx(*args, **kwargs):
        from app.rec_query_decompose import DecomposedRecQuery, RetrieveQueryContext

        return RetrieveQueryContext(
            blob="literary-fiction dystopian",
            decomposed=DecomposedRecQuery(),
            source="rules",
        )

    monkeypatch.setattr(retrieve_mod, "store", FakeStore())
    monkeypatch.setattr(retrieve_mod, "build_read_taste_context", fake_taste)
    monkeypatch.setattr(retrieve_mod, "build_retrieve_query_context", fake_query_ctx)
    monkeypatch.setattr(retrieve_mod, "embed_text", lambda q: np.ones(384, dtype=np.float32))
    monkeypatch.setattr(retrieve_mod, "blend_query_with_read_embeddings", lambda q, b: q)
    monkeypatch.setattr(retrieve_mod, "run_retrieve_pipeline", lambda *a, **k: [{"id": 1}])
    monkeypatch.setattr(retrieve_mod, "reranker_enabled", lambda: False)

    state = {
        "action_plan": ["recommend"],
        "read_list": [{"title": "Animal Farm"}],
        "want_list": [],
        "phone": "+1",
        "user_msg": "recommend my next book",
        "entities": {},
        "stream": None,
    }
    await retrieve_mod.retrieve_node(state)
    assert 99 not in calls["exclude_ids"]
