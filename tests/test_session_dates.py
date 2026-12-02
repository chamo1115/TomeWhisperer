"""M1.71.3 slice A — shared finish/start date contract."""

from __future__ import annotations

from datetime import datetime, timezone

from app.session_dates import (
    DATE_SOURCE_BATCH_DEFAULT,
    DATE_SOURCE_CSV,
    DATE_SOURCE_LOGGED_AT_FALLBACK,
    DATE_SOURCE_PARSED,
    extract_date_from_line,
    parse_session_date,
    resolve_finished_at,
    session_date_metadata,
)


NOW = datetime(2026, 11, 18, tzinfo=timezone.utc)


def test_parse_iso_and_month_year():
    d = parse_session_date("finished 2024-03-15", now=NOW)
    assert d is not None
    assert d.iso.startswith("2024-03-15")
    assert d.date_source == DATE_SOURCE_PARSED
    assert d.precision == "day"

    m = parse_session_date("I finished Dune in March 2024", now=NOW)
    assert m is not None
    assert m.iso.startswith("2024-03-01")
    assert m.precision == "month"


def test_parse_year_only_with_cue():
    y = parse_session_date("The Martian — finished 2019", now=NOW)
    assert y is not None
    assert y.iso.startswith("2019-01-01")
    assert y.precision == "year"


def test_bare_year_without_cue_is_not_stolen():
    # Page counts / ISBNs must not become finish years.
    assert parse_session_date("Dune 1965 pages", now=NOW) is None
    assert parse_session_date("9780316769488", now=NOW) is None


def test_extract_strips_date_from_title_line():
    rest, session = extract_date_from_line("Klara and the Sun — finished 2022")
    assert session is not None
    assert session.precision == "year"
    assert "Klara" in rest
    assert "2022" not in rest


def test_resolve_priority_csv_over_fallback():
    s = resolve_finished_at(
        csv_date="2021-06-02",
        line_text="",
        now=NOW,
        now_iso="2026-11-18T00:00:00+00:00",
    )
    assert s.date_source == DATE_SOURCE_CSV
    assert s.iso.startswith("2021-06-02")


def test_resolve_batch_default_then_fallback():
    batch = resolve_finished_at(
        batch_default="finished 2020",
        now=NOW,
        now_iso="2026-11-18T12:00:00+00:00",
    )
    assert batch.date_source == DATE_SOURCE_BATCH_DEFAULT
    assert batch.iso.startswith("2020-01-01")

    fb = resolve_finished_at(now=NOW, now_iso="2026-11-18T12:00:00+00:00")
    assert fb.date_source == DATE_SOURCE_LOGGED_AT_FALLBACK
    assert fb.iso == "2026-11-18T12:00:00+00:00"


def test_metadata_flags_fallback():
    fb = resolve_finished_at(now_iso="2026-11-18T12:00:00+00:00")
    meta = session_date_metadata(fb)
    assert meta["date_source"] == DATE_SOURCE_LOGGED_AT_FALLBACK
    assert meta["parsed_date"] is False

    parsed = parse_session_date("Mar 2023", now=NOW)
    assert parsed is not None
    pmeta = session_date_metadata(parsed)
    assert pmeta["parsed_date"] is True
    assert pmeta["date_precision"] == "month"
