"""Tests for M1.6f reader mode engine."""

from __future__ import annotations

import numpy as np

from app.reader_mode import (
    ReaderModeContext,
    apply_mode_affinity,
    infer_reader_mode,
    mode_affinity_bonus,
)
from app.retrieve_pipeline import run_retrieve_pipeline


def _vec(seed: int) -> bytes:
    rng = np.random.default_rng(seed)
    v = rng.random(32, dtype=np.float32)
    v /= np.linalg.norm(v) + 1e-8
    return v.tobytes()


def test_infer_adult_literary_from_read_list():
    read_list = [{"title": "Animal Farm"}, {"title": "Fahrenheit 451"}]
    ctx = infer_reader_mode(read_list, "recommend my next book")
    assert ctx.mode == "adult_literary"


def test_franchise_entry_mode():
    ctx = infer_reader_mode([], "where do I start with Lord of the Rings")
    assert ctx.mode == "franchise_entry"
    assert ctx.franchise_key == "middle_earth"


def test_adult_literary_downranks_licensed_ip():
    ctx = ReaderModeContext(mode="adult_literary", franchise_key="dune")
    literary = {"work_origin": "standalone", "tropes": ["literary-fiction"], "structural_complexity": "Dense"}
    tie_in = {"work_origin": "licensed_ip", "franchise_key": "star_wars", "tropes": ["space-opera"]}
    assert mode_affinity_bonus(literary, ctx) > mode_affinity_bonus(tie_in, ctx)


def test_adult_literary_downranks_cozy():
    ctx = infer_reader_mode(
        [{"title": "Animal Farm", "structural_complexity": "Moderate"}],
        "recommend",
    )
    cozy = {
        "tropes": ["cozy-mystery", "slow-burn-romance"],
        "content_intensity": "Clean",
        "subjects": "inspirational fiction",
    }
    literary = {
        "tropes": ["literary-fiction", "dystopian"],
        "structural_complexity": "Dense",
        "content_intensity": "Gritty",
    }
    assert mode_affinity_bonus(literary, ctx) > mode_affinity_bonus(cozy, ctx)


def test_pipeline_literary_prefers_dense_over_cozy():
    read_list = [{"title": "Animal Farm"}, {"title": "Demon Copperhead"}]
    pool = [
        {
            "id": 1,
            "title": "Beyond the Gathering Storm",
            "author": "Janette Oke",
            "tropes": '["slow-burn-romance"]',
            "content_intensity": "Clean",
            "structural_complexity": "Light",
            "subjects": "inspirational christian fiction",
            "search_text_blob": "Beyond the Gathering Storm Janette Oke",
            "enrichment_tier": "A",
            "embedding": _vec(1),
            "avg_rating": 4.8,
        },
        {
            "id": 2,
            "title": "The Secret River",
            "author": "Kate Grenville",
            "tropes": '["literary-fiction", "historical-fiction", "war-story"]',
            "content_intensity": "Gritty",
            "structural_complexity": "Dense",
            "search_text_blob": "The Secret River Kate Grenville literary-fiction",
            "enrichment_tier": "A",
            "embedding": _vec(2),
            "avg_rating": 4.2,
        },
        {
            "id": 3,
            "title": "Fahrenheit 451",
            "author": "Ray Bradbury",
            "tropes": '["dystopian", "literary-fiction"]',
            "content_intensity": "Gritty",
            "structural_complexity": "Moderate",
            "search_text_blob": "Fahrenheit 451 Ray Bradbury dystopian",
            "enrichment_tier": "A",
            "embedding": _vec(3),
            "avg_rating": 4.5,
        },
    ]
    query = np.ones(32, dtype=np.float32)
    query /= np.linalg.norm(query)
    out = run_retrieve_pipeline(
        query,
        pool,
        read_list=read_list,
        entities={},
        user_msg="recommend my next book from my reads",
        top_k=2,
    )
    titles = [b["title"] for b in out]
    assert "Beyond the Gathering Storm" not in titles
    assert "The Secret River" in titles or "Fahrenheit 451" in titles


def test_gothic_vampire_penalty_for_allegorical_profile():
    from app.reader_mode import ReaderModeContext, mode_affinity_bonus

    ctx = ReaderModeContext(mode="adult_literary", allegorical_profile=True)
    vampire = {
        "title": "Vittorio the Vampire",
        "description": "A vampire in Florence Italy gothic horror",
        "tropes": ["ghost-story"],
    }
    literary = {
        "title": "Beloved",
        "tropes": ["literary-fiction", "family-saga"],
        "structural_complexity": "Dense",
        "content_intensity": "Gritty",
    }
    assert mode_affinity_bonus(literary, ctx) > mode_affinity_bonus(vampire, ctx)


def test_apply_mode_affinity_reorders():
    ctx = infer_reader_mode([{"title": "1984"}], "next read")
    scored = [
        {"id": 1, "title": "Cozy", "score": 0.9, "tropes": '["cozy-mystery"]', "content_intensity": "Clean"},
        {"id": 2, "title": "Literary", "score": 0.85, "tropes": '["literary-fiction"]', "structural_complexity": "Dense", "content_intensity": "Gritty"},
    ]
    out = apply_mode_affinity(scored, ctx)
    assert out[0]["title"] == "Literary"
