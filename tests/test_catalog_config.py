"""Tests for catalog source feature flag."""

from __future__ import annotations

import importlib

import pytest


def _reload():
    import app.catalog_config as mod

    return importlib.reload(mod)


def test_default_goodreads(monkeypatch):
    monkeypatch.delenv("CATALOG_SOURCE", raising=False)
    mod = _reload()
    assert mod.catalog_source() == "goodreads"
    assert mod.books_table() == "books"


@pytest.mark.parametrize("val", ["openlibrary", "ol", "open_library"])
def test_openlibrary_aliases(monkeypatch, val):
    monkeypatch.setenv("CATALOG_SOURCE", val)
    monkeypatch.delenv("VECTOR_CANDIDATE_POOL", raising=False)
    mod = _reload()
    assert mod.catalog_source() == "openlibrary"
    assert mod.books_table() == "books_ol"
    assert mod.vector_candidate_pool_size() == 800


def test_goodreads_pool_default(monkeypatch):
    monkeypatch.setenv("CATALOG_SOURCE", "goodreads")
    monkeypatch.delenv("VECTOR_CANDIDATE_POOL", raising=False)
    mod = _reload()
    assert mod.vector_candidate_pool_size() == 25000


@pytest.mark.asyncio
async def test_books_ol_schema_created(test_store):
    async with test_store.connection() as conn:
        cur = await conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='books_ol'"
        )
        assert await cur.fetchone() is not None
