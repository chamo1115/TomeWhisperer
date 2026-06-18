"""Audience / reading-level retrieval gates."""

from app.audience_filter import (
    filter_by_reader_audience,
    infer_reader_audience_floor,
    is_juvenile_catalog_row,
)


def test_adult_read_list_excludes_juvenile_rows():
    read_list = [{"title": "Animal Farm"}, {"title": "Fahrenheit 451"}]
    candidates = [
        {"id": 1, "title": "What Grandmas Do Best", "target_audience": "Adult"},
        {"id": 2, "title": "Demian", "target_audience": "Adult"},
    ]
    filtered = filter_by_reader_audience(candidates, read_list)
    titles = [c["title"] for c in filtered]
    assert "What Grandmas Do Best" not in titles
    assert "Demian" in titles


def test_juvenile_series_detected_even_when_tagged_adult():
    book = {"title": "Ms. Coco Is Loco!", "target_audience": "Adult", "description": "School humor."}
    assert is_juvenile_catalog_row(book)


def test_infer_adult_floor_from_literary_reads():
    assert infer_reader_audience_floor([{"title": "Demon Copperhead"}]) == "Adult"
