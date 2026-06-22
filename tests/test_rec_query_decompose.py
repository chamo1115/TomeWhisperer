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
    apply_read_list_taste_intersection,
    build_retrieve_query_context,
    decompose_rec_query_rules,
    extract_anchor_from_message,
    extract_setting_regions,
    format_retrieve_query_blob,
    has_explicit_search_criteria,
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


def test_query_first_comedy_romance_asia_not_read_profile():
    msg = "recommend a book that is a comedy romance set in Asia"
    d = decompose_rec_query_rules(msg, {"rec_want": msg, "rec_avoid": ""})
    assert d.use_read_list_profile is False
    assert has_explicit_search_criteria(msg, {"rec_want": msg}, d)
    assert "Asia" in d.constraints.setting_regions
    assert "slow-burn-romance" in d.emphasize_tropes or "satire" in d.emphasize_tropes


def test_vague_read_history_still_uses_profile():
    d = decompose_rec_query_rules(
        "recommend something vibe-wise like my reads",
        {"rec_want": "next book from read history", "rec_avoid": ""},
    )
    assert d.use_read_list_profile is True
    assert d.anchor_title is None


def test_my_reads_is_not_anchor_title():
    from app.rec_query_decompose import extract_anchor_from_message, is_read_profile_reference

    assert is_read_profile_reference("my reads")
    title, author = extract_anchor_from_message("recommend something vibe-wise like my reads")
    assert title is None
    assert author is None


def test_vibe_wise_like_my_reads_not_query_led():
    from app.rec_query_decompose import looks_like_read_profile_rec_request

    msg = "recommend something vibe-wise like my reads"
    d = decompose_rec_query_rules(msg, {"rec_want": msg, "rec_avoid": ""})
    assert looks_like_read_profile_rec_request(msg, {"rec_want": msg})
    assert not has_explicit_search_criteria(msg, {"rec_want": msg}, d)
    assert d.use_read_list_profile is True


def test_query_led_why_blurb_leads_with_ask():
    from app.recommend_notes import build_why_youll_like_section

    book = {"title": "Example", "tropes": '["slow-burn-romance"]', "themes": "[]"}
    why = build_why_youll_like_section(
        book,
        read_titles=["Dune"],
        query_led=True,
        rec_want="comedy romance set in Asia",
    )
    assert "comedy romance set in Asia" in why
    assert "Dune" not in why


def test_explain_prompt_includes_query_led_mode():
    from app.llm import _build_explain_user_prompt

    prompt = _build_explain_user_prompt(
        "recommend a comedy romance set in Asia",
        ["Dune"],
        [{"id": 1, "title": "A", "author": "B", "description": "A book."}],
        query_led=True,
        rec_want="comedy romance set in Asia",
        retrieve_query_blob="Setting regions: Asia",
    )
    assert "QUERY-LED MODE" in prompt
    assert "comedy romance set in Asia" in prompt


def test_apply_read_list_taste_intersection_keeps_query_tropes():
    constraints = apply_read_list_taste_intersection(
        RecQueryConstraints(),
        [
            {
                "rating": 5,
                "tropes": '["space-opera"]',
                "themes": "[]",
                "pacing": "slow-burn",
                "target_audience": "Adult",
            }
        ],
    )
    assert constraints.pacing == "slow-burn"
    assert constraints.target_audience == "Adult"


@pytest.mark.asyncio
async def test_build_context_query_first_intersects_pacing_only(tmp_path, monkeypatch):
    monkeypatch.setenv("REC_QUERY_DECOMPOSE_LLM", "0")
    monkeypatch.setenv("CATALOG_SOURCE", "openlibrary")
    db_path = tmp_path / "ol.db"
    store = Store(db_path)
    await store.init_schema()

    read_books = [
        {
            "id": 1,
            "rating": 5,
            "tropes": json.dumps(["space-opera", "hard-sci-fi"]),
            "themes": json.dumps(["exploration"]),
            "pacing": "slow-burn",
            "target_audience": "Adult",
        }
    ]
    msg = "recommend a book that is a comedy romance set in Asia"
    ctx = await build_retrieve_query_context(
        store,
        msg,
        {"rec_want": msg, "rec_avoid": ""},
        read_books,
        catalog_read_books=read_books,
    )
    assert ctx.decomposed.use_read_list_profile is False
    assert ctx.source != "read_profile"
    assert "space-opera" not in ctx.blob
    assert "Asia" in ctx.blob
    assert "slow-burn" in ctx.blob.lower() or "Pacing" in ctx.blob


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
