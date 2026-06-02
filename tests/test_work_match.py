"""Canonical work identity across edition and anthology title variants."""

from app.rec_constraints import (
    filter_out_prior_recommendations,
    is_prior_recommended,
)
from app.retrieve_pipeline import dedupe_pool_by_work
from app.work_match import normalize_work_key, titles_refer_to_same_work, work_key_for_book


def test_chekhov_selected_stories_variants_same_work():
    variants = (
        "Selected Stories",
        "Selected Stories of Anton Chekhov",
        "Selected Stories of Anton Chekhov (Pevear)",
    )
    author = "Anton Chekhov"
    keys = {normalize_work_key(title, author) for title in variants}
    assert len(keys) == 1
    assert keys.pop() == "selected stories"

    for a, b in zip(variants, variants[1:], strict=False):
        assert titles_refer_to_same_work(a, b, author_a=author, author_b=author)


def test_dostoevsky_great_short_works_variants():
    a = "Great Short Works of Fyodor Dostoevsky"
    b = "Great Short Works"
    assert titles_refer_to_same_work(a, b, author_a="Fyodor Dostoyevsky", author_b="Fyodor Dostoyevsky")
    assert normalize_work_key(a, "Fyodor Dostoyevsky") == "great short works"


def test_different_books_not_merged():
    assert not titles_refer_to_same_work("Crime and Punishment", "The Idiot")
    assert normalize_work_key("Crime and Punishment") != normalize_work_key("The Idiot")


def test_dedupe_pool_chekhov_editions():
    pool = [
        {"id": 1, "title": "Selected Stories", "author": "Anton Chekhov", "avg_rating": 4.0},
        {"id": 2, "title": "Selected Stories of Anton Chekhov", "author": "Anton Chekhov", "avg_rating": 4.3},
        {"id": 3, "title": "Siddhartha", "author": "Hermann Hesse", "avg_rating": 4.5},
    ]
    out = dedupe_pool_by_work(pool)
    assert len(out) == 2
    chekhov = [b for b in out if "Selected" in b["title"]]
    assert len(chekhov) == 1
    assert chekhov[0]["id"] == 2


def test_prior_recommendation_excludes_work_variants():
    prior = [{"id": 100, "title": "Selected Stories of Anton Chekhov", "author": "Anton Chekhov"}]
    candidates = [
        {"id": 101, "title": "Selected Stories", "author": "Anton Chekhov"},
        {"id": 102, "title": "Selected Stories of Anton Chekhov (Pevear)", "author": "Anton Chekhov"},
        {"id": 200, "title": "Demian", "author": "Hermann Hesse"},
    ]
    assert is_prior_recommended(candidates[0], prior)
    assert is_prior_recommended(candidates[1], prior)
    assert not is_prior_recommended(candidates[2], prior)
    out = filter_out_prior_recommendations(candidates, prior)
    assert [b["id"] for b in out] == [200]
