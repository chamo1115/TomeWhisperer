"""M1.6 Step 4: cross-encoder rerank tests."""

from __future__ import annotations

import pytest

from app.reranker import (
    candidate_rerank_text,
    rerank_candidates,
    rerank_query_text,
    set_rerank_scorer,
)


def test_rerank_query_strips_anchor_line():
    blob = (
        "Anchor reference (do not recommend this title): Da Vinci Code. "
        "Emphasize tropes: historical-fiction, psychological-thriller"
    )
    assert "Da Vinci Code" not in rerank_query_text(blob)
    assert "historical-fiction" in rerank_query_text(blob)


def test_candidate_rerank_text_uses_pitch_and_blob():
    book = {
        "title": "Example",
        "author": "Author",
        "llm_pitch_snippet": "A tense conspiracy thriller.",
        "search_text_blob": "Example Author historical-fiction thriller",
        "tropes": ["historical-fiction", "psychological-thriller"],
    }
    text = candidate_rerank_text(book)
    assert "conspiracy" in text
    assert "historical-fiction" in text


def test_rerank_candidates_orders_by_score():
    def fake_scorer(pairs: list[tuple[str, str]]) -> list[float]:
        scores: list[float] = []
        for _query, doc in pairs:
            if "thriller latin" in doc.lower():
                scores.append(3.0)
            elif "romance cookbook" in doc.lower():
                scores.append(0.5)
            else:
                scores.append(1.0)
        return scores

    set_rerank_scorer(fake_scorer)
    try:
        books = [
            {"id": 1, "title": "Weak", "search_text_blob": "romance cookbook"},
            {"id": 2, "title": "Strong", "search_text_blob": "thriller latin america historical"},
            {"id": 3, "title": "Mid", "search_text_blob": "general fiction"},
        ]
        out = rerank_candidates(
            "historical thriller Latin America",
            books,
            top_k=2,
        )
        assert [b["id"] for b in out] == [2, 3]
        assert out[0]["rerank_score"] == 3.0
    finally:
        set_rerank_scorer(None)


@pytest.mark.asyncio
async def test_retrieve_node_sets_rerank_locked(monkeypatch):
    monkeypatch.setenv("CATALOG_SOURCE", "openlibrary")
    monkeypatch.setenv("RERANKER_ENABLED", "1")
    monkeypatch.setenv("RETRIEVE_RECALL_TOP_K", "5")
    monkeypatch.setenv("RERANK_TOP_K", "2")

    import numpy as np

    from app.nodes import retrieve as retrieve_mod
    from app.rec_query_decompose import RetrieveQueryContext, DecomposedRecQuery
    from app.reranker import set_rerank_scorer

    def fake_scorer(pairs: list[tuple[str, str]]) -> list[float]:
        return [float(len(pairs) - i) for i in range(len(pairs))]

    set_rerank_scorer(fake_scorer)

    pool = [
        {
            "id": i,
            "title": f"Book {i}",
            "author": "A",
            "genres": "fiction",
            "avg_rating": 4.0,
            "description": f"Book {i}",
            "search_text_blob": f"book {i} survival",
            "tropes": ["survival"],
            "embedding": np.ones(384, dtype=np.float32).tobytes(),
        }
        for i in range(1, 8)
    ]

    class FakeStore:
        async def get_prior_recommended_books(self, phone):
            return []

        async def get_last_recommendations(self, phone):
            return []

        async def fetch_retrieve_pool(self, query_embedding, exclude_ids=None, pool_size=None):
            return pool

    async def fake_query_ctx(*_args, **_kwargs):
        return RetrieveQueryContext(
            blob="Emphasize tropes: survival",
            decomposed=DecomposedRecQuery(),
            source="rules",
        )

    async def fake_taste(_s, _r):
        return {"summary": "", "search_summary": "", "catalog_books": []}

    retrieve_mod.store = FakeStore()
    monkeypatch.setattr(retrieve_mod, "build_retrieve_query_context", fake_query_ctx)
    monkeypatch.setattr(retrieve_mod, "embed_text", lambda _q: np.ones(384, dtype=np.float32))
    monkeypatch.setattr(retrieve_mod, "build_read_taste_context", fake_taste)
    monkeypatch.setattr(
        retrieve_mod,
        "blend_query_with_read_embeddings",
        lambda q, _c: q,
    )

    state = await retrieve_mod.retrieve_node(
        {
            "phone": "+1",
            "user_msg": "survival sci-fi picks",
            "action_plan": ["recommend"],
            "read_list": [],
            "want_list": [],
            "entities": {"rec_want": "survival", "rec_avoid": ""},
        }
    )

    assert state.get("rerank_locked") is True
    assert len(state.get("candidate_books", [])) == 2
    assert len(state.get("recall_candidates", [])) == 5

    set_rerank_scorer(None)


