"""Tests for M1.6 P1.7d rec query decompose (rules path, no Ollama)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from app.rec_constraints import build_retrieve_query
from app.rec_query_decompose import (
    RecQueryConstraints,
    aggregate_read_list_profile,
    build_retrieve_query_context,
    decompose_rec_query_rules,
    extract_anchor_from_message,
    extract_setting_regions,
    format_retrieve_query_blob,
    merge_anchor_emphasis,
)
from app.store import Store, embedding_to_blob


def test_extract_anchor_like_martian_em_dash():
    title, author = extract_anchor_from_message(
        "Survival and hard sci-fi like The Martian — something similarly grounded"
    )
    assert title == "The Martian"
    assert author is None


def test_extract_anchor_like_dune():
    title, _ = extract_anchor_from_message("Space opera with political intrigue like Dune")
    assert title == "Dune"


def test_extract_anchor_like_project_hail_mary():
    title, _ = extract_anchor_from_message("First-contact survival like Project Hail Mary")
    assert title == "Project Hail Mary"


def test_extract_anchor_like_da_vinci_but_region():
    title, _ = extract_anchor_from_message(
        "Historically inclined and suspenseful like The Da Vinci Code but set in Latin America"
    )
    assert title == "The Da Vinci Code"


def test_extract_anchor_ignores_rec_want_spillover():
    title, _ = extract_anchor_from_message(
        "First-contact survival like Project Hail Mary survival first contact sci-fi"
    )
    assert title == "Project Hail Mary"


@pytest.mark.asyncio
async def test_golden_anchor_queries_in_catalog(monkeypatch):
    """KNOWN_ANCHOR_QUERIES from verify_m16_step3 should resolve anchor_catalog."""
    from scripts.verify_m16_step3 import KNOWN_ANCHOR_QUERIES

    monkeypatch.setenv("REC_QUERY_DECOMPOSE_LLM", "0")
    monkeypatch.setenv("CATALOG_SOURCE", "openlibrary")

    db_path = Path(__file__).resolve().parent.parent / "data" / "tomewhisperer.db"
    if not db_path.exists():
        pytest.skip("requires local tomewhisperer.db")

    store = Store(db_path)
    await store.init_schema()

    for user_msg, entities, expected_anchor in KNOWN_ANCHOR_QUERIES:
        ctx = await build_retrieve_query_context(
            store,
            user_msg,
            entities,
            [],
        )
        assert ctx.source == "anchor_catalog", (
            f"Expected anchor_catalog for «{expected_anchor}»; got {ctx.source} "
            f"(anchor={ctx.decomposed.anchor_title!r})"
        )
        assert ctx.anchor_in_catalog
        assert expected_anchor.lower() in (ctx.decomposed.anchor_title or "").lower()


def test_extract_anchor_as_seen_in():
    title, author = extract_anchor_from_message(
        "I want psychological depth as seen in Crime and Punishment but set in Latin America"
    )
    assert title is not None
    assert "crime" in title.lower()
    assert author is None


def test_extract_setting_regions():
    regions = extract_setting_regions(
        "psychological depth as in Crime and Punishment but set in Latin America"
    )
    assert "Latin America" in regions


def test_decompose_rules_maps_psychological_depth():
    d = decompose_rec_query_rules(
        "books with psychological depth as seen in Crime and Punishment",
        {"rec_want": "", "rec_avoid": ""},
    )
    assert d.anchor_title is not None
    assert "psychological-thriller" in d.emphasize_tropes or "literary-fiction" in d.emphasize_tropes


def test_merge_anchor_emphasis_intersects_facets():
    anchor = {
        "title": "Crime and Punishment",
        "tropes": ["psychological-thriller", "literary-fiction", "morally-grey-protagonist"],
        "themes": ["guilt", "redemption"],
        "pacing": "slow-burn",
        "target_audience": "Adult",
    }
    tropes, themes, constraints = merge_anchor_emphasis(
        anchor,
        ["psychological-thriller", "literary-fiction"],
        [],
    )
    assert tropes == ["psychological-thriller", "literary-fiction"]
    assert constraints.pacing == "slow-burn"


def test_aggregate_read_list_profile_weighted():
    books = [
        {
            "rating": 5,
            "tropes": '["literary-fiction"]',
            "themes": '["guilt"]',
            "pacing": "slow-burn",
            "target_audience": "Adult",
        },
        {
            "rating": 4,
            "tropes": '["historical-fiction"]',
            "themes": '["war"]',
            "pacing": "moderate",
            "target_audience": "Adult",
        },
    ]
    tropes, themes, constraints = aggregate_read_list_profile(books)
    assert tropes[0] == "literary-fiction"
    assert "guilt" in themes
    assert constraints.pacing == "slow-burn"


def test_format_retrieve_query_blob_anchor_and_tropes():
    blob = format_retrieve_query_blob(
        emphasize_tropes=["psychological-thriller", "literary-fiction"],
        emphasize_themes=["guilt"],
        constraints=RecQueryConstraints(setting_regions=["Latin America"]),
        anchor_title="Crime and Punishment",
        free_text="psychological depth",
    )
    assert "Anchor reference" in blob
    assert "psychological-thriller" in blob
    assert "Latin America" in blob
    assert "Crime and Punishment" in blob


def test_build_retrieve_query_prefers_blob():
    blob = "Emphasize tropes: survival. Setting regions: Latin America"
    q = build_retrieve_query(
        {"rec_avoid": ""},
        "ignored",
        retrieve_query_blob=blob,
    )
    assert q == blob


@pytest.mark.asyncio
async def test_build_retrieve_query_context_anchor_in_catalog(tmp_path, monkeypatch):
    monkeypatch.setenv("REC_QUERY_DECOMPOSE_LLM", "0")
    monkeypatch.setenv("CATALOG_SOURCE", "openlibrary")
    db_path = tmp_path / "ol.db"
    store = Store(db_path)
    await store.init_schema()

    blob = embedding_to_blob(np.ones(384, dtype=np.float32))
    tropes = json.dumps(["psychological-thriller", "literary-fiction", "morally-grey-protagonist"])
    themes = json.dumps(["guilt", "redemption"])
    async with store.connection() as conn:
        await conn.execute(
            """
            INSERT INTO books_ol
                (id, ol_work_key, title, author, embedding, tropes, themes, pacing, target_audience)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                9001,
                "/works/OL123",
                "Crime and Punishment",
                "Fyodor Dostoevsky",
                blob,
                tropes,
                themes,
                "slow-burn",
                "Adult",
            ),
        )
        await conn.commit()

    ctx = await build_retrieve_query_context(
        store,
        "I want psychological depth as seen in Crime and Punishment but set in Latin America",
        {"rec_want": "psychological depth", "rec_avoid": ""},
        [],
    )
    assert ctx.source == "anchor_catalog"
    assert ctx.anchor_in_catalog
    assert "psychological-thriller" in ctx.blob or "literary-fiction" in ctx.blob
    assert "Latin America" in ctx.blob
    assert "Crime and Punishment" in ctx.blob
