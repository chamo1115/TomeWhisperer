"""Action plan types and execution order."""

from __future__ import annotations

VALID_ACTIONS = frozenset(
    {
        "recommend",
        "log_read",
        "list",
        "add_want",
        "remove_want",
        "remove_read",
        "discuss",
        "find_book",
        "help",
        "welcome",
        "import_reads",
        "import_wants",
        "import_both",
    }
)

# Legacy intent labels and common planner mistakes → canonical action names.
ACTION_ALIASES: dict[str, str] = {
    "rec": "recommend",
    "recommendation": "recommend",
    "recommendations": "recommend",
    "suggest": "recommend",
    "add_read": "log_read",
    "read": "log_read",
    "log": "log_read",
    "want": "add_want",
    "add": "add_want",
    "find": "find_book",
    "get_links": "find_book",
    "acquire": "find_book",
}

# User-facing actions run first (reply content); backend persistence after.
USER_FACING_ORDER = (
    "recommend",
    "discuss",
    "find_book",
    "list",
    "add_want",
    "remove_want",
    "remove_read",
    "help",
    "welcome",
)
BACKEND_ORDER = ("log_read",)

ACTION_TO_INTENT: dict[str, str] = {
    "recommend": "rec",
    "log_read": "add_read",
    "list": "list",
    "add_want": "add_want",
    "remove_want": "remove_want",
    "remove_read": "remove_read",
    "discuss": "discuss",
    "find_book": "find_book",
    "help": "help",
    "welcome": "welcome",
    "import_reads": "add_read",
    "import_wants": "add_want",
    "import_both": "add_read",
}


def _canonical_action(name: str) -> str | None:
    key = name.strip().lower().replace("-", "_")
    if key in VALID_ACTIONS:
        return key
    return ACTION_ALIASES.get(key)


