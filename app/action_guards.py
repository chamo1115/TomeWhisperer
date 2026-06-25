"""High-confidence corrections after the planner (structural patterns only)."""

from __future__ import annotations

from typing import Any

from app.actions import prioritize_actions
from app.intent_utils import looks_like_add_want_request
from app.list_utils import looks_like_list_request
from app.read_list_utils import infer_remove_read_entities, looks_like_remove_read_request
from app.title_list_parse import parse_title_list_from_add_message
from app.want_list_utils import infer_remove_want_entities, looks_like_remove_want_request


def apply_action_guards(
    user_msg: str,
    actions: list[str],
    entities: dict[str, Any] | None = None,
) -> tuple[list[str], dict[str, Any]]:
    """
    Fix planner mistakes on unambiguous patterns (delete from list, etc.).
    Does not replace the planner for open-ended intent like recommend vs list.
    """
    entities = dict(entities or {})
    actions = list(actions)

    if looks_like_list_request(user_msg):
        actions = [a for a in actions if a not in ("log_read", "add_want", "remove_read", "remove_want")]
        if "list" not in actions:
            actions.insert(0, "list")

    if looks_like_remove_read_request(user_msg):
        actions = [a for a in actions if a != "log_read"]
        if "remove_read" not in actions:
            actions.append("remove_read")
        entities.pop("finished_book", None)
        entities.pop("title", None)
        rem = infer_remove_read_entities(user_msg, {})
        for key, value in rem.items():
            if value is not None:
                entities[key] = value

    if looks_like_add_want_request(user_msg):
        actions = [a for a in actions if a not in ("list", "log_read")]
        if "add_want" not in actions:
            actions.append("add_want")
        entities.pop("list_target", None)
        extracted = parse_title_list_from_add_message(user_msg)
        if len(extracted) >= 2:
            entities["book_titles"] = extracted
            entities["multiple_books"] = True
        elif len(extracted) == 1:
            entities.setdefault("title", extracted[0])

    if looks_like_remove_want_request(user_msg):
        actions = [a for a in actions if a not in ("log_read", "add_want")]
        if "remove_want" not in actions:
            actions.append("remove_want")
        entities.pop("finished_book", None)
        entities.pop("title", None)
        rem = infer_remove_want_entities(user_msg, {})
        for key, value in rem.items():
            if value is not None:
                entities[key] = value

    return prioritize_actions(actions), entities
