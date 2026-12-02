"""and / & title equivalence for catalog search + discuss spelling repair."""

from __future__ import annotations

from app.list_match_utils import normalize_title_key, title_matches_query, title_sql_like_needles
from app.observability import repair_discuss_book_titles


def test_normalize_folds_ampersand_to_and():
    assert normalize_title_key("Angels & Demons") == normalize_title_key(
        "Angels and Demons"
    )
    assert title_matches_query("Angels and Demons", "Angels & Demons")
    needles = title_sql_like_needles("Angels and Demons")
    assert "angels and demons" in needles
    assert "angels & demons" in needles


def test_repair_discuss_demson_typo():
    fixed = repair_discuss_book_titles(
        "You'll like Angels and Demson because of the puzzles.",
        [{"title": "Angels & Demons"}],
    )
    assert "Demson" not in fixed
    assert "Angels & Demons" in fixed
