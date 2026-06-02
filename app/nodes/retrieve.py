"""Retrieve node: filter-before-rank vector search (M1.5)."""

from __future__ import annotations

from app.embedder import embed_text
from app.rec_constraints import build_retrieve_query, infer_avoid_from_message
from app.retrieve_pipeline import run_retrieve_pipeline
from app.state import AgentState
from app.store import Store
from app.taste import blend_query_with_read_embeddings, build_read_taste_context

store = Store()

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
    query = build_retrieve_query(
        entities,
        state["user_msg"],
        taste_search_summary=taste.get("search_summary", ""),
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
    candidates = run_retrieve_pipeline(
        query_vec,
        pool,
        read_list=read_list,
        prior_books=prior_books,
        entities=entities,
        user_msg=state["user_msg"],
        top_k=RETRIEVE_TOP_K,
    )

    return {
        **state,
        "candidate_books": candidates,
        "read_taste_summary": taste.get("summary", ""),
        "prior_recommended_books": prior_books,
    }
