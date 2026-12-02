"""Intake node: load user, plan actions, extract entities."""

from __future__ import annotations

from typing import Any

from app.compound_actions import (
    apply_compound_log_recommend,
    augment_read_list_for_pending_logs,
    looks_like_compound_log_and_recommend,
)
from app.actions import primary_legacy_intent, prioritize_actions
from app.llm import plan_turn
from app.list_display import resolve_list_page
from app.list_utils import looks_like_list_request, resolve_list_target
from app.pending import (
    clear_pending_log_read,
    get_pending_log_read,
    get_pending_uncertain_wants,
    resolve_pending_author_reply,
    resolve_pending_uncertain_want_reply,
)
from app.rec_constraints import finalize_rec_entities
from app.discuss_utils import (
    has_recent_recommendations_in_context,
    looks_like_alternate_rec_request,
    looks_like_discuss_content,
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


def _recommend_mode_for_turn(
    user_msg: str,
    action_plan: list[str],
    conversation_context: str,
    want_count: int,
) -> str | None:
    if "recommend" not in action_plan:
        return None
    from app.memory_retrieve import infer_recommend_mode, looks_like_explicit_catalog_request

    mode = infer_recommend_mode(
        user_msg,
        conversation_context,
        action_plan,
        want_count=want_count,
    )
    if looks_like_explicit_catalog_request(user_msg) and mode != "read_history":
        return "catalog"
    return mode


async def intake_node(state: AgentState) -> AgentState:
    phone = state["phone"]
    user_msg = state["user_msg"]
    stream = state.get("stream")
    if stream and stream.enabled:
        stream.status("Understanding your message…")

    await store.get_or_create_user(phone)

    from app.pending_whisper import (
        clear_pending_whisper,
        get_pending_whisper,
        looks_like_whisper_pending_interrupt,
    )

    pending_whisper = await get_pending_whisper(store, phone)
    if pending_whisper:
        if looks_like_whisper_pending_interrupt(user_msg):
            await clear_pending_whisper(store, phone)
            from app.pending_whisper_send import clear_pending_whisper_send

            await clear_pending_whisper_send(store, phone)
        else:
            read_list = await store.get_read_list(phone)
            want_list = await store.get_want_list_ids(phone)
            return {
                **state,
                "action_plan": ["whisper"],
                "intent": "whisper",
                "entities": {"whisper_note": user_msg.strip()},
                "read_list": read_list,
                "want_list": want_list,
                "candidate_books": [],
                "llm_out": None,
                "parse_fail": False,
                "book_ids_recommended": [],
            }

    from app.multi_book_log import extract_book_titles_from_message, looks_like_multi_book_log
    from app.read_log import (
        apply_chat_log_read_routing,
        infer_finished_title,
        infer_finished_title_and_author,
        looks_like_chat_single_log_read,
        message_mentions_read_log,
    )
    from app.intent_utils import looks_like_add_want_request, looks_like_rec_request
    from app.moment_nav import looks_like_non_book_capture_text
    from app.telegram_routes import is_what_next_pinned_message, prepare_what_next_pinned

    # Jobs bar What next — pinned backlog recommend (TW-REG-124; never discuss).
    if is_what_next_pinned_message(user_msg):
        await prepare_what_next_pinned(store, phone)
        read_list = await store.get_read_list(phone)
        want_list = await store.get_want_list_ids(phone)
        want_rows = await store.get_want_list(phone)
        entities = finalize_rec_entities(user_msg, {}, has_recommend=True)
        return {
            **state,
            "action_plan": ["recommend"],
            "intent": "rec",
            "entities": entities,
            "read_list": read_list,
            "want_list": want_list,
            "recommend_mode": _recommend_mode_for_turn(
                user_msg, ["recommend"], state.get("conversation_context", ""), len(want_rows)
            ),
            "candidate_books": [],
            "llm_out": None,
            "parse_fail": False,
            "book_ids_recommended": [],
        }

    # Discuss / decide phrases must never become free-text custom wants
    # (e.g. "Im in between Anathem" after Add-books capture clears).
    if (
        looks_like_non_book_capture_text(user_msg)
        and not looks_like_add_want_request(user_msg)
        and not looks_like_rec_request(user_msg)
    ):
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

    if message_mentions_read_log(user_msg) and looks_like_multi_book_log(user_msg, {}):
        titles = extract_book_titles_from_message(user_msg)
        read_list = await store.get_read_list(phone)
        want_list = await store.get_want_list_ids(phone)
        return {
            **state,
            "action_plan": ["log_read"],
            "intent": "add_read",
            "entities": {
                "multiple_books": True,
                "book_titles": titles,
            },
            "read_list": read_list,
            "want_list": want_list,
            "candidate_books": [],
            "llm_out": None,
            "parse_fail": False,
            "book_ids_recommended": [],
        }

    from app.reading_start import looks_like_started_reading

    if looks_like_started_reading(user_msg):
        read_list = await store.get_read_list(phone)
        want_list = await store.get_want_list_ids(phone)
        return {
            **state,
            "action_plan": ["start_reading"],
            "intent": "start_reading",
            "entities": {},
            "read_list": read_list,
            "want_list": want_list,
            "candidate_books": [],
            "llm_out": None,
            "parse_fail": False,
            "book_ids_recommended": [],
        }

    if (
        looks_like_chat_single_log_read(user_msg)
        and not looks_like_add_want_request(user_msg)
    ):
        title, author = infer_finished_title_and_author(user_msg)
        action_plan, entities, _ = apply_chat_log_read_routing(
            user_msg, ["log_read"], {"title": title, "author": author}
        )
        read_list = await store.get_read_list(phone)
        want_list = await store.get_want_list_ids(phone)
        return {
            **state,
            "action_plan": action_plan,
            "intent": "add_read",
            "entities": entities,
            "read_list": read_list,
            "want_list": want_list,
            "candidate_books": [],
            "llm_out": None,
            "parse_fail": False,
            "book_ids_recommended": [],
        }

    if looks_like_compound_log_and_recommend(user_msg):
        compound = apply_compound_log_recommend(user_msg, [], {})
        if compound:
            action_plan, entities = compound
            entities = finalize_rec_entities(
                user_msg, entities, has_recommend="recommend" in action_plan
            )
            read_list = await store.get_read_list(phone)
            read_list = await augment_read_list_for_pending_logs(
                store, read_list, entities
            )
            want_list = await store.get_want_list_ids(phone)
            want_rows = await store.get_want_list(phone)
            return {
                **state,
                "action_plan": action_plan,
                "intent": "rec",
                "entities": entities,
                "read_list": read_list,
                "want_list": want_list,
                "recommend_mode": _recommend_mode_for_turn(
                    user_msg, action_plan, state.get("conversation_context", ""), len(want_rows)
                ),
                "candidate_books": [],
                "llm_out": None,
                "parse_fail": False,
                "book_ids_recommended": [],
            }

    from app.onboarding import (
        import_entries_to_dicts,
        looks_like_paste_import,
        parse_combined_import,
    )
    from app.paste_import_session import (
        clear_pending_import_continuation,
        get_pending_import_section,
        looks_like_paste_continuation,
        resolve_continuation_section,
        save_pending_import_continuation,
    )

    pending_section = await get_pending_import_section(store, phone)
    paste_continuation = (
        pending_section is not None
        and looks_like_paste_continuation(user_msg, pending_section)
    )

    # Card / discuss asks must never be misread as a multi-title paste import
    # (e.g. "Given my previous read books, why do you think I'll like …").
    from app.discuss_utils import (
        looks_like_justify_prior_pick,
        looks_like_saved_book_discuss_query,
    )
    from app.memory_retrieve import looks_like_memory_discuss_query
    from app.moment_nav import looks_like_non_book_capture_text

    discuss_not_paste = (
        looks_like_justify_prior_pick(user_msg, state.get("conversation_context", ""))
        or looks_like_memory_discuss_query(user_msg)
        or looks_like_saved_book_discuss_query(user_msg)
        or looks_like_non_book_capture_text(user_msg)
    )

    if (paste_continuation or looks_like_paste_import(user_msg)) and not discuss_not_paste:
        section = (
            resolve_continuation_section(pending_section, user_msg)
            if paste_continuation and pending_section
            else None
        )
        combined = parse_combined_import(
            user_msg,
            initial_section=section if paste_continuation else None,
        )
        from app.paste_import_session import import_expects_want_continuation

        expects_want = import_expects_want_continuation(
            user_msg,
            combined,
            paste_continuation=paste_continuation,
        )
        await save_pending_import_continuation(store, phone, combined.final_section)
        read_list = await store.get_read_list(phone)
        want_list = await store.get_want_list_ids(phone)
        if combined.is_combined:
            return {
                **state,
                "action_plan": ["import_both"],
                "intent": "add_read",
                "entities": {
                    "import_read_entries": import_entries_to_dicts(
                        combined.read_entries, for_want=False
                    ),
                    "import_want_entries": import_entries_to_dicts(
                        combined.want_entries, for_want=True
                    ),
                    "import_uncertain_entries": import_entries_to_dicts(
                        combined.uncertain_entries, for_want=True
                    ),
                    "import_truncated": combined.truncated,
                },
                "read_list": read_list,
                "want_list": want_list,
                "candidate_books": [],
                "llm_out": None,
                "parse_fail": False,
                "book_ids_recommended": [],
            }
        entries = combined.read_entries or combined.want_entries
        target = "read" if combined.read_entries else "want"
        action = "import_wants" if target == "want" else "import_reads"
        return {
            **state,
            "action_plan": [action],
            "intent": "add_want" if target == "want" else "add_read",
            "entities": {
                "import_titles": [e.fragment for e in entries],
                "import_entries": import_entries_to_dicts(
                    entries, for_want=target == "want"
                ),
                "import_uncertain_entries": import_entries_to_dicts(
                    combined.uncertain_entries, for_want=True
                ),
                "import_truncated": combined.truncated,
                "import_target": target,
                "import_expects_want_continuation": expects_want,
                "import_paste_continuation": paste_continuation,
            },
            "read_list": read_list,
            "want_list": want_list,
            "candidate_books": [],
            "llm_out": None,
            "parse_fail": False,
            "book_ids_recommended": [],
        }

    # Explicit "add X to my want list" must beat LLM rec/backlog misfires (E2).
    if looks_like_add_want_request(user_msg):
        ordinals = parse_add_want_ordinals(user_msg)
        titles = extract_want_titles_from_message(user_msg)
        entities: dict[str, Any] = {}
        if len(ordinals) >= 1:
            entities["ordinals"] = ordinals
            if len(ordinals) >= 2:
                entities["multiple_books"] = True
        elif len(titles) >= 2:
            from app.ingest_title import sanitize_title_author_entities

            entities = sanitize_title_author_entities({"book_titles": titles})
            entities["multiple_books"] = True
        elif len(titles) == 1:
            from app.ingest_title import sanitize_title_author_entities

            entities = sanitize_title_author_entities({"title": titles[0]})
        if entities:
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
                "parse_fail": False,
                "book_ids_recommended": [],
            }

    from app.intent_utils import looks_like_add_read_request
    from app.read_log import extract_add_read_title

    if looks_like_add_read_request(user_msg):
        title, author = extract_add_read_title(user_msg)
        if title:
            read_list = await store.get_read_list(phone)
            want_list = await store.get_want_list_ids(phone)
            entities: dict[str, Any] = {
                "title": title,
                "finished_book": {"title": title, "author": author},
            }
            if author:
                entities["author"] = author
            return {
                **state,
                "action_plan": ["log_read"],
                "intent": "add_read",
                "entities": entities,
                "read_list": read_list,
                "want_list": want_list,
                "candidate_books": [],
                "llm_out": None,
                "parse_fail": False,
                "book_ids_recommended": [],
            }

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

    from app.whisper_share import looks_like_whisper_request

    if looks_like_whisper_request(user_msg):
        read_list = await store.get_read_list(phone)
        want_list = await store.get_want_list_ids(phone)
        return {
            **state,
            "action_plan": ["whisper"],
            "intent": "whisper",
            "entities": {},
            "read_list": read_list,
            "want_list": want_list,
            "candidate_books": [],
            "llm_out": None,
            "parse_fail": False,
            "book_ids_recommended": [],
        }

    conversation_context = state.get("conversation_context", "")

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

    from app.intent_utils import looks_like_rec_request

    if looks_like_rec_request(user_msg):
        read_list = await store.get_read_list(phone)
        want_list = await store.get_want_list_ids(phone)
        want_rows = await store.get_want_list(phone)
        entities = finalize_rec_entities(user_msg, {}, has_recommend=True)
        return {
            **state,
            "action_plan": ["recommend"],
            "intent": "rec",
            "entities": entities,
            "read_list": read_list,
            "want_list": want_list,
            "recommend_mode": _recommend_mode_for_turn(
                user_msg, ["recommend"], conversation_context, len(want_rows)
            ),
            "candidate_books": [],
            "llm_out": None,
            "parse_fail": False,
            "book_ids_recommended": [],
        }

    if looks_like_list_request(user_msg):
        await clear_pending_log_read(store, phone)
        await clear_pending_whisper(store, phone)
        from app.pending_whisper_send import clear_pending_whisper_send

        await clear_pending_whisper_send(store, phone)
        read_list = await store.get_read_list(phone)
        want_list = await store.get_want_list_ids(phone)
        user = await store.get_or_create_user(phone)
        profile = user.get("profile_json") or {}
        list_target = resolve_list_target(user_msg, {})
        list_page = resolve_list_page(user_msg, profile, list_target)
        return {
            **state,
            "action_plan": ["list"],
            "intent": "list",
            "entities": {
                "list_target": list_target,
                "list_page": list_page,
            },
            "read_list": read_list,
            "want_list": want_list,
            "candidate_books": [],
            "llm_out": None,
            "parse_fail": False,
            "book_ids_recommended": [],
        }

    await clear_pending_import_continuation(store, phone)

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

    pending_wants = await get_pending_uncertain_wants(store, phone)
    if pending_wants:
        resolved_wants = resolve_pending_uncertain_want_reply(user_msg, pending_wants)
        if resolved_wants:
            read_list = await store.get_read_list(phone)
            want_list = await store.get_want_list_ids(phone)
            return {
                **state,
                "action_plan": ["add_want"],
                "intent": "add_want",
                "entities": {"pending_want_entries": resolved_wants},
                "read_list": read_list,
                "want_list": want_list,
                "candidate_books": [],
                "llm_out": None,
                "parse_fail": False,
                "book_ids_recommended": [],
            }

    from app.onboarding import resolve_welcome_routing

    welcome_variant = await resolve_welcome_routing(store, phone, user_msg)
    if welcome_variant:
        read_list = await store.get_read_list(phone)
        want_list = await store.get_want_list_ids(phone)
        return {
            **state,
            "action_plan": ["welcome"],
            "intent": "welcome",
            "entities": {"welcome_variant": welcome_variant},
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

    from app.read_log import apply_chat_log_read_routing

    action_plan, entities, log_read_routed = apply_chat_log_read_routing(
        user_msg, action_plan, entities
    )
    log_read_intent_override = log_read_routed

    from app.memory_retrieve import looks_like_memory_discuss_query

    if (
        not looks_like_memory_discuss_query(user_msg)
        and looks_like_batch_add_want(user_msg, entities)
    ):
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
        want_rows = await store.get_want_list(phone)
        return {
            **state,
            "action_plan": action_plan,
            "intent": "rec",
            "entities": entities,
            "read_list": read_list,
            "want_list": want_list,
            "recommend_mode": _recommend_mode_for_turn(
                user_msg, action_plan, conversation_context, len(want_rows)
            ),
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
    if log_read_intent_override:
        intent = "add_read"

    if looks_like_refined_rec_request(user_msg) or looks_like_rec_refinement_request(user_msg):
        action_plan = ["recommend"]
        intent = "rec"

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
        and not looks_like_discuss_content(user_msg)
    ):
        last_ids = await store.get_last_recommendations(phone)
        from app.find_book_context import get_last_recommendation_books

        last_books = await get_last_recommendation_books(store, phone)
        if not last_books and last_ids:
            last_books = await store.get_books_by_ids(last_ids)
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
    want_rows = await store.get_want_list(phone)

    return {
        **state,
        "action_plan": action_plan,
        "intent": intent,
        "entities": entities,
        "read_list": read_list,
        "want_list": want_list,
        "recommend_mode": _recommend_mode_for_turn(
            user_msg, action_plan, conversation_context, len(want_rows)
        ),
        "candidate_books": [],
        "llm_out": None,
        "parse_fail": parse_fail,
        "book_ids_recommended": [],
    }
