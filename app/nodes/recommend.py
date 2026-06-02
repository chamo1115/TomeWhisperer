"""Recommend node: LLM picks book_ids from candidates."""

from __future__ import annotations

from app.llm import recommend_books
from app.observability import assess_weak_match, prepend_weak_match_disclaimer
from app.rec_constraints import finalize_recommendation_ids
from app.recommend_notes import ensure_recommendation_notes
from app.state import AgentState
from app.store import Store

store = Store()


def _wants_recommend(state: AgentState) -> bool:
    return "recommend" in state.get("action_plan", [])


async def recommend_node(state: AgentState) -> AgentState:
    if not _wants_recommend(state):
        return state

    stream = state.get("stream")
    if stream and stream.enabled:
        stream.status("Choosing books for you…")

    candidates = state.get("candidate_books", [])
    if not candidates:
        return {
            **state,
            "llm_out": None,
            "book_ids_recommended": [],
            "parse_fail": state.get("parse_fail", False),
        }

    entities = state.get("entities", {})
    rec_prompt = entities.get("rec_query") or state["user_msg"]
    taste_summary = state.get("read_taste_summary", "")
    read_titles = [b["title"] for b in state.get("read_list", [])]
    llm_out, parse_fail = await recommend_books(
        rec_prompt,
        read_titles,
        candidates,
        store,
        state.get("conversation_context", ""),
        rec_want=entities.get("rec_want"),
        rec_avoid=entities.get("rec_avoid"),
        read_taste_summary=taste_summary,
    )

    weak, _reason = assess_weak_match(entities.get("rec_want"), candidates)

    read_list = state.get("read_list", [])
    prior_books = state.get("prior_recommended_books") or await store.get_prior_recommended_books(
        state["phone"]
    )

    if llm_out is None:
        fallback_ids = [c["id"] for c in candidates[:3]]
        fallback_ids = finalize_recommendation_ids(
            fallback_ids,
            candidates,
            entities,
            state["user_msg"],
            read_list=read_list,
            prior_books=prior_books,
        )
        return {
            **state,
            "llm_out": None,
            "parse_fail": True,
            "book_ids_recommended": fallback_ids,
            "weak_match": weak,
        }

    llm_out.book_ids = finalize_recommendation_ids(
        llm_out.book_ids,
        candidates,
        entities,
        state["user_msg"],
        read_list=read_list,
        prior_books=prior_books,
    )
    if len(llm_out.book_ids) < 2 and len(candidates) >= 2:
        fallback_ids = [c["id"] for c in candidates[:3]]
        llm_out.book_ids = finalize_recommendation_ids(
            fallback_ids,
            candidates,
            entities,
            state["user_msg"],
            read_list=read_list,
            prior_books=prior_books,
        )
    elif not llm_out.book_ids:
        fallback_ids = [c["id"] for c in candidates[:3]]
        llm_out.book_ids = finalize_recommendation_ids(
            fallback_ids,
            candidates,
            entities,
            state["user_msg"],
            read_list=read_list,
            prior_books=prior_books,
        )

    ensure_recommendation_notes(llm_out, candidates, llm_out.book_ids)

    if weak and llm_out.intro:
        llm_out.intro = prepend_weak_match_disclaimer(llm_out.intro)
    elif weak:
        llm_out.intro = prepend_weak_match_disclaimer("")

    return {
        **state,
        "llm_out": llm_out,
        "parse_fail": parse_fail or state.get("parse_fail", False),
        "book_ids_recommended": llm_out.book_ids,
        "weak_match": weak,
    }
