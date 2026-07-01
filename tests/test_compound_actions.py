"""Tests for compound log + recommend turns."""

from app.actions import infer_actions_from_message, prioritize_actions
from app.compound_actions import (
    apply_compound_log_recommend,
    extract_log_titles_for_compound,
    looks_like_compound_log_and_recommend,
    split_log_clause,
)
from app.discuss_utils import apply_discuss_override


def test_split_log_clause():
    msg = "I read The Martian and Project Hail Mary — what should I read next?"
    assert "Martian" in split_log_clause(msg)
    assert "read next" not in split_log_clause(msg).lower()


def test_compound_martian_hail_mary():
    msg = "I read The Martian and Project Hail Mary — what should I read next?"
    assert looks_like_compound_log_and_recommend(msg)
    titles = extract_log_titles_for_compound(msg)
    assert len(titles) >= 2
    assert any("martian" in t.lower() for t in titles)
    assert any("hail mary" in t.lower() for t in titles)


def test_compound_prioritizes_recommend_before_log():
    msg = "I read The Martian and Project Hail Mary — what should I read next?"
    result = apply_compound_log_recommend(msg, ["discuss"], {})
    assert result is not None
    actions, entities = result
    assert actions == ["recommend", "log_read"]
    assert entities.get("multiple_books") is True
    assert len(entities.get("book_titles") or []) >= 2


def test_discuss_override_yields_compound_not_discuss_only():
    msg = "I read The Martian and Project Hail Mary — what should I read next?"
    actions = apply_discuss_override(msg, "", ["discuss"])
    assert actions == ["recommend", "log_read"]


def test_infer_compound_martian_message():
    msg = "I read The Martian and Project Hail Mary — what should I read next?"
    plan = infer_actions_from_message(msg, {})
    assert plan == ["recommend", "log_read"]


def test_single_book_compound_ishmael_style():
    msg = "I finished Ishmael. Can you please recommend a similar book but less biblical?"
    assert looks_like_compound_log_and_recommend(msg)
    assert extract_log_titles_for_compound(msg) == ["Ishmael"]
    result = apply_compound_log_recommend(msg, [], {})
    assert result is not None
    assert result[0] == ["recommend", "log_read"]
    assert result[1].get("title") == "Ishmael"


def test_prioritize_unchanged():
    assert prioritize_actions(["log_read", "recommend"]) == ["recommend", "log_read"]


def test_compound_circe_preference_tail_not_logged_as_books():
    msg = (
        "I just finished reading Circe but I want a book that's less mythological "
        "and keeps the same historical component. What do you recommend?"
    )
    assert looks_like_compound_log_and_recommend(msg)
    assert "but i want" not in split_log_clause(msg).lower()
    titles = extract_log_titles_for_compound(msg)
    assert titles == ["Circe"]
    result = apply_compound_log_recommend(msg, ["recommend"], {})
    assert result is not None
    assert result[1].get("title") == "Circe"
    assert not result[1].get("multiple_books")


def test_compound_jurassic_park_next_best_read():
    msg = "I just finished reading Jurassic Park. What is my next best read?"
    assert looks_like_compound_log_and_recommend(msg)
    assert "Jurassic Park" in split_log_clause(msg)
    assert "next best" not in split_log_clause(msg).lower()
    titles = extract_log_titles_for_compound(msg)
    assert len(titles) == 1
    assert "jurassic" in titles[0].lower()
    result = apply_compound_log_recommend(msg, ["recommend"], {})
    assert result is not None
    assert result[0] == ["recommend", "log_read"]


def test_compound_karamazov_and_wanted_something_shorter():
    msg = "I finished brothers karamazov and wanted something shorter"
    assert looks_like_compound_log_and_recommend(msg)
    assert split_log_clause(msg) == "I finished brothers karamazov"
    titles = extract_log_titles_for_compound(msg)
    assert titles == ["brothers karamazov"]
    result = apply_compound_log_recommend(msg, [], {})
    assert result is not None
    assert result[0] == ["recommend", "log_read"]
    assert result[1].get("title") == "brothers karamazov"


def test_compound_karamazov_and_i_want_something_shorter():
    msg = "I finished Brothers Karamazov and I want something shorter"
    assert looks_like_compound_log_and_recommend(msg)
    titles = extract_log_titles_for_compound(msg)
    assert titles == ["Brothers Karamazov"]
    from app.read_log import infer_finished_title

    assert infer_finished_title(msg) == "Brothers Karamazov"


def test_compound_to_kill_a_mockingbird_by_author():
    msg = "I finished To Kill a Mockingbird by Harper Lee. What should I read next?"
    assert looks_like_compound_log_and_recommend(msg)
    titles = extract_log_titles_for_compound(msg)
    assert titles == ["To Kill a Mockingbird"]
    result = apply_compound_log_recommend(msg, [], {})
    assert result is not None
    assert result[1].get("title") == "To Kill a Mockingbird"
    assert result[1].get("author") == "Harper Lee"
    assert result[1]["finished_book"]["author"] == "Harper Lee"
