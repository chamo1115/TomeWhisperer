"""Intake node: load user, plan actions, extract entities."""

from __future__ import annotations

from typing import Any

from app.compound_actions import apply_compound_log_recommend, augment_read_list_for_pending_logs
from app.actions import primary_legacy_intent, prioritize_actions
from app.llm import plan_turn
from app.list_utils import looks_like_list_request, resolve_list_target
from app.pending import clear_pending_log_read, get_pending_log_read, resolve_pending_author_reply
from app.rec_constraints import finalize_rec_entities
from app.discuss_utils import (
    has_recent_recommendations_in_context,
    looks_like_discuss_followup,
    looks_like_discuss_pick_question,
    looks_like_justify_prior_pick,
    looks_like_rec_refinement_request,
    looks_like_refined_rec_request,
    looks_like_why_about_recommendations,
    redirect_discuss_to_recommend_topic,
)
from app.multi_book_log import (
    looks_like_multi_book_log,
    resolve_book_titles,
)
from app.want_list_log import (
    extract_want_titles_from_message,
    looks_like_batch_add_want,
    parse_add_want_ordinals,
)
from app.state import AgentState, Intent
from app.store import Store

store = Store()


async def intake_node(state: AgentState) -> AgentState:
    phone = state["phone"]
    user_msg = state["user_msg"]
    stream = state.get("stream")
    if stream and stream.enabled:
        stream.status("Understanding your message…")

    await store.get_or_create_user(phone)

    if looks_like_list_request(user_msg):
        await clear_pending_log_read(store, phone)
        read_list = await store.get_read_list(phone)
        want_list = await store.get_want_list_ids(phone)
        return {
            **state,
            "action_plan": ["list"],
            "intent": "list",
            "entities": {"list_target": resolve_list_target(user_msg, {})},
            "read_list": read_list,
            "want_list": want_list,
            "candidate_books": [],
            "llm_out": None,
            "parse_fail": False,
            "book_ids_recommended": [],
        }

    pending = await get_pending_log_read(store, phone)
    if pending:
        resolved = resolve_pending_author_reply(user_msg, pending)
        if resolved:
            action_plan = ["log_read"]
            entities = resolved
            if isinstance(resolved.get("finished_book"), dict):
                pass
            else:
                entities["finished_book"] = {
                    "title": resolved.get("title"),
                    "author": resolved.get("author"),
                }
            intent: Intent = "add_read"
            read_list = await store.get_read_list(phone)
            want_list = await store.get_want_list_ids(phone)
            return {
                **state,
                "action_plan": action_plan,
                "intent": intent,
                "entities": entities,
                "read_list": read_list,
                "want_list": want_list,
                "candidate_books": [],
                "llm_out": None,
                "parse_fail": False,
                "book_ids_recommended": [],
            }

    # Unambiguous rec-from-history requests — skip flaky planner (saves latency too).
    # Removed: trust the planner LLM for recommend vs list; guards only fix structural ops.
    conversation_context = state.get("conversation_context", "")

    from app.find_book_utils import looks_like_find_book_request, normalize_find_book_message

    if looks_like_find_book_request(user_msg):
        from app.find_book_utils import extract_find_book_title

        entities: dict[str, Any] = {}
        normalized = normalize_find_book_message(user_msg)
        title = extract_find_book_title(normalized)
        if title:
            entities["title"] = title
        read_list = await store.get_read_list(phone)
        want_list = await store.get_want_list_ids(phone)
        return {
            **state,
            "action_plan": ["find_book"],
            "intent": "find_book",
            "entities": entities,
            "read_list": read_list,
            "want_list": want_list,
            "candidate_books": [],
            "llm_out": None,
            "parse_fail": False,
            "book_ids_recommended": [],
        }

    from app.discuss_utils import should_route_to_discuss

    if await should_route_to_discuss(store, phone, user_msg, conversation_context):
        read_list = await store.get_read_list(phone)
        want_list = await store.get_want_list_ids(phone)
        return {
            **state,
            "action_plan": ["discuss"],
            "intent": "discuss",
            "entities": {},
            "read_list": read_list,
            "want_list": want_list,
            "candidate_books": [],
            "llm_out": None,
            "parse_fail": False,
            "book_ids_recommended": [],
        }

    plan_out, parse_fail = await plan_turn(
        user_msg,
        conversation_context,
    )
    if plan_out and plan_out.actions:
        action_plan = prioritize_actions(plan_out.actions)
        entities = plan_out.entities or {}
    else:
        action_plan = ["help"]
        entities = {}
        parse_fail = True

    if looks_like_batch_add_want(user_msg, entities):
        ordinals = parse_add_want_ordinals(user_msg)
        if len(ordinals) >= 2:
            entities = {**entities, "ordinals": ordinals, "multiple_books": True}
        else:
            titles = extract_want_titles_from_message(user_msg)
            if len(titles) >= 2:
                entities = {**entities, "book_titles": titles, "multiple_books": True}
        if entities.get("ordinals") or entities.get("book_titles"):
            read_list = await store.get_read_list(phone)
            want_list = await store.get_want_list_ids(phone)
            return {
                **state,
                "action_plan": ["add_want"],
                "intent": "add_want",
                "entities": entities,
                "read_list": read_list,
                "want_list": want_list,
                "candidate_books": [],
                "llm_out": None,
                "parse_fail": parse_fail,
                "book_ids_recommended": [],
            }

    compound = apply_compound_log_recommend(user_msg, action_plan, entities)
    if compound:
        action_plan, entities = compound
        entities = finalize_rec_entities(
            user_msg, entities, has_recommend="recommend" in action_plan
        )
        read_list = await store.get_read_list(phone)
        read_list = await augment_read_list_for_pending_logs(store, read_list, entities)
        want_list = await store.get_want_list_ids(phone)
        return {
            **state,
            "action_plan": action_plan,
            "intent": "rec",
            "entities": entities,
            "read_list": read_list,
            "want_list": want_list,
            "candidate_books": [],
            "llm_out": None,
            "parse_fail": parse_fail,
            "book_ids_recommended": [],
        }

    if looks_like_multi_book_log(user_msg, entities):
        titles = resolve_book_titles(user_msg, entities)
        if len(titles) >= 2:
            entities = {**entities, "book_titles": titles, "multiple_books": True}
            read_list = await store.get_read_list(phone)
            want_list = await store.get_want_list_ids(phone)
            return {
                **state,
                "action_plan": ["log_read"],
                "intent": "add_read",
                "entities": entities,
                "read_list": read_list,
                "want_list": want_list,
                "candidate_books": [],
                "llm_out": None,
                "parse_fail": parse_fail,
                "book_ids_recommended": [],
            }

    intent = primary_legacy_intent(action_plan)

    if looks_like_refined_rec_request(user_msg) or looks_like_rec_refinement_request(user_msg):
        action_plan = ["recommend"]
        intent = "rec"

    from app.discuss_utils import looks_like_alternate_rec_request

    if looks_like_alternate_rec_request(user_msg):
        action_plan = ["recommend"]
        intent = "rec"

    if looks_like_discuss_pick_question(user_msg):
        action_plan = ["discuss"]
        intent = "discuss"

    from app.find_book_context import parse_discuss_pick_ordinal

    if (
        "discuss" in action_plan
        and has_recent_recommendations_in_context(conversation_context)
        and not parse_discuss_pick_ordinal(user_msg)
        and not looks_like_refined_rec_request(user_msg)
        and not looks_like_rec_refinement_request(user_msg)
        and not looks_like_justify_prior_pick(user_msg, conversation_context)
        and not looks_like_why_about_recommendations(user_msg)
        and not looks_like_discuss_followup(user_msg, conversation_context)
    ):
        last_ids = await store.get_last_recommendations(phone)
        last_books = await store.get_books_by_ids(last_ids) if last_ids else []
        rec_topic = redirect_discuss_to_recommend_topic(user_msg, last_books)
        if rec_topic:
            action_plan = ["recommend"]
            intent = "rec"
            entities = {**entities, "rec_want": rec_topic, "rec_query": rec_topic}
    entities = finalize_rec_entities(
        user_msg, entities, has_recommend="recommend" in action_plan
    )

    read_list = await store.get_read_list(phone)
    want_list = await store.get_want_list_ids(phone)

    return {
        **state,
        "action_plan": action_plan,
        "intent": intent,
        "entities": entities,
        "read_list": read_list,
        "want_list": want_list,
        "candidate_books": [],
        "llm_out": None,
        "parse_fail": parse_fail,
        "book_ids_recommended": [],
    }
