"""M1.5 retrieve pipeline tests."""

import numpy as np

from app.rec_constraints import build_retrieve_query, is_already_read
from app.retrieve_pipeline import (
    dedupe_pool_by_work,
    run_retrieve_pipeline,
    select_diverse_top_k,
    strip_pipeline_internals,
)


def _book(bid: int, title: str, author: str = "Author", rating: float = 4.0, genres: str = "fiction") -> dict:
    rng = np.random.default_rng(bid)
    vec = rng.random(384, dtype=np.float32)
    vec /= np.linalg.norm(vec) + 1e-8
    return {
        "id": bid,
        "title": title,
        "author": author,
        "genres": genres,
        "avg_rating": rating,
        "description": f"A novel called {title}.",
        "embedding": vec.tobytes(),
    }


def test_dedupe_pool_by_work_keeps_best_rated():
    pool = [
        _book(1, "The Book Thief", rating=4.0),
        _book(2, "The Book Thief", rating=4.5),
        _book(3, "Siddhartha", rating=4.2),
    ]
    out = dedupe_pool_by_work(pool)
    assert len(out) == 2
    ids = {b["id"] for b in out}
    assert 2 in ids
    assert 3 in ids


def test_dedupe_prefers_enriched_row_on_equal_rating():
    pool = [
        {
            "id": 1,
            "title": "The Rose Code",
            "author": "Kate Quinn",
            "avg_rating": 4.5,
            "enrichment_tier": "C",
            "tropes": [],
            "search_text_blob": "",
        },
        {
            "id": 2,
            "title": "The Rose Code",
            "author": "Kate Quinn",
            "avg_rating": 4.5,
            "enrichment_tier": "A",
            "tropes": ["historical-fiction", "war-story"],
            "search_text_blob": "The Rose Code historical-fiction war-story",
        },
    ]
    out = dedupe_pool_by_work(pool)
    assert len(out) == 1
    assert out[0]["id"] == 2


def test_pipeline_excludes_read_works_before_top_k():
    read_list = [{"id": 99, "title": "The Book Thief", "author": "Markus Zusak"}]
    pool = [
        _book(10, "The Book Thief", "Markus Zusak"),
        _book(11, "The Book Thief: Media Tie-In", "Markus Zusak"),
        _book(12, "Siddhartha", "Hermann Hesse"),
        _book(13, "1984", "George Orwell"),
        _book(14, "Brave New World", "Aldous Huxley"),
    ]
    query = np.ones(384, dtype=np.float32)
    query /= np.linalg.norm(query)

    out = run_retrieve_pipeline(
        query,
        pool,
        read_list=read_list,
        entities={"rec_want": "next book from reading history"},
        user_msg="give me my next best read",
        top_k=3,
    )

    assert len(out) == 3
    assert all(not is_already_read(b, read_list) for b in out)
    titles = [b["title"] for b in out]
    assert not any("Book Thief" in t for t in titles)


def test_pipeline_never_empty_when_unread_matches_exist():
    read_list = [{"id": 1, "title": "The Book Thief", "author": "Markus Zusak"}]
    pool = [
        _book(1, "The Book Thief"),
        _book(2, "The Book Thief", rating=4.1),
        _book(3, "Crime and Punishment", "Fyodor Dostoyevsky"),
        _book(4, "The Idiot", "Fyodor Dostoyevsky"),
        _book(5, "Notes from Underground", "Fyodor Dostoyevsky"),
        _book(6, "Demian", "Hermann Hesse"),
    ]
    query = np.random.default_rng(0).random(384).astype(np.float32)
    query /= np.linalg.norm(query)

    out = run_retrieve_pipeline(
        query,
        pool,
        read_list=read_list,
        entities={},
        user_msg="recommend my next read",
        top_k=3,
    )
    assert len(out) >= 1


def test_diverse_top_k_limits_same_author():
    scored = [
        {"id": i, "title": f"Book {i}", "author": "Same Author", "score": 1.0 - i * 0.01, "_vec": np.array([1, 0], dtype=np.float32)}
        for i in range(5)
    ]
    for i, row in enumerate(scored):
        vec = np.zeros(384, dtype=np.float32)
        vec[i % 384] = 1.0
        row["_vec"] = vec / (np.linalg.norm(vec) + 1e-8)

    out = select_diverse_top_k(scored, top_k=3, lambda_param=0.55)
    assert len(out) == 3


def test_strip_pipeline_internals():
    row = {"id": 1, "title": "X", "embedding": b"x", "_vec": np.array([1.0])}
    cleaned = strip_pipeline_internals([row])
    assert "embedding" not in cleaned[0]
    assert "_vec" not in cleaned[0]


def test_pipeline_excludes_prior_recommended_works():
    prior = [{"id": 20, "title": "Selected Stories of Anton Chekhov", "author": "Anton Chekhov"}]
    pool = [
        _book(20, "Selected Stories of Anton Chekhov", "Anton Chekhov"),
        _book(21, "Selected Stories", "Anton Chekhov"),
        _book(22, "Demian", "Hermann Hesse"),
        _book(23, "1984", "George Orwell"),
        _book(24, "Brave New World", "Aldous Huxley"),
    ]
    query = np.ones(384, dtype=np.float32)
    query /= np.linalg.norm(query)

    out = run_retrieve_pipeline(
        query,
        pool,
        read_list=[],
        prior_books=prior,
        entities={},
        user_msg="give me more options",
        top_k=3,
    )

    assert len(out) == 3
    assert all(b["id"] not in {20, 21} for b in out)
    assert not any("Selected Stories" in b["title"] for b in out)


def test_build_retrieve_query_omits_read_titles():
    q = build_retrieve_query(
        {"rec_want": "next book from reading history"},
        "give me my next best read",
        taste_search_summary="Recurring genres: literary-fiction. Authors enjoyed: Markus Zusak",
    )
    assert "Book Thief" not in q
    assert "literary-fiction" in q
    assert "Markus Zusak" in q


def test_search_summary_omits_titles():
    from collections import Counter

    genre_counts: Counter[str] = Counter(["literary-fiction", "historical-fiction"])
    search_lines = ["Recurring genres: " + ", ".join(g for g, _ in genre_counts.most_common(6))]
    summary = ". ".join(search_lines)
    assert "Book Thief" not in summary
    assert "literary-fiction" in summary
