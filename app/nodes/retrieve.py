"""Retrieve node: filter-before-rank vector search (M1.5 + M1.6 query blob)."""

from __future__ import annotations

from app.embedder import embed_text
from app.rec_constraints import build_retrieve_query, infer_avoid_from_message
from app.rec_query_decompose import build_retrieve_query_context
from app.reranker import recall_top_k, rerank_candidates, rerank_top_k, reranker_enabled
from app.retrieve_pipeline import run_retrieve_pipeline
from app.state import AgentState
from app.store import Store
from app.taste import blend_query_with_read_embeddings, build_read_taste_context

store = Store()

# Legacy pool size when reranker disabled (Goodreads path).
RETRIEVE_TOP_K = 10


def _wants_recommend(state: AgentState) -> bool:
    return "recommend" in state.get("action_plan", [])


async def retrieve_node(state: AgentState) -> AgentState:
    if not _wants_recommend(state):
        return state

    stream = state.get("stream")
    if stream and stream.enabled:
        stream.status("Searching the catalog…")

    read_list = state.get("read_list", [])
    want_list = set(state.get("want_list", []))
    read_ids = {b["id"] for b in read_list if b.get("id")}
    exclude = read_ids | want_list

    entities = state.get("entities", {})
    prior_books = await store.get_prior_recommended_books(state["phone"])
    prior_ids = {b["id"] for b in prior_books}
    exclude |= prior_ids

    if entities.get("exclude_prior_recommendations"):
        last_rec_ids = await store.get_last_recommendations(state["phone"])
        exclude |= set(last_rec_ids)

    taste = await build_read_taste_context(store, read_list)
    query_ctx = await build_retrieve_query_context(
        store,
        state["user_msg"],
        entities,
        read_list,
        taste_summary=taste.get("summary", ""),
        catalog_read_books=taste.get("catalog_books"),
    )
    query = build_retrieve_query(
        entities,
        state["user_msg"],
        taste_search_summary=taste.get("search_summary", ""),
        retrieve_query_blob=query_ctx.blob,
    )

    query_vec = embed_text(query)
    catalog_for_blend = taste["catalog_books"]
    avoid_msg = infer_avoid_from_message(state["user_msg"]) or ""
    if "dune" in ((entities.get("rec_avoid") or "") + avoid_msg).lower():
        catalog_for_blend = [
            b for b in catalog_for_blend if "dune" not in (b.get("title") or "").lower()
        ]
    query_vec = blend_query_with_read_embeddings(query_vec, catalog_for_blend)

    pool = await store.fetch_rating_pool(exclude_ids=exclude)
    recall_k = recall_top_k() if reranker_enabled() else RETRIEVE_TOP_K
    recall_candidates = run_retrieve_pipeline(
        query_vec,
        pool,
        read_list=read_list,
        prior_books=prior_books,
        entities=entities,
        user_msg=state["user_msg"],
        top_k=recall_k,
        retrieve_query_blob=query_ctx.blob,
    )

    rerank_locked = False
    candidates = recall_candidates
    if reranker_enabled() and query_ctx.blob.strip() and recall_candidates:
        import os

        candidates = rerank_candidates(
            query_ctx.blob,
            recall_candidates,
            top_k=rerank_top_k(),
        )
        rerank_locked = True
        if os.getenv("DEBUG_RETRIEVE", "").strip() in ("1", "true", "yes"):
            import sys

            top = candidates[0] if candidates else {}
            print(
                f"[retrieve] reranked {len(recall_candidates)} → {len(candidates)}; "
                f"top={(top.get('title') or '?')[:40]} score={top.get('rerank_score')}",
                file=sys.stderr,
            )

    return {
        **state,
        "candidate_books": candidates,
        "recall_candidates": recall_candidates,
        "read_taste_summary": taste.get("summary", ""),
        "prior_recommended_books": prior_books,
        "retrieve_query_blob": query_ctx.blob,
        "rec_query_source": query_ctx.source,
        "rerank_locked": rerank_locked,
    }
