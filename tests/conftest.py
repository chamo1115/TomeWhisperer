"""Pytest fixtures for TomeWhisperer tests."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
import pytest_asyncio

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("DATABASE_PATH", str(ROOT / "data" / "test_tomewhisperer.db"))
os.environ["CATALOG_SOURCE"] = "goodreads"
os.environ.setdefault("OLLAMA_BASE_URL", "http://localhost:11434")
os.environ.setdefault("OLLAMA_MODEL", "qwen2.5:14b")
os.environ.setdefault("OLLAMA_INTENT_MODEL", "qwen2.5:14b")

from app.store import Store, embedding_to_blob


SAMPLE_BOOKS = [
    {
        "id": 1,
        "title": "The Martian",
        "author": "Andy Weir",
        "isbn13": "9780553418026",
        "genres": "science-fiction",
        "avg_rating": 4.4,
        "description": "An astronaut stranded on Mars fights to survive.",
    },
    {
        "id": 2,
        "title": "Project Hail Mary",
        "author": "Andy Weir",
        "isbn13": "9780593135204",
        "genres": "science-fiction",
        "avg_rating": 4.5,
        "description": "A lone astronaut must save humanity from extinction.",
    },
    {
        "id": 3,
        "title": "Dune",
        "author": "Frank Herbert",
        "isbn13": "9780441172719",
        "genres": "science-fiction,fantasy",
        "avg_rating": 4.2,
        "description": "Politics and desert planet Arrakis.",
    },
    {
        "id": 4,
        "title": "The Hitchhiker's Guide to the Galaxy",
        "author": "Douglas Adams",
        "isbn13": "9780345391803",
        "genres": "science-fiction,comedy",
        "avg_rating": 4.2,
        "description": "Absurdist space adventure.",
    },
]


def _fake_embedding(seed: int) -> bytes:
    rng = np.random.default_rng(seed)
    vec = rng.random(384, dtype=np.float32)
    vec /= np.linalg.norm(vec) + 1e-8
    return embedding_to_blob(vec)


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def bind_stores(test_store):
    """Point graph nodes and run_agent logging at the per-test database."""
    import app.nodes.intake as intake
    import app.nodes.recommend as recommend
    import app.nodes.retrieve as retrieve
    import app.nodes.update as update

    intake.store = test_store
    retrieve.store = test_store
    recommend.store = test_store
    update.store = test_store

    with patch("app.store.Store", return_value=test_store):
        yield


@pytest_asyncio.fixture
async def test_store(tmp_path):
    db_path = tmp_path / "test.db"
    os.environ["DATABASE_PATH"] = str(db_path)
    store = Store(db_path)
    await store.init_schema()

    async with store.connection() as conn:
        for book in SAMPLE_BOOKS:
            await conn.execute(
                """
                INSERT INTO books
                    (id, goodreads_id, title, author, isbn13, genres, avg_rating, page_count, description, embedding)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    book["id"],
                    book["id"],
                    book["title"],
                    book["author"],
                    book["isbn13"],
                    book["genres"],
                    book["avg_rating"],
                    300,
                    book["description"],
                    _fake_embedding(book["id"]),
                ),
            )
        await conn.commit()

    yield store

    if db_path.exists():
        db_path.unlink()
