"""Tests for catalog text hygiene and literary retrieve guards."""

from __future__ import annotations

from app.catalog_hygiene import is_bad_catalog_row
from app.catalog_text_hygiene import (
    description_coherent_with_title,
    is_corrupt_catalog_row,
    is_junk_catalog_text,
    is_mass_market_romance_row,
    sanitize_catalog_row,
    strip_junk_tokens,
)
from app.reader_mode import ReaderModeContext, filter_by_reader_mode, mmr_lambda_for_mode


def test_strip_nyt_junk():
    raw = "This work features nyt:trade-fiction-paperback=2022-06-05 and New York Times bestseller"
    cleaned = strip_junk_tokens(raw)
    assert cleaned is not None
    assert "nyt:" not in cleaned.lower()
    assert is_junk_catalog_text(raw, min_meaningful_len=40)

    genres = "=2020-10-18, New York Times reviewed, science fiction"
    cleaned_g = strip_junk_tokens(genres)
    assert cleaned_g is not None
    assert "2020-10-18" not in cleaned_g
    assert "reviewed" not in cleaned_g.lower()
    assert "science fiction" in cleaned_g.lower()


def test_sanitize_row_strips_pitch_junk():
    row = {
        "title": "Example Novel",
        "author": "Author",
        "llm_pitch_snippet": "nyt:trade-fiction-paperback and bestseller list only",
        "description": "A real novel about survival and identity in a changing world with enough prose.",
        "search_text_blob": "Example Novel Author",
    }
    out = sanitize_catalog_row(row)
    assert out.get("llm_pitch_snippet") is None


def test_description_incoherent_memoir_on_novel():
    row = {
        "title": "The Monsters of Templeton",
        "author": "Lauren Groff",
        "description": (
            "Janice Dickinson's memoir as a supermodel conquering the fashion world "
            "and surviving abuse in the celebrity spotlight."
        ),
    }
    assert not description_coherent_with_title(row)
    assert is_corrupt_catalog_row(row)


def test_corrupt_row_blocked_from_retrieve(monkeypatch):
    monkeypatch.setenv("CATALOG_SOURCE", "openlibrary")
    import importlib

    import app.catalog_config as cc

    importlib.reload(cc)
    import app.catalog_hygiene as ch

    importlib.reload(ch)

    book = {
        "id": 1,
        "title": "The Monsters of Templeton",
        "author": "Lauren Groff",
        "description": "Janice Dickinson supermodel memoir fashion world",
        "llm_pitch_snippet": "nyt:only",
        "search_text_blob": "",
        "enrichment_tier": "C",
        "tropes": [],
    }
    assert ch.is_bad_catalog_row(book)


def test_mass_market_romance_filtered_in_literary_mode():
    ctx = ReaderModeContext(mode="adult_literary", allegorical_profile=True)
    read_list = [{"title": "Inferno"}, {"title": "Animal Farm"}]
    candidates = [
        {"id": 1, "title": "Malice", "author": "Danielle Steel", "target_audience": "Adult"},
        {"id": 2, "title": "Beloved", "author": "Toni Morrison", "target_audience": "Adult"},
    ]
    out = filter_by_reader_mode(candidates, ctx, read_list)
    titles = [c["title"] for c in out]
    assert "Malice" not in titles
    assert "Beloved" in titles


def test_dan_brown_blocked_when_inferno_on_list():
    ctx = ReaderModeContext(mode="adult_literary", allegorical_profile=True)
    read_list = [{"title": "Inferno"}]
    candidates = [
        {"id": 1, "title": "Origin", "author": "Dan Brown", "target_audience": "Adult"},
        {"id": 2, "title": "The Secret History", "author": "Donna Tartt", "target_audience": "Adult"},
    ]
    out = filter_by_reader_mode(candidates, ctx, read_list)
    assert all(c["author"] != "Dan Brown" for c in out)


def test_mmr_lambda_higher_for_literary():
    ctx = ReaderModeContext(mode="adult_literary")
    assert mmr_lambda_for_mode(ctx) >= 0.82
    assert mmr_lambda_for_mode(ctx, exclude_prior=True) >= 0.88
