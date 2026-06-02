"""Recommendation dedupe and read-list exclusion."""

from app.rec_constraints import (
    backfill_recommendation_ids,
    dedupe_recommendation_ids,
    filter_out_read_books,
    finalize_recommendation_ids,
    is_already_read,
    titles_refer_to_same_work,
)


def test_titles_refer_to_same_work_variants():
    assert titles_refer_to_same_work("The Book Thief", "The Book Thief")
    assert titles_refer_to_same_work(
        "The Book Thief",
        "The Book Thief: Media Tie-In Edition",
    )


def test_dedupe_same_title_different_editions():
    candidates = [
        {"id": 10, "title": "The Book Thief", "author": "Markus Zusak"},
        {"id": 11, "title": "The Book Thief", "author": "Markus Zusak"},
        {"id": 12, "title": "Siddhartha", "author": "Hermann Hesse"},
    ]
    out = dedupe_recommendation_ids([10, 11, 12], candidates)
    assert out == [10, 12]


def test_dedupe_variant_edition_titles():
    candidates = [
        {"id": 10, "title": "The Book Thief", "author": "Markus Zusak"},
        {"id": 11, "title": "The Book Thief: Media Tie-In Edition", "author": "Markus Zusak"},
        {"id": 12, "title": "Siddhartha", "author": "Hermann Hesse"},
    ]
    out = dedupe_recommendation_ids([10, 11, 12], candidates)
    assert out == [10, 12]


def test_backfill_after_dedupe():
    candidates = [
        {"id": 10, "title": "The Book Thief", "author": "Markus Zusak"},
        {"id": 11, "title": "The Book Thief", "author": "Markus Zusak"},
        {"id": 12, "title": "Siddhartha", "author": "Hermann Hesse"},
        {"id": 13, "title": "1984", "author": "George Orwell"},
    ]
    out = backfill_recommendation_ids([10, 11], candidates, max_count=3)
    assert out == [10, 12, 13]


def test_backfill_min_two_picks():
    candidates = [
        {"id": 10, "title": "Siddhartha", "author": "Hermann Hesse"},
        {"id": 11, "title": "Demian", "author": "Hermann Hesse"},
        {"id": 12, "title": "1984", "author": "George Orwell"},
    ]
    out = backfill_recommendation_ids([10], candidates, min_count=2, max_count=3)
    assert len(out) >= 2
    assert out[0] == 10


def test_finalize_excludes_prior_session_recs():
    prior = [{"id": 50, "title": "Selected Stories of Anton Chekhov", "author": "Anton Chekhov"}]
    candidates = [
        {"id": 51, "title": "Selected Stories", "author": "Anton Chekhov"},
        {"id": 52, "title": "Demian", "author": "Hermann Hesse"},
        {"id": 53, "title": "1984", "author": "George Orwell"},
    ]
    out = finalize_recommendation_ids(
        [51, 52],
        candidates,
        {},
        "give me more options",
        prior_books=prior,
        min_count=2,
        max_count=3,
    )
    assert 51 not in out
    assert len(out) >= 2


def test_finalize_recommendation_ids_diverse():
    candidates = [
        {"id": 10, "title": "The Book Thief", "author": "Markus Zusak"},
        {"id": 11, "title": "The Book Thief", "author": "Markus Zusak"},
        {"id": 12, "title": "Siddhartha", "author": "Hermann Hesse"},
    ]
    entities: dict = {}
    out = finalize_recommendation_ids(
        [10, 11],
        candidates,
        entities,
        "suggest my next read",
        max_count=2,
    )
    assert len(out) == 2
    titles = {c["title"] for c in candidates if c["id"] in out}
    assert len(titles) == 2


def test_finalize_drops_read_list_by_title_not_id():
    read_list = [{"id": 99, "title": "The Book Thief", "author": "Markus Zusak"}]
    candidates = [
        {"id": 10, "title": "The Book Thief", "author": "Markus Zusak"},
        {"id": 11, "title": "The Book Thief: Media Tie-In Edition", "author": "Markus Zusak"},
        {"id": 12, "title": "Siddhartha", "author": "Hermann Hesse"},
        {"id": 13, "title": "1984", "author": "George Orwell"},
    ]
    out = finalize_recommendation_ids(
        [10, 11, 12],
        candidates,
        {},
        "recommend something",
        read_list=read_list,
        max_count=2,
    )
    assert 10 not in out
    assert 11 not in out
    assert len(out) == 2
    assert all(not is_already_read(c, read_list) for c in candidates if c["id"] in out)


def test_filter_out_read_books_from_candidates():
    read_list = [{"id": 1, "title": "The Martian", "author": "Andy Weir"}]
    candidates = [
        {"id": 1, "title": "The Martian", "author": "Andy Weir"},
        {"id": 2, "title": "Project Hail Mary", "author": "Andy Weir"},
    ]
    out = filter_out_read_books(candidates, read_list)
    assert [b["id"] for b in out] == [2]
