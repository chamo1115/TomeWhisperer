"""Recommend node: explain rerank-locked picks or LLM-select from candidates."""

from __future__ import annotations

from dataclasses import asdict

from app.context import build_recommend_context
from app.formatting import stream_backlog_recommendations, stream_recommendations
from app.llm import (
    build_backlog_fallback_out,
    explain_recommendations,
    explain_recommendations_stream,
    recommend_backlog_books,
    recommend_backlog_books_stream,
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
    normalize_streamed_pick_blurbs,
    normalize_streamed_recommend_follow_up,
    recommendation_has_intro_before_picks,
    recommendation_has_numbered_picks,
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


def _stream_needs_catalog_rerender(
    cleaned: str,
    raw: str,
    book_ids: list[int],
    books: list[dict],
    read_list: list[dict],
    *,
    pick_min: int,
) -> bool:
    min_picks = pick_min if book_ids else 0
    if not cleaned.strip():
        return True
    if stream_recommend_needs_rerender(
        raw,
        book_ids,
        read_list,
        books,
        min_count=pick_min,
    ):
        return True
    if not recommendation_has_why_sections(cleaned, min_picks=min_picks):
        return True
    if not recommendation_has_numbered_picks(cleaned, min_picks=min_picks):
        return True
    if not recommendation_has_intro_before_picks(cleaned):
        return True
    return False


def _emit_buffered_stream_reply(stream, cleaned: str, *, pick_count: int = 3) -> None:
    import re

    from app.backlog_stream_followup import normalize_backlog_stream_follow_up
    from app.recommend_notes import normalize_title_markup, normalize_streamed_pick_blurbs

    normalized = normalize_title_markup(normalize_streamed_pick_blurbs(cleaned))
    if pick_count <= 0:
        pick_count = len(re.findall(r"^\d+\.\s+\*", normalized, flags=re.M)) or 3
    stream.start_reply()
    stream.write(normalize_backlog_stream_follow_up(normalized, pick_count=pick_count))
    stream.end_reply()


def _wants_recommend(state: AgentState) -> bool:
    return "recommend" in state.get("action_plan", [])


def _backlog_book_ids(candidates: list[dict], pick_keys: list[str]) -> list[int]:
    by_key = {c["key"]: c for c in candidates}
    ids: list[int] = []
    for key in pick_keys:
        row = by_key.get(key) or {}
        book_id = row.get("book_id")
        if book_id is not None:
            ids.append(int(book_id))
    return ids


def _backlog_picks_for_keys(candidate_dicts: list[dict], pick_keys: list[str]) -> list[dict]:
    by_key = {c["key"]: c for c in candidate_dicts}
    return [by_key[k] for k in pick_keys if k in by_key]


def _parse_backlog_stream_picks(cleaned: str, candidate_dicts: list[dict]) -> list[dict]:
    """Match numbered markdown picks from streamed backlog reply to candidates."""
    import re

    from app.list_match_utils import title_matches_query

    by_title = {(c.get("title") or "").strip().lower(): c for c in candidate_dicts}
    picks: list[dict] = []
    seen_keys: set[str] = set()

    def _add_candidate(cand: dict | None) -> None:
        if not cand:
            return
        key = cand.get("key")
        if key and key not in seen_keys:
            seen_keys.add(key)
            picks.append(cand)

    for m in re.finditer(r"^\d+\.\s+\*{1,2}([^*\n]+?)\*{1,2}", cleaned, re.M):
        raw_title = m.group(1).strip()
        if not raw_title:
            continue
        cand = by_title.get(raw_title.lower())
        if cand:
            _add_candidate(cand)
            continue
        for cand in candidate_dicts:
            if title_matches_query(raw_title, cand.get("title") or ""):
                _add_candidate(cand)
                break

    for m in re.finditer(r"^\d+\.\s+(.+?)(?:\s+by\s+|\s*$)", cleaned, re.M | re.I):
        raw = m.group(1).strip(" *")
        if not raw:
            continue
        for cand in candidate_dicts:
            if title_matches_query(raw, cand.get("title") or ""):
                _add_candidate(cand)
                break

    if not picks:
        for cand in candidate_dicts:
            title = (cand.get("title") or "").strip()
            if title and title_matches_query(cleaned, title):
                _add_candidate(cand)

    return picks


async def _record_backlog_picks(phone: str, picks: list[dict]) -> None:
    if not picks:
        return
    from app.find_book_context import record_backlog_recommendation_session

    await record_backlog_recommendation_session(store, phone, picks)


async def _run_backlog_recommend(state: AgentState) -> AgentState:
    from app.memory_retrieve import fetch_backlog_candidates, fetch_read_memory_context
    from app.find_book_context import reconcile_backlog_stream_picks

    stream = state.get("stream")
    if stream and stream.enabled:
        stream.status("Looking at your saved list…")

    phone = state["phone"]
    entities = state.get("entities", {})
    from app.reader_state import get_reader_state

    reader_state = await get_reader_state(store, phone)
    want_pool_size = int(reader_state.get("want_count") or 0)
    raw_candidates = await fetch_backlog_candidates(store, phone)
    if not raw_candidates:
        return {
            **state,
            "recommend_mode": "backlog",
            "backlog_candidates": [],
            "backlog_llm_out": None,
            "candidate_books": [],
            "llm_out": None,
            "book_ids_recommended": [],
            "parse_fail": True,
        }

    pick_min, pick_max = infer_requested_pick_count(state["user_msg"], entities)
    if len(raw_candidates) >= 3 and pick_min == 2 and pick_max == 3:
        pick_min, pick_max = 3, 3
    pick_min = max(1, min(pick_min, pick_max))

    candidate_dicts = [asdict(c) for c in raw_candidates]
    read_memory = await fetch_read_memory_context(store, phone)
    rec_prompt = entities.get("rec_query") or state["user_msg"]

    if stream and stream.enabled:
        parts: list[str] = []
        async for token in recommend_backlog_books_stream(
            rec_prompt,
            candidate_dicts,
            read_memory,
            pick_min=pick_min,
            pick_max=pick_max,
            reader_state=reader_state,
        ):
            parts.append(token)
        cleaned = "".join(parts).strip()
        if cleaned:
            from app.backlog_postprocess import (
                constrain_backlog_pick_rows,
                finalize_backlog_stream_text,
            )

            stream_picks = _parse_backlog_stream_picks(cleaned, candidate_dicts)
            stream_picks = reconcile_backlog_stream_picks(
                cleaned, candidate_dicts, stream_picks
            )
            stream_picks = constrain_backlog_pick_rows(
                stream_picks,
                candidate_dicts,
                pick_min=pick_min,
                pick_max=pick_max,
            )
            if not stream_picks and candidate_dicts:
                stream_picks = candidate_dicts[: min(pick_max, len(candidate_dicts))]
            cleaned = finalize_backlog_stream_text(
                cleaned,
                stream_picks,
                user_msg=state["user_msg"],
                reader_state=reader_state,
                backlog_size=want_pool_size or len(candidate_dicts),
            )
            await _record_backlog_picks(phone, stream_picks)
            _emit_buffered_stream_reply(
                stream, cleaned, pick_count=len(stream_picks)
            )
            pick_keys = [p["key"] for p in stream_picks]
            return {
                **state,
                "recommend_mode": "backlog",
                "backlog_candidates": candidate_dicts,
                "backlog_llm_out": None,
                "candidate_books": [],
                "llm_out": None,
                "book_ids_recommended": _backlog_book_ids(candidate_dicts, pick_keys),
                "parse_fail": False,
                "streamed_recommend": True,
            }

    llm_out, parse_fail = await recommend_backlog_books(
        rec_prompt,
        candidate_dicts,
        read_memory,
        pick_min=pick_min,
        pick_max=pick_max,
        reader_state=reader_state,
    )
    if llm_out is None:
        llm_out = build_backlog_fallback_out(
            candidate_dicts,
            pick_max=pick_max,
            backlog_size=want_pool_size or len(candidate_dicts),
        )
        parse_fail = True

    book_ids = _backlog_book_ids(candidate_dicts, llm_out.pick_keys)
    await _record_backlog_picks(
        phone, _backlog_picks_for_keys(candidate_dicts, llm_out.pick_keys)
    )
    footer_lines = None
    if stream and stream.enabled:
        from app.purchase_links import recommendation_footer_lines_for_user

        footer_lines = await recommendation_footer_lines_for_user(
            store, phone, pick_count=len(book_ids), from_want_list=True
        )
        stream_backlog_recommendations(
            stream,
            llm_out,
            candidate_dicts,
            backlog_size=want_pool_size or len(candidate_dicts),
            footer_lines=footer_lines,
        )
        return {
            **state,
            "recommend_mode": "backlog",
            "backlog_candidates": candidate_dicts,
            "backlog_llm_out": llm_out,
            "candidate_books": [],
            "llm_out": None,
            "book_ids_recommended": book_ids,
            "parse_fail": parse_fail,
            "streamed_recommend": True,
        }

    return {
        **state,
        "recommend_mode": "backlog",
        "backlog_candidates": candidate_dicts,
        "backlog_llm_out": llm_out,
        "candidate_books": [],
        "llm_out": None,
        "book_ids_recommended": book_ids,
        "parse_fail": parse_fail,
    }


async def recommend_node(state: AgentState) -> AgentState:
    if not _wants_recommend(state):
        return state

    if state.get("recommend_mode") == "backlog":
        return await _run_backlog_recommend(state)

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
    from app.memory_retrieve import fetch_read_fit_rows

    try:
        read_rows = await fetch_read_fit_rows(store, state["phone"])
    except Exception:
        read_rows = list(read_list or [])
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
        "read_rows": read_rows,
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
        "read_rows": read_rows,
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
            async for token in explain_recommendations_stream(
                rec_prompt,
                read_titles,
                locked_books,
                recommend_context,
                **explain_kw,
            ):
                parts.append(token)

            raw = "".join(parts)
            cleaned = sanitize_recommend_stream_leakage(raw)
            min_picks = min(pick_min, len(locked_ids))
            if _stream_needs_catalog_rerender(
                cleaned,
                raw,
                locked_ids,
                locked_books,
                read_list,
                pick_min=min_picks,
            ):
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

            _emit_buffered_stream_reply(stream, cleaned)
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

        if _stream_needs_catalog_rerender(
            cleaned,
            raw,
            book_ids,
            candidates,
            read_list,
            pick_min=pick_min if book_ids else 0,
        ):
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

        _emit_buffered_stream_reply(stream, cleaned)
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