@pytest.mark.asyncio
async def test_recommend_node_rerank_locked_streams_explanation(monkeypatch):
    """Locked rerank path must stream tokens, not block on explain_recommendations JSON."""
    from app.nodes import recommend as recommend_mod
    from app.streaming import TerminalReplyStream

    tokens = [
        "Three survival picks.\n\n"
        "1. *A* by X\n"
        "   **Why I think you'll like this:** If you want tense survival, this fits.\n"
        "   **About this book:** A stranded crew fights the elements.\n\n"
        "2. *B* by Y\n"
        "   **Why I think you'll like this:** Same survival lane as your ask.\n"
        "   **About this book:** Isolation on an ice world.\n\n"
        "3. *C* by Z\n"
        "   **Why I think you'll like this:** Hard-scrabble endurance throughout.\n"
        "   **About this book:** A marathon across a dead planet.\n"
    ]

    async def fake_explain_stream(*_args, **_kwargs):
        for t in tokens:
            yield t

    async def fake_context(*_args, **_kwargs):
        return ""

    monkeypatch.setattr(recommend_mod, "build_recommend_context", fake_context)
    monkeypatch.setattr(recommend_mod, "explain_recommendations_stream", fake_explain_stream)

    class FakeStore:
        async def get_prior_recommended_books(self, _phone):
            return []

    recommend_mod.store = FakeStore()

    stream = TerminalReplyStream(enabled=True)
    state = await recommend_mod.recommend_node(
        {
            "phone": "+1",
            "user_msg": "survival sci-fi",
            "action_plan": ["recommend"],
            "read_list": [],
            "prior_recommended_books": [],
            "entities": {"rec_want": "survival", "rec_avoid": ""},
            "rerank_locked": True,
            "candidate_books": [
                {"id": 1, "title": "A", "author": "X"},
                {"id": 2, "title": "B", "author": "Y"},
                {"id": 3, "title": "C", "author": "Z"},
            ],
            "stream": stream,
        }
    )

    assert state.get("streamed_recommend") is True
    assert state.get("book_ids_recommended") == [1, 2, 3]
    assert state.get("stream_rerendered") is not True
    assert "**Why I think you'll like this:**" in stream.full_reply
    assert "Three survival picks." in stream.full_reply
    assert stream.reply_started is True


@pytest.mark.asyncio
async def test_recommend_node_rerender_emits_single_reply(monkeypatch):
    """Failed validation buffers the draft, then emits one catalog-formatted reply."""
    from app.nodes import recommend as recommend_mod
    from app.streaming import TerminalReplyStream

    tokens = [
        "Bad LLM draft.\n\n"
        "1. *The Martian* by Andy Weir\n"
        "   **Why I think you'll like this:** Already read.\n"
        "   **About this book:** Survival.\n\n"
        "2. *Dune* by Frank Herbert\n"
        "   **Why I think you'll like this:** Epic.\n"
        "   **About this book:** Desert planet.\n"
    ]

    async def fake_explain_stream(*_args, **_kwargs):
        for t in tokens:
            yield t

    async def fake_context(*_args, **_kwargs):
        return ""

    monkeypatch.setattr(recommend_mod, "build_recommend_context", fake_context)
    monkeypatch.setattr(recommend_mod, "explain_recommendations_stream", fake_explain_stream)

    class FakeStore:
        async def get_prior_recommended_books(self, _phone):
            return []

    recommend_mod.store = FakeStore()

    stream = TerminalReplyStream(enabled=True)
    read_list = [{"id": 10, "title": "The Martian", "author": "Andy Weir"}]
    state = await recommend_mod.recommend_node(
        {
            "phone": "+1",
            "user_msg": "survival sci-fi",
            "action_plan": ["recommend"],
            "read_list": read_list,
            "prior_recommended_books": [],
            "entities": {"rec_want": "survival", "rec_avoid": ""},
            "rerank_locked": True,
            "candidate_books": [
                {"id": 10, "title": "The Martian", "author": "Andy Weir"},
                {"id": 12, "title": "Dune", "author": "Frank Herbert"},
                {"id": 13, "title": "Project Hail Mary", "author": "Andy Weir"},
            ],
            "stream": stream,
        }
    )

    assert state.get("stream_rerendered") is True
    assert "Bad LLM draft." not in stream.full_reply
    assert "1. *The Martian* by Andy Weir" not in stream.full_reply
    assert "think you'll like" in stream.full_reply


@pytest.mark.asyncio
async def test_rerank_locked_prose_draft_not_flashed_before_catalog_format(monkeypatch):
    """Compound-style explain stream (no numbered list) emits one formatted reply only."""
    from app.nodes import recommend as recommend_mod
    from app.streaming import TerminalReplyStream

    draft = (
        "Unsheltered by Barbara Kingsolver\n\n"
        "**Why I think you'll like this:** If you enjoyed Demon Copperhead…\n"
    )

    async def fake_explain_stream(*_args, **_kwargs):
        yield draft

    async def fake_context(*_args, **_kwargs):
        return ""

    monkeypatch.setattr(recommend_mod, "build_recommend_context", fake_context)
    monkeypatch.setattr(recommend_mod, "explain_recommendations_stream", fake_explain_stream)

    class FakeStore:
        async def get_prior_recommended_books(self, _phone):
            return []

    recommend_mod.store = FakeStore()

    stream = TerminalReplyStream(enabled=True)
    state = await recommend_mod.recommend_node(
        {
            "phone": "+1",
            "user_msg": "I just finished Demon Copperhead. What should I read next?",
            "action_plan": ["recommend", "log_read"],
            "read_list": [],
            "prior_recommended_books": [],
            "entities": {"rec_want": "", "rec_avoid": ""},
            "rerank_locked": True,
            "candidate_books": [
                {"id": 1, "title": "Unsheltered", "author": "Barbara Kingsolver"},
                {"id": 2, "title": "The Poisonwood Bible", "author": "Barbara Kingsolver"},
                {"id": 3, "title": "The monsters of Templeton", "author": "Lauren Groff"},
            ],
            "stream": stream,
        }
    )

    assert state.get("stream_rerendered") is True
    assert "1. *Unsheltered* by Barbara Kingsolver" in stream.full_reply
    assert "here are three picks" in stream.full_reply
    assert "Unsheltered by Barbara Kingsolver\n\n**Why" not in stream.full_reply
