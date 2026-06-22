"""Recommend node: explain rerank-locked picks or LLM-select from candidates."""

from __future__ import annotations

from app.context import build_recommend_context
from app.formatting import stream_recommendations
from app.llm import (
    explain_recommendations,
    explain_recommendations_stream,
    recommend_books,
    recommend_books_stream,
)
from app.observability import assess_weak_match
from app.rec_constraints import (
    filter_out_read_books,
    finalize_recommendation_ids,
    infer_requested_pick_count,
)
from app.recommend_notes import (
    build_catalog_recommend_out,
    ensure_recommendation_notes,
    recommendation_has_why_sections,
)
from app.recommend_stream_parse import parse_streamed_pick_ids
from app.recommend_stream_sanitize import (
    sanitize_recommend_stream_leakage,
    stream_recommend_needs_rerender,
)
from app.state import AgentState
from app.store import Store

store = Store()


def _clear_stream_before_rerender(stream) -> None:
    if hasattr(stream, "clear_reply"):
        stream.clear_reply()
    elif hasattr(stream, "reset_reply"):
        stream.reset_reply()


def _wants_recommend(state: AgentState) -> bool:
    return "recommend" in state.get("action_plan", [])


async def recommend_node(state: AgentState) -> AgentState:
    if not _wants_recommend(state):
        return state

    stream = state.get("stream")
    rerank_locked = bool(state.get("rerank_locked"))
    if stream and stream.enabled:
        stream.status("Choosing books for you…" if not rerank_locked else "Writing your picks…")

    candidates = list(state.get("candidate_books", []))
    read_list = state.get("read_list", [])
    candidates = filter_out_read_books(candidates, read_list)
    if not candidates:
        return {
            **state,
            "candidate_books": [],
            "llm_out": None,
            "book_ids_recommended": [],
            "parse_fail": state.get("parse_fail", False),
        }

    entities = state.get("entities", {})
    rec_prompt = entities.get("rec_query") or state["user_msg"]
    taste_summary = state.get("read_taste_summary", "")
    read_titles = [b["title"] for b in read_list]
    prior_books = state.get("prior_recommended_books") or await store.get_prior_recommended_books(
        state["phone"]
    )
    pick_min, pick_max = infer_requested_pick_count(state["user_msg"], entities)
    recommend_context = await build_recommend_context(store, state["phone"])
    query_led = bool(state.get("query_led"))
    retrieve_query_blob = state.get("retrieve_query_blob") or ""
    rec_want_text = (entities.get("rec_want") or state["user_msg"] or "").strip()
    notes_kw = {
        "read_titles": read_titles,
        "read_taste_summary": taste_summary,
        "query_led": query_led,
        "rec_want": rec_want_text,
    }
    explain_kw = {
        "rec_want": entities.get("rec_want"),
        "rec_avoid": entities.get("rec_avoid"),
        "read_taste_summary": taste_summary,
        "query_led": query_led,
        "retrieve_query_blob": retrieve_query_blob,
    }

    weak, _reason = assess_weak_match(
        entities.get("rec_want"),
        candidates,
        user_msg=state["user_msg"],
    )

    if rerank_locked:
        locked_books = candidates[:pick_max]
        locked_ids = [int(b["id"]) for b in locked_books]

        if stream and stream.enabled:
            parts: list[str] = []
            stream.start_reply()
            async for token in explain_recommendations_stream(
                rec_prompt,
                read_titles,
                locked_books,
                recommend_context,
                **explain_kw,
            ):
                parts.append(token)
                stream.write(token)

            raw = "".join(parts)
            cleaned = sanitize_recommend_stream_leakage(raw)
            needs_rerender = stream_recommend_needs_rerender(
                raw,
                locked_ids,
                read_list,
                locked_books,
                min_count=min(pick_min, len(locked_ids)),
            )
            missing_why = not recommendation_has_why_sections(
                cleaned, min_picks=min(pick_min, len(locked_ids))
            )
            if needs_rerender or not cleaned.strip() or missing_why:
                _clear_stream_before_rerender(stream)
                llm_out = build_catalog_recommend_out(
                    locked_ids,
                    locked_books,
                    **notes_kw,
                )
                stream_recommendations(
                    stream,
                    llm_out,
                    locked_books,
                    read_titles=read_titles,
                )
                return {
                    **state,
                    "candidate_books": locked_books,
                    "llm_out": llm_out,
                    "parse_fail": True,
                    "book_ids_recommended": locked_ids,
                    "weak_match": weak,
                    "streamed_recommend": True,
                    "stream_rerendered": True,
                }

            return {
                **state,
                "candidate_books": locked_books,
                "llm_out": None,
                "parse_fail": False,
                "book_ids_recommended": locked_ids,
                "weak_match": weak,
                "streamed_recommend": True,
            }

        llm_out, parse_fail = await explain_recommendations(
            rec_prompt,
            read_titles,
            locked_books,
            store,
            recommend_context,
            **explain_kw,
        )
        if llm_out is None:
            locked_ids = finalize_recommendation_ids(
                locked_ids,
                locked_books,
                entities,
                state["user_msg"],
                read_list=read_list,
                prior_books=prior_books,
                min_count=min(pick_min, len(locked_ids)),
                max_count=pick_max,
            )
            llm_out = build_catalog_recommend_out(
                locked_ids,
                locked_books,
                **notes_kw,
            )
            return {
                **state,
                "candidate_books": locked_books,
                "llm_out": llm_out,
                "parse_fail": True,
                "book_ids_recommended": locked_ids,
                "weak_match": weak,
            }

        llm_out.book_ids = locked_ids
        ensure_recommendation_notes(
            llm_out, locked_books, locked_ids, **notes_kw
        )
        return {
            **state,
            "candidate_books": locked_books,
            "llm_out": llm_out,
            "parse_fail": parse_fail,
            "book_ids_recommended": locked_ids,
            "weak_match": weak,
        }

    if stream and stream.enabled:
        parts: list[str] = []
        stream.start_reply()
        async for token in recommend_books_stream(
            rec_prompt,
            read_titles,
            candidates,
            recommend_context,
            pick_min=pick_min,
            pick_max=pick_max,
            **explain_kw,
        ):
            parts.append(token)
            stream.write(token)

        raw = "".join(parts)
        cleaned = sanitize_recommend_stream_leakage(raw)
        book_ids = parse_streamed_pick_ids(cleaned, candidates, read_list=read_list)
        book_ids = finalize_recommendation_ids(
            book_ids,
            candidates,
            entities,
            state["user_msg"],
            read_list=read_list,
            prior_books=prior_books,
            min_count=pick_min,
            max_count=pick_max,
        )
        if len(book_ids) < pick_min and len(candidates) >= pick_min:
            book_ids = finalize_recommendation_ids(
                [c["id"] for c in candidates[:pick_max]],
                candidates,
                entities,
                state["user_msg"],
                read_list=read_list,
                prior_books=prior_books,
                min_count=pick_min,
                max_count=pick_max,
            )

        needs_rerender = stream_recommend_needs_rerender(
            raw,
            book_ids,
            read_list,
            candidates,
            min_count=pick_min,
        )
        if needs_rerender or not recommendation_has_why_sections(
            cleaned, min_picks=pick_min if book_ids else 0
        ):
            _clear_stream_before_rerender(stream)
            llm_out = build_catalog_recommend_out(
                book_ids,
                candidates,
                **notes_kw,
            )
            books = [c for c in candidates if c["id"] in book_ids]
            if len(books) < len(book_ids):
                books = await store.get_books_by_ids(book_ids)
            stream_recommendations(
                stream,
                llm_out,
                books,
                read_titles=read_titles,
            )
            return {
                **state,
                "candidate_books": candidates,
                "llm_out": llm_out,
                "parse_fail": len(book_ids) == 0,
                "book_ids_recommended": book_ids,
                "weak_match": weak,
                "streamed_recommend": True,
                "stream_rerendered": True,
            }

        return {
            **state,
            "candidate_books": candidates,
            "llm_out": None,
            "parse_fail": len(book_ids) == 0,
            "book_ids_recommended": book_ids,
            "weak_match": weak,
            "streamed_recommend": True,
        }

    llm_out, parse_fail = await recommend_books(
        rec_prompt,
        read_titles,
        candidates,
        store,
        recommend_context,
        pick_min=pick_min,
        pick_max=pick_max,
        **explain_kw,
    )

    if llm_out is None:
        fallback_ids = [c["id"] for c in candidates[:pick_max]]
        fallback_ids = finalize_recommendation_ids(
            fallback_ids,
            candidates,
            entities,
            state["user_msg"],
            read_list=read_list,
            prior_books=prior_books,
            min_count=pick_min,
            max_count=pick_max,
        )
        return {
            **state,
            "candidate_books": candidates,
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
        min_count=pick_min,
        max_count=pick_max,
    )
    if len(llm_out.book_ids) < pick_min and len(candidates) >= pick_min:
        fallback_ids = [c["id"] for c in candidates[:pick_max]]
        llm_out.book_ids = finalize_recommendation_ids(
            fallback_ids,
            candidates,
            entities,
            state["user_msg"],
            read_list=read_list,
            prior_books=prior_books,
            min_count=pick_min,
            max_count=pick_max,
        )
    elif not llm_out.book_ids:
        fallback_ids = [c["id"] for c in candidates[:pick_max]]
        llm_out.book_ids = finalize_recommendation_ids(
            fallback_ids,
            candidates,
            entities,
            state["user_msg"],
            read_list=read_list,
            prior_books=prior_books,
            min_count=pick_min,
            max_count=pick_max,
        )

    ensure_recommendation_notes(
        llm_out,
        candidates,
        llm_out.book_ids,
        **notes_kw,
    )

    return {
        **state,
        "candidate_books": candidates,
        "llm_out": llm_out,
        "parse_fail": parse_fail or state.get("parse_fail", False),
        "book_ids_recommended": llm_out.book_ids,
        "weak_match": weak,
    }