def normalize_actions(raw: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for action in raw:
        key = _canonical_action(str(action))
        if key and key not in seen:
            out.append(key)
            seen.add(key)
    return out


def infer_actions_from_message(
    user_msg: str,
    entities: dict | None = None,
    *,
    conversation_context: str = "",
) -> list[str]:
    """Heuristic fallback when the planner returns the wrong JSON shape or only help."""
    from app.discuss_utils import apply_discuss_override, looks_like_discuss_followup
    from app.find_book_utils import looks_like_find_book_request
    from app.intent_utils import (
        looks_like_add_want_request,
        looks_like_discuss_request,
        looks_like_rec_request,
    )
    from app.list_utils import looks_like_list_request
    from app.read_log import infer_finished_title, resolve_finished_book

    entities = dict(entities or {})
    msg = user_msg.strip()
    lower = msg.lower()

    if lower in {"help", "?"}:
        return ["help"]

    actions: list[str] = []
    if looks_like_list_request(msg):
        actions.append("list")

    from app.want_list_utils import looks_like_remove_want_request

    if looks_like_remove_want_request(msg):
        actions.append("remove_want")

    from app.read_list_utils import looks_like_remove_read_request

    if looks_like_remove_read_request(msg):
        actions.append("remove_read")

    if looks_like_discuss_followup(msg, conversation_context):
        if "list" not in actions and not looks_like_find_book_request(msg):
            return ["discuss"]

    from app.find_book_utils import looks_like_find_book_request

    if looks_like_find_book_request(msg):
        return ["find_book"]

    from app.action_guards import apply_action_guards
    from app.compound_actions import apply_compound_log_recommend

    compound = apply_compound_log_recommend(msg, actions, entities)
    if compound:
        actions, entities = compound
        actions, entities = apply_action_guards(msg, actions, entities)
        return actions

    if looks_like_add_want_request(msg):
        actions.append("add_want")
    if looks_like_find_book_request(msg):
        actions.append("find_book")
    else:
        from app.memory_retrieve import looks_like_memory_discuss_query

        if looks_like_memory_discuss_query(msg) or looks_like_discuss_request(msg):
            actions.append("discuss")
    if looks_like_rec_request(msg):
        actions.append("recommend")

    from app.read_log import message_mentions_read_log
    from app.taste import wants_rec_from_reading_history

    title, _author = resolve_finished_book(msg, entities)
    if not title:
        title = entities.get("title") or infer_finished_title(msg)
    if (
        title
        and not wants_rec_from_reading_history(msg)
        and message_mentions_read_log(msg)
        and not looks_like_rec_request(msg)
    ):
        if "remove_read" not in actions and "remove_want" not in actions:
            actions.append("log_read")
            entities.setdefault("title", title)
            finished = entities.get("finished_book")
            if not isinstance(finished, dict) or not finished.get("title"):
                entities["finished_book"] = {"title": title, "author": entities.get("author")}

    actions = prioritize_actions(actions)
    actions = _prefer_find_book_over_recommend(msg, actions)
    actions = apply_discuss_override(msg, conversation_context, actions)
    actions = _prefer_recommend_over_list(msg, actions)
    actions = _prefer_add_want_over_list(msg, actions)
    from app.action_guards import apply_action_guards

    actions, entities = apply_action_guards(msg, actions, entities)
    return actions


def _prefer_find_book_over_recommend(user_msg: str, actions: list[str]) -> list[str]:
    from app.purchase_links import is_purchase_link_primary_request

    if "find_book" not in actions:
        return actions
    if is_purchase_link_primary_request(user_msg):
        return ["find_book"]
    if "recommend" in actions and is_purchase_link_primary_request(user_msg):
        return ["find_book"]
    return actions


def _prefer_add_want_over_list(user_msg: str, actions: list[str]) -> list[str]:
    from app.intent_utils import looks_like_add_want_request

    if looks_like_add_want_request(user_msg) and "add_want" in actions:
        return [a for a in actions if a != "list"] or ["add_want"]
    return actions


def _prefer_recommend_over_list(user_msg: str, actions: list[str]) -> list[str]:
    from app.memory_retrieve import looks_like_backlog_rec_request, looks_like_vague_rec_request
    from app.taste import wants_rec_from_reading_history

    if (
        looks_like_backlog_rec_request(user_msg)
        or looks_like_vague_rec_request(user_msg)
        or wants_rec_from_reading_history(user_msg)
    ):
        if not actions or actions == ["help"]:
            return ["recommend"]
        if "recommend" in actions and "list" in actions:
            return [a for a in actions if a != "list"]
        if actions == ["list"]:
            return ["recommend"]
    return actions


def coerce_plan_payload(data: dict) -> tuple[dict, bool]:
    """
    Repair planner JSON (legacy intent field, book lists instead of actions, etc.).
    Returns (payload for PlanOut, whether the model ignored the action schema).
    """
    malformed = bool(
        data.keys() & {"options", "books", "recommendations", "book_ids", "reply"}
    )

    entities = dict(data.get("entities") or {})
    for key in (
        "title",
        "author",
        "ordinal",
        "sentiment",
        "multiple_books",
        "list_target",
        "finished_book",
        "rec_query",
        "rec_want",
        "rec_avoid",
        "book_titles",
        "exclude_prior_recommendations",
    ):
        if key in data and data[key] is not None:
            entities.setdefault(key, data[key])

    actions_raw = data.get("actions")
    if actions_raw is None and data.get("intent"):
        actions_raw = [data["intent"]]
    if isinstance(actions_raw, str):
        actions_raw = [actions_raw]
    if not isinstance(actions_raw, list):
        actions_raw = []

    actions = normalize_actions(actions_raw)
    if not actions:
        malformed = True

    return {"actions": actions, "entities": entities}, malformed


def prioritize_actions(actions: list[str]) -> list[str]:
    """User-facing work first, then backend (e.g. log_read after recommend)."""
    normalized = normalize_actions(actions)
    ordered: list[str] = []
    for action in USER_FACING_ORDER + BACKEND_ORDER:
        if action in normalized:
            ordered.append(action)
    return ordered


def primary_legacy_intent(action_plan: list[str]) -> str:
    if not action_plan:
        return "help"
    return ACTION_TO_INTENT.get(action_plan[0], "help")


def plan_includes(state: dict, action: str) -> bool:
    return action in state.get("action_plan", [])
