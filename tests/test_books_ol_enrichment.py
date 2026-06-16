"""Tests for books_ol enrichment columns (M1.6 step 1)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from app.books_ol_enrichment import (
    ENRICHMENT_DB_COLUMNS,
    extract_enrichment_for_db,
    has_enrichment_in_db,
    normalize_enrichment_fields,
    parse_json_list_field,
)
from app.catalog_pitches import enrichment_pitch_for_book
from app.store import Store, embedding_to_blob


def test_extract_enrichment_for_db_from_jsonl_row():
    row = {
        "title": "Dune",
        "author": "Frank Herbert",
        "target_audience": "Adult",
        "structural_complexity": "Dense",
        "content_intensity": "Gritty",
        "pacing": "slow-burn",
        "tropes": ["survival", "political-intrigue"],
        "themes": ["power", "ecology"],
        "search_text_blob": "Dune Frank Herbert survival political-intrigue",
        "llm_pitch_snippet": "A desert planet politics saga with ecological depth.",
        "enrichment_version": "m1.75c-poc-1",
        "enrichment_source": "ollama_poc_v1",
        "enrichment_tier": "A",
    }
    out = extract_enrichment_for_db(row)
    assert json.loads(out["tropes"]) == ["survival", "political-intrigue"]
    assert out["llm_pitch_snippet"].startswith("A desert")
    assert out["pacing"] == "slow-burn"


def test_normalize_enrichment_fields_parses_json_lists():
    book = normalize_enrichment_fields(
        {"id": 1, "tropes": '["gothic", "ghost-story"]', "themes": "redemption, guilt"}
    )
    assert book["tropes"] == ["gothic", "ghost-story"]
    assert book["themes"] == ["redemption", "guilt"]


def test_has_enrichment_in_db():
    assert has_enrichment_in_db({"search_text_blob": "foo"})
    assert has_enrichment_in_db({"tropes": '["survival"]'})
    assert not has_enrichment_in_db({"title": "X"})


@pytest.mark.asyncio
async def test_books_ol_enrichment_schema_migration(tmp_path):
    db_path = tmp_path / "ol.db"
    store = Store(db_path)
    await store.init_schema()

    async with store.connection() as conn:
        cur = await conn.execute("PRAGMA table_info(books_ol)")
        cols = {row[1] for row in await cur.fetchall()}
    for col in ENRICHMENT_DB_COLUMNS:
        assert col in cols


@pytest.mark.asyncio
async def test_upsert_books_ol_enrichment_columns(tmp_path, monkeypatch):
    monkeypatch.setenv("CATALOG_SOURCE", "openlibrary")
    db_path = tmp_path / "ol.db"
    store = Store(db_path)
    await store.init_schema()

    blob = embedding_to_blob(np.ones(384, dtype=np.float32))
    enrichment = extract_enrichment_for_db(
        {
            "tropes": ["survival"],
            "themes": ["isolation"],
            "search_text_blob": "The Martian Andy Weir survival",
            "llm_pitch_snippet": "An astronaut fights to survive on Mars.",
            "target_audience": "Adult",
            "pacing": "fast-paced",
            "enrichment_version": "m1.75c-poc-1",
        }
    )

    async with store.connection() as conn:
        await conn.execute(
            f"""
            INSERT INTO books_ol (
                ol_work_key, title, author, embedding,
                {", ".join(ENRICHMENT_DB_COLUMNS)}
            ) VALUES (?, ?, ?, ?, {", ".join("?" * len(ENRICHMENT_DB_COLUMNS))})
            """,
            (
                "/works/OL1W",
                "The Martian",
                "Andy Weir",
                blob,
                *[enrichment[c] for c in ENRICHMENT_DB_COLUMNS],
            ),
        )
        await conn.commit()

    books = await store.get_books_by_ids([1])
    assert len(books) == 1
    book = books[0]
    assert book["tropes"] == ["survival"]
    assert book["llm_pitch_snippet"].startswith("An astronaut")
    assert enrichment_pitch_for_book(book) == book["llm_pitch_snippet"]

    pool = await store.fetch_rating_pool()
    assert pool and pool[0]["search_text_blob"]


@pytest.mark.asyncio
async def test_fetch_rating_pool_includes_enrichment_when_ol(tmp_path, monkeypatch):
    monkeypatch.setenv("CATALOG_SOURCE", "openlibrary")
    db_path = tmp_path / "ol.db"
    store = Store(db_path)
    await store.init_schema()

    blob = embedding_to_blob(np.ones(384, dtype=np.float32))
    enrichment = extract_enrichment_for_db(
        {
            "tropes": ["hard-sci-fi"],
            "search_text_blob": "Project Hail Mary hard-sci-fi",
            "llm_pitch_snippet": "A lone astronaut must save Earth.",
        }
    )
    async with store.connection() as conn:
        await conn.execute(
            f"""
            INSERT INTO books_ol (
                ol_work_key, title, author, avg_rating, embedding,
                {", ".join(ENRICHMENT_DB_COLUMNS)}
            ) VALUES (?, ?, ?, ?, ?, {", ".join("?" * len(ENRICHMENT_DB_COLUMNS))})
            """,
            (
                "/works/OL2W",
                "Project Hail Mary",
                "Andy Weir",
                4.5,
                blob,
                *[enrichment[c] for c in ENRICHMENT_DB_COLUMNS],
            ),
        )
        await conn.commit()

    pool = await store.fetch_rating_pool()
    assert pool[0]["tropes"] == ["hard-sci-fi"]
    assert parse_json_list_field(pool[0].get("tropes")) == ["hard-sci-fi"]
