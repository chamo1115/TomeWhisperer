"""Ollama LLM client with Pydantic parsing and retries."""

from __future__ import annotations

import json
import os
import re
from collections.abc import AsyncIterator
from typing import Any, Callable, TypeVar

import httpx
from pydantic import BaseModel, Field, field_validator, model_validator

from app.actions import (
    coerce_plan_payload,
    infer_actions_from_message,
    normalize_actions,
    prioritize_actions,
)
from app.prompts import (
    get_backlog_recommend_stream_system,
    get_backlog_recommend_system,
    get_discuss_stream_system,
    get_discuss_system,
    get_rec_query_decompose_system,
    get_recommend_explain_stream_system,
    get_recommend_explain_system,
    get_recommend_stream_system,
    get_recommend_system,
    INTENT_SYSTEM,
    PLAN_SYSTEM,
)
from app.catalog_pitches import enrichment_pitch_for_book
from app.discuss_utils import apply_discuss_override
from app.rec_constraints import finalize_rec_entities
from app.action_guards import apply_action_guards
from app.store import Store

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:14b")
OLLAMA_INTENT_MODEL = os.getenv("OLLAMA_INTENT_MODEL", "qwen2.5:14b")

T = TypeVar("T", bound=BaseModel)


class IntentOut(BaseModel):
    intent: str
    entities: dict[str, Any] = Field(default_factory=dict)


class PlanOut(BaseModel):
    actions: list[str] = Field(default_factory=list)
    entities: dict[str, Any] = Field(default_factory=dict)

    @field_validator("actions", mode="before")
    @classmethod
    def coerce_actions(cls, v: Any) -> list[str]:
        if v is None:
            return []
        if isinstance(v, str):
            return [v]
        return list(v)


class DiscussOut(BaseModel):
    reply: str


class BookNote(BaseModel):
    book_id: int
    blurb: str


class RecommendOut(BaseModel):
    intro: str = ""
    reasoning: str = ""  # legacy alias; intro preferred
    book_ids: list[int] = Field(max_length=3)
    book_notes: list[BookNote] = Field(default_factory=list)
    follow_up: str

    @field_validator("book_ids")
    @classmethod
    def non_empty_ids(cls, v: list[int]) -> list[int]:
        if not v:
            raise ValueError("book_ids must contain at least 1 id")
        return v

    @model_validator(mode="after")
    def sync_intro_reasoning(self) -> RecommendOut:
        if not self.intro and self.reasoning:
            self.intro = self.reasoning
        elif self.intro and not self.reasoning:
            self.reasoning = self.intro
        return self


class RecQueryDecomposeOut(BaseModel):
    anchor_title: str | None = None
    anchor_author: str | None = None
    emphasize_tropes: list[str] = Field(default_factory=list)
    emphasize_themes: list[str] = Field(default_factory=list)
    pacing: str | None = None
    target_audience: str | None = None
    setting_regions: list[str] = Field(default_factory=list)
    avoid_tropes: list[str] = Field(default_factory=list)
    free_text: str = ""
    use_read_list_profile: bool = False


class BacklogPickNote(BaseModel):
    candidate_key: str
    blurb: str


class BacklogRecommendOut(BaseModel):
    intro: str = ""
    pick_keys: list[str] = Field(default_factory=list)
    pick_notes: list[BacklogPickNote] = Field(default_factory=list)
    follow_up: str = ""

    @field_validator("pick_keys")
    @classmethod
    def non_empty_keys(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("pick_keys must contain at least 1 key")
        return v


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", text)
        if match:
            return json.loads(match.group())
        raise


def _chat_payload(
    system: str,
    user: str,
    *,
    model: str,
    stream: bool,
    json_format: bool,
    temperature: float,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "stream": stream,
        "options": {"temperature": temperature},
    }
    if json_format:
        payload["format"] = "json"
    return payload


async def call_ollama(
    system: str,
    user: str,
    *,
    model: str | None = None,
    temperature: float = 0.2,
) -> str:
    model = model or OLLAMA_MODEL
    payload = _chat_payload(
        system, user, model=model, stream=False, json_format=True, temperature=temperature
    )
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(f"{OLLAMA_BASE_URL}/api/chat", json=payload)
        resp.raise_for_status()
        data = resp.json()
        return data["message"]["content"]


async def stream_ollama_tokens(
    system: str,
    user: str,
    *,
    model: str | None = None,
    temperature: float = 0.2,
    json_format: bool = False,
) -> AsyncIterator[str]:
    """Yield text tokens from Ollama's streaming chat API."""
    model = model or OLLAMA_MODEL
    payload = _chat_payload(
        system,
        user,
        model=model,
        stream=True,
        json_format=json_format,
        temperature=temperature,
    )
    async with httpx.AsyncClient(timeout=120.0) as client:
        async with client.stream(
            "POST", f"{OLLAMA_BASE_URL}/api/chat", json=payload
        ) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except json.JSONDecodeError:
                    continue
                token = data.get("message", {}).get("content") or ""
                if token:
                    yield token
                if data.get("done"):
                    break


async def parse_with_retry(
    system: str,
    user: str,
    model_cls: type[T],
    *,
    model: str | None = None,
    post_validate: Callable[[T], T] | None = None,
    preprocess: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    max_retries: int = 2,
) -> tuple[T | None, bool]:
    """Returns (parsed_model, parse_fail)."""
    last_error: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            raw = await call_ollama(system, user, model=model)
            data = _extract_json(raw)
            if preprocess:
                data = preprocess(data)
            parsed = model_cls.model_validate(data)
            if post_validate:
                parsed = post_validate(parsed)
            return parsed, False
        except Exception as exc:
            last_error = exc
            user = f"{user}\n\nPrevious attempt failed: {exc}. Return valid JSON only."
    return None, True


def _with_context(conversation_context: str, user_msg: str) -> str:
    if not conversation_context or conversation_context == "(no prior conversation)":
        return user_msg
    return f"{conversation_context}\n\n---\nCurrent user message:\n{user_msg}"


async def classify_intent(
    user_msg: str,
    conversation_context: str = "",
) -> tuple[IntentOut | None, bool]:
    return await parse_with_retry(
        INTENT_SYSTEM,
        _with_context(conversation_context, user_msg),
        IntentOut,
        model=OLLAMA_INTENT_MODEL,
    )


async def plan_turn(
    user_msg: str,
    conversation_context: str = "",
) -> tuple[PlanOut | None, bool]:
    schema_ignored = False

    def preprocess(data: dict[str, Any]) -> dict[str, Any]:
        nonlocal schema_ignored
        coerced, malformed = coerce_plan_payload(data)
        schema_ignored = schema_ignored or malformed
        return coerced

    def normalize_plan(out: PlanOut) -> PlanOut:
        entities = dict(out.entities or {})
        actions = prioritize_actions(normalize_actions(out.actions))

        if not actions or schema_ignored or actions == ["help"]:
            inferred = infer_actions_from_message(
                user_msg, entities, conversation_context=conversation_context
            )
            if inferred and inferred != ["help"]:
                actions = inferred

        actions = apply_discuss_override(user_msg, conversation_context, actions)
        from app.actions import _prefer_recommend_over_list

        actions = _prefer_recommend_over_list(user_msg, actions)
        actions, entities = apply_action_guards(user_msg, actions, entities)

        if not actions:
            actions = ["help"]
        entities = finalize_rec_entities(user_msg, entities, has_recommend="recommend" in actions)

        return PlanOut(actions=actions, entities=entities)

    result, parse_fail = await parse_with_retry(
        PLAN_SYSTEM,
        _with_context(conversation_context, user_msg),
        PlanOut,
        model=OLLAMA_INTENT_MODEL,
        preprocess=preprocess,
        post_validate=normalize_plan,
    )

    if result is None:
        entities: dict[str, Any] = {}
        inferred = infer_actions_from_message(
            user_msg, entities, conversation_context=conversation_context
        )
        if inferred:
            inferred = apply_discuss_override(user_msg, conversation_context, inferred)
            entities = finalize_rec_entities(
                user_msg, entities, has_recommend="recommend" in inferred
            )
            inferred, entities = apply_action_guards(user_msg, inferred, entities)
            return PlanOut(actions=inferred, entities=entities), True

    return result, parse_fail


async def discuss_recommendations(
    user_msg: str,
    conversation_context: str,
    recommended_books: list[dict[str, Any]],
    *,
    read_books: list[dict[str, Any]] | None = None,
    read_context_section: str | None = None,
    discuss_intent: str | None = None,
    discuss_submode: str | None = None,
) -> tuple[DiscussOut | None, bool]:
    if not recommended_books:
        return None, True

    prompt = _discuss_books_prompt(
        user_msg,
        conversation_context,
        recommended_books,
        read_books=read_books,
        read_context_section=read_context_section,
        discuss_intent=discuss_intent,
        discuss_submode=discuss_submode,
    )
    return await parse_with_retry(
        get_discuss_system(discuss_intent, discuss_submode=discuss_submode),
        prompt,
        DiscussOut,
    )


def _sanitize_discuss_book_description(description: str, *, pick_title: str) -> str:
    """Neutralize cross-title vibe metaphors; suppress non-English OL copy."""
    from app.catalog_pitches import looks_non_english_catalog_text

    text = (description or "").strip()
    if not text:
        return "No description in catalog."
    if looks_non_english_catalog_text(text):
        return (
            "No English catalog description on file — use title/author/genres only; "
            "do not invent plot; never paste non-English copy."
        )
    pick_l = (pick_title or "").lower()
    if "martian" not in pick_l and re.search(r"(?i)\bmartian\s+energy\b", text):
        text = re.sub(
            r"(?i)\b(?:very\s+)?martian\s+energy\b",
            "hard-SF problem-solving energy",
            text,
        )
        if "Vibe metaphor only" not in text:
            text += (
                " [Vibe metaphor only — NOT a finished read of *The Martian* "
                "unless listed under finished reads.]"
            )
    return text[:900]


def _discuss_books_prompt(
    user_msg: str,
    conversation_context: str,
    recommended_books: list[dict[str, Any]],
    *,
    read_books: list[dict[str, Any]] | None = None,
    read_context_section: str | None = None,
    discuss_intent: str | None = None,
    discuss_submode: str | None = None,
) -> str:
    def _format_book_block(b: dict[str, Any]) -> str:
        raw_desc = b.get("description") or ""
        title = str(b.get("title") or "")
        # Keep Raw memory vs Catalog as separate prompt fields for memory queries.
        if discuss_intent in ("memory_query", "compare_backlog") and (
            "## Raw memory" in raw_desc or "## Catalog" in raw_desc
        ):
            memory_part = raw_desc
            catalog_part = ""
            if "## Catalog" in raw_desc:
                memory_part, catalog_part = raw_desc.split("## Catalog", 1)
                catalog_part = "## Catalog" + catalog_part
            memory_part = _sanitize_discuss_book_description(
                memory_part.strip(), pick_title=title
            )
            catalog_part = (
                _sanitize_discuss_book_description(catalog_part.strip(), pick_title=title)
                if catalog_part.strip()
                else "(No catalog entry on file.)"
            )
            # Why/Who: omit Genres — models lecture mythology/historical-fiction
            # from metadata into Synthesis even when evidence is only a capture note.
            if discuss_submode in ("why_saved", "who_recommended"):
                return (
                    f"- id={b['id']}: {b['title']} by {b['author']}\n"
                    f"  {memory_part}\n"
                    f"  {catalog_part}"
                )
            return (
                f"- id={b['id']}: {b['title']} by {b['author']}\n"
                f"  Genres: {b.get('genres', '') or 'unknown'}\n"
                f"  {memory_part}\n"
                f"  {catalog_part}"
            )
        return (
            f"- id={b['id']}: {b['title']} by {b['author']}\n"
            f"  Genres: {b.get('genres', '') or 'unknown'}\n"
            f"  Description: {_sanitize_discuss_book_description(raw_desc, pick_title=title)}"
        )

    books_text = "\n".join(_format_book_block(b) for b in recommended_books)
    # Last-rec / Simon list history often re-injects "Martian energy" into Recent conversation.
    conversation_context = re.sub(
        r"(?i)\b(?:very\s+)?martian\s+energy\b",
        "hard-SF problem-solving energy",
        conversation_context or "",
    )
    read_section = read_context_section or ""
    if not read_section and read_books:
        read_lines = [
            f"- {b['title']} by {b.get('author') or 'unknown'}" for b in read_books[:25]
        ]
        read_section = (
            "\n\nBooks they've read (use to explain fit — do not recommend new titles):\n"
            + "\n".join(read_lines)
        )
    memory_section = ""
    if discuss_intent in ("memory_query", "compare_backlog", "friend_rec_query"):
        if discuss_submode == "why_saved":
            memory_section = (
                "\n\nWHY-SAVED (PP19): Write **Synthesis** then **About** only (no Memory section). "
                "Recover why this title matters to this person — anchor on their note, friend angles, "
                "status/provenance if present. No catalog in Synthesis; no N-friends-only filler; "
                "never label whisper text as the user's note; not a 'read now' pitch."
            )
        elif discuss_submode == "who_recommended":
            memory_section = (
                "\n\nWHO-RECOMMENDED (PP19): Write **Synthesis** then **About** only (no Memory section). "
                "Name EVERY friend with angles when notes differ; no vacuous N-friends / "
                "'each provided their own reason' filler; no catalog in Synthesis."
            )
        elif discuss_submode == "what_i_thought":
            memory_section = (
                "\n\nWHAT-I-THOUGHT: Sections — Synthesis → About → Memory (raw). "
                "Lead with the user's own note."
            )
        elif discuss_submode == "why_should_read":
            memory_section = (
                "\n\nWHY-SHOULD-READ: Decision support for starting this title now — note/mood + one fit "
                "argument + short catalog line. Different from a tell-me-more essay."
            )
        elif discuss_submode == "dnf_reflect":
            memory_section = (
                "\n\nDNF REFLECT: Use Read note and event history honestly — reflective, not a sales pitch."
            )
        elif discuss_intent == "compare_backlog":
            mood = ""
            if re.search(
                r"\b(?:exhausted|tired|light|short|cozy|quick|tonight)\b",
                (user_msg or "").lower(),
            ):
                mood = (
                    "\n\nMOOD CHOOSE: User named a current mood — pick ONE winner for tonight "
                    "and justify with friend notes / length / intensity. Do not fence-sit."
                )
            memory_section = (
                "\n\nCOMPARE: Side-by-side using notes + catalog blurbs — synthesize differences in tone, "
                "length, and subject."
                + mood
            )
        elif discuss_intent == "friend_rec_query":
            memory_section = (
                "\n\nFRIEND REC: Numbered list of every recommended title + friend note. "
                "Do NOT recommend new catalog books."
            )
        else:
            memory_section = (
                "\n\nMEMORY SYNTHESIS (tell me more): Sections — Synthesis → About → Memory (raw)."
            )
    has_friend_whisper = any(
        "Friend recommendation" in (b.get("description") or "")
        or "(whisper):" in (b.get("description") or "")
        for b in recommended_books
    )
    if has_friend_whisper and discuss_intent == "memory_query" and discuss_submode != "dnf_reflect":
        memory_section += (
            "\nRequired: List EVERY friend in Memory (raw). Put catalog plot ONLY under About this book. "
            "Never label a friend whisper as the user's note. Minimum three sentences total when catalog exists."
        )
    if discuss_intent == "justify_prior":
        memory_section = (
            "\n\nJUSTIFY MODE: Answer about the ONE recommended pick only. "
            "Use DecisionProfile + Preferred fit anchors; each cite needs a concrete trait. "
            "If DecisionProfile lists Honest non-fit, acknowledge it — do not oversell length/stack. "
            "If anchors are empty/weak, skip read cites. Exact pick title. 2 short paragraphs max."
        )
    if discuss_intent == "last_rec" and discuss_submode == "pick_synthesis":
        memory_section = (
            "\n\nPICK SYNTHESIS: Lead with the pick's Description substance. "
            "Optionally cite one Preferred fit anchor with a concrete trait; skip if weak. "
            "Never treat Catalog/note metaphors ('Martian energy', 'like The Martian') as "
            "books they finished — even if those phrases appear in Recent conversation. "
            "Only finished-read / Preferred fit anchors count. Exact pick title. 3–5 sentences."
        )
    # Sticky when any pick desc still smells like a cross-title metaphor (chat history too).
    if any(
        re.search(r"(?i)martian|vibe metaphor only", b.get("description") or "")
        and "martian" not in (b.get("title") or "").lower()
        for b in recommended_books
    ) or re.search(r"(?i)martian\s+energy", conversation_context or ""):
        memory_section += (
            "\nCRITICAL: Ignore 'Martian energy' / soft 'like The Martian' phrases in notes "
            "or conversation history. The user has NOT logged The Martian as finished "
            "unless that exact title appears under finished reads / Preferred fit anchors."
        )
    if discuss_submode == "why_should_read":
        memory_section += (
            "\nPrefer Preferred fit anchors for any read-list cite; skip weak analogies."
        )
    has_no_catalog_only = any(
        "(No catalog entry on file" in (b.get("description") or "")
        for b in recommended_books
    )
    if has_no_catalog_only and discuss_intent == "memory_query":
        memory_section += (
            "\nThis title is not in the catalog — use the saved note only; "
            "do not invent catalog blurbs, plot, or if/might speculation about what the book is."
        )
    return (
        f"{conversation_context}\n\n"
        f"Recommended books:\n{books_text}"
        f"{read_section}"
        f"{memory_section}\n\n"
        f"---\nCurrent user message:\n{user_msg}"
    )


async def discuss_recommendations_stream(
    user_msg: str,
    conversation_context: str,
    recommended_books: list[dict[str, Any]],
    *,
    read_books: list[dict[str, Any]] | None = None,
    read_context_section: str | None = None,
    discuss_intent: str | None = None,
    discuss_submode: str | None = None,
) -> AsyncIterator[str]:
    """Stream a plain-text discuss reply (for CLI)."""
    if not recommended_books:
        yield "Ask me for recommendations first, then we can talk about them."
        return

    prompt = _discuss_books_prompt(
        user_msg,
        conversation_context,
        recommended_books,
        read_books=read_books,
        read_context_section=read_context_section,
        discuss_intent=discuss_intent,
        discuss_submode=discuss_submode,
    )
    async for token in stream_ollama_tokens(
        get_discuss_stream_system(discuss_intent, discuss_submode=discuss_submode),
        prompt,
        model=OLLAMA_MODEL,
        json_format=False,
    ):
        yield token


def _truncate(text: str, max_len: int = 1500) -> str:
    if len(text) <= max_len:
        return text
    return "…" + text[-max_len:]


def _format_candidate_for_prompt(
    book: dict[str, Any],
    *,
    read_rows: list[dict[str, Any]] | None = None,
    used_anchor_titles: set[str] | None = None,
) -> str:
    from app.catalog_pitches import prefer_english_catalog_text
    from app.recommend_notes import fit_anchor_titles_for_book

    english = prefer_english_catalog_text(book)
    pitch = enrichment_pitch_for_book(book)
    if english and pitch and english == pitch.strip():
        body = english[:900]
        body_label = "Pitch"
    elif english:
        body = english[:900]
        body_label = "Description"
    else:
        genres = (book.get("genres") or book.get("subjects") or "").strip() or "unknown"
        body = (
            f"(No English catalog blurb on file — genres: {genres}. "
            "Paraphrase lightly from title/author/genres only; do not invent plot.)"
        )
        body_label = "Description"
    lines = [
        f"- id={book['id']}: {book['title']} by {book['author']}",
        f"  Genres: {book.get('genres', '') or 'unknown'}",
        f"  {body_label}: {body}",
    ]
    if read_rows is not None:
        anchors = fit_anchor_titles_for_book(
            book, read_rows, used_titles=used_anchor_titles, limit=1
        )
        if anchors:
            if used_anchor_titles is not None:
                used_anchor_titles.update(anchors)
            lines.append(
                "  Preferred fit anchors: "
                + "; ".join(f"*{t}*" for t in anchors)
                + " — cite only with a concrete shared trait for THIS pick"
            )
        else:
            lines.append(
                "  Preferred fit anchors: (none — do NOT force a read-list analogy; "
                "lead with catalog + the user's ask)"
            )
    return "\n".join(lines)


def _query_led_prompt_block(
    *,
    query_led: bool,
    rec_want: str | None,
    user_msg: str,
    retrieve_query_blob: str = "",
) -> list[str]:
    if not query_led:
        return []
    criteria = (rec_want or user_msg).strip()
    lines = [
        "QUERY-LED MODE: The user named specific search criteria (genre, mood, setting, region, tropes, or anchor book).",
        f"Their ask: {criteria}",
    ]
    if retrieve_query_blob.strip():
        lines.append(f"Search emphasis: {_truncate(retrieve_query_blob, 500)}")
    lines.extend(
        [
            "Lead each synthesized blurb paragraph with how THIS PICK matches that ask — setting, genre, tropes, tone.",
            "Do NOT open every blurb with 'If you enjoyed [read-list title]…' unless that read genuinely shares the same criteria.",
            "Reading taste / read-list titles are secondary — use only for pacing or depth overlap when relevant.",
            "",
        ]
    )
    return lines


def _build_recommend_user_prompt(
    user_msg: str,
    read_titles: list[str],
    prompt_candidates: list[dict[str, Any]],
    recommend_context: str = "",
    *,
    rec_want: str | None = None,
    rec_avoid: str | None = None,
    read_taste_summary: str = "",
    pick_min: int = 2,
    pick_max: int = 3,
    query_led: bool = False,
    retrieve_query_blob: str = "",
    read_rows: list[dict[str, Any]] | None = None,
) -> str:
    used: set[str] = set()
    candidates_text = "\n".join(
        _format_candidate_for_prompt(b, read_rows=read_rows, used_anchor_titles=used)
        for b in prompt_candidates
    )
    ctx = _truncate(recommend_context) if recommend_context else ""
    if pick_min == pick_max:
        pick_line = f"Pick exactly {pick_max} books"
    else:
        pick_line = f"Pick {pick_min}-{pick_max} books"
    forbidden = ", ".join(read_titles) or "none"
    parts: list[str] = []
    if ctx:
        parts.append(ctx)
        parts.append("")
    parts.extend(
        _query_led_prompt_block(
            query_led=query_led,
            rec_want=rec_want,
            user_msg=user_msg,
            retrieve_query_blob=retrieve_query_blob,
        )
    )
    parts.extend(
        [
            f"User request: {user_msg}",
            f"Want: {rec_want or 'not specified'}",
            f"Avoid: {rec_avoid or 'not specified'}",
            f"FORBIDDEN — never recommend as picks (already read): {forbidden}",
            (
                "Reading taste (secondary — pacing overlap only when QUERY-LED MODE): "
                f"{read_taste_summary or 'not summarized'}"
                if query_led
                else f"Reading taste (use for fit): {read_taste_summary or 'not summarized'}"
            ),
            (
                "Each blurb MUST be ONE unique English paragraph synthesizing ask-fit + catalog substance "
                "(no Why/About headers). Use Preferred fit anchors per pick when listed; never the same "
                "read for every pick. Use *Title* markup, never quoted titles."
                if query_led
                else "Each blurb MUST be ONE unique English paragraph synthesizing fit + catalog substance "
                "(no Why/About headers). Use Preferred fit anchors per pick when listed; never the same "
                "read for every pick. Use *Title* markup, never quoted titles."
            ),
            "Forbidden titles must NOT appear as numbered picks.",
            f"{pick_line} ONLY from these {len(prompt_candidates)} candidates — each a different book:",
            candidates_text,
        ]
    )
    return "\n".join(parts)


def _build_explain_user_prompt(
    user_msg: str,
    read_titles: list[str],
    locked_books: list[dict[str, Any]],
    recommend_context: str = "",
    *,
    rec_want: str | None = None,
    rec_avoid: str | None = None,
    read_taste_summary: str = "",
    query_led: bool = False,
    retrieve_query_blob: str = "",
    read_rows: list[dict[str, Any]] | None = None,
) -> str:
    locked_ids = [int(b["id"]) for b in locked_books]
    used: set[str] = set()
    books_text = "\n".join(
        _format_candidate_for_prompt(b, read_rows=read_rows, used_anchor_titles=used)
        for b in locked_books
    )
    ctx = _truncate(recommend_context) if recommend_context else ""
    forbidden = ", ".join(read_titles) or "none"
    parts: list[str] = []
    if ctx:
        parts.append(ctx)
        parts.append("")
    parts.extend(
        _query_led_prompt_block(
            query_led=query_led,
            rec_want=rec_want,
            user_msg=user_msg,
            retrieve_query_blob=retrieve_query_blob,
        )
    )
    parts.extend(
        [
            f"User request: {user_msg}",
            f"Want: {rec_want or 'not specified'}",
            f"Avoid: {rec_avoid or 'not specified'}",
            f"FORBIDDEN — already read: {forbidden}",
            (
                "Reading taste (secondary — pacing overlap only when QUERY-LED MODE): "
                f"{read_taste_summary or 'not summarized'}"
                if query_led
                else f"Reading taste: {read_taste_summary or 'not summarized'}"
            ),
            (
                "Each blurb MUST be ONE unique English paragraph (ask-fit + catalog substance). "
                "Use Preferred fit anchors listed under THAT pick with a concrete trait; "
                "if none, skip read-list analogies. Never reuse the same finished read for every pick. "
                "Use *Title* markup, never quoted titles."
            ),
            f"LOCKED book_ids (return exactly this list in this order): {locked_ids}",
            "Explain these picks only:",
            books_text,
        ]
    )
    return "\n".join(parts)


async def explain_recommendations(
    user_msg: str,
    read_titles: list[str],
    locked_books: list[dict[str, Any]],
    store: Store,
    recommend_context: str = "",
    *,
    rec_want: str | None = None,
    rec_avoid: str | None = None,
    read_taste_summary: str = "",
    query_led: bool = False,
    retrieve_query_blob: str = "",
    read_rows: list[dict[str, Any]] | None = None,
) -> tuple[RecommendOut | None, bool]:
    """Explain rerank-locked picks — LLM must not change book_ids."""
    if not locked_books:
        return None, True
    locked_ids = [int(b["id"]) for b in locked_books]
    user_prompt = _build_explain_user_prompt(
        user_msg,
        read_titles,
        locked_books,
        recommend_context,
        rec_want=rec_want,
        rec_avoid=rec_avoid,
        read_taste_summary=read_taste_summary,
        query_led=query_led,
        retrieve_query_blob=retrieve_query_blob,
        read_rows=read_rows,
    )

    def validate_locked(out: RecommendOut) -> RecommendOut:
        if [int(bid) for bid in out.book_ids] != locked_ids:
            raise ValueError(f"book_ids must be locked to {locked_ids}, got {out.book_ids}")
        note_ids = [n.book_id for n in out.book_notes]
        if note_ids != locked_ids:
            raise ValueError(f"book_notes must match locked ids {locked_ids}")
        if not out.intro and not out.reasoning:
            raise ValueError("intro is required")
        if not out.intro:
            out.intro = out.reasoning
        return out

    system = get_recommend_explain_system()
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            raw = await call_ollama(system, user_prompt)
            data = _extract_json(raw)
            parsed = RecommendOut.model_validate(data)
            parsed = validate_locked(parsed)
            await store.validate_book_ids(parsed.book_ids)
            return parsed, False
        except Exception as exc:
            last_error = exc
            user_prompt = (
                f"{user_prompt}\n\nPrevious attempt failed: {last_error}. "
                f"Return valid JSON with book_ids exactly {locked_ids}."
            )
    return None, True


async def explain_recommendations_stream(
    user_msg: str,
    read_titles: list[str],
    locked_books: list[dict[str, Any]],
    recommend_context: str = "",
    *,
    rec_want: str | None = None,
    rec_avoid: str | None = None,
    read_taste_summary: str = "",
    query_led: bool = False,
    retrieve_query_blob: str = "",
    read_rows: list[dict[str, Any]] | None = None,
) -> AsyncIterator[str]:
    """Stream prose explanation for rerank-locked picks."""
    user_prompt = _build_explain_user_prompt(
        user_msg,
        read_titles,
        locked_books,
        recommend_context,
        rec_want=rec_want,
        rec_avoid=rec_avoid,
        read_taste_summary=read_taste_summary,
        query_led=query_led,
        retrieve_query_blob=retrieve_query_blob,
        read_rows=read_rows,
    )
    async for token in stream_ollama_tokens(
        get_recommend_explain_stream_system(),
        user_prompt,
        model=OLLAMA_MODEL,
        json_format=False,
    ):
        yield token


async def recommend_books(
    user_msg: str,
    read_titles: list[str],
    candidate_books: list[dict[str, Any]],
    store: Store,
    recommend_context: str = "",
    *,
    rec_want: str | None = None,
    rec_avoid: str | None = None,
    read_taste_summary: str = "",
    pick_min: int = 2,
    pick_max: int = 3,
    query_led: bool = False,
    retrieve_query_blob: str = "",
    read_rows: list[dict[str, Any]] | None = None,
) -> tuple[RecommendOut | None, bool]:
    prompt_candidates = candidate_books[:10]
    valid_ids = {b["id"] for b in prompt_candidates}
    user_prompt = _build_recommend_user_prompt(
        user_msg,
        read_titles,
        prompt_candidates,
        recommend_context,
        rec_want=rec_want,
        rec_avoid=rec_avoid,
        read_taste_summary=read_taste_summary,
        pick_min=pick_min,
        pick_max=pick_max,
        query_led=query_led,
        retrieve_query_blob=retrieve_query_blob,
        read_rows=read_rows,
    )

    def validate_ids(out: RecommendOut) -> RecommendOut:
        invalid = [bid for bid in out.book_ids if bid not in valid_ids]
        if invalid:
            raise ValueError(f"book_ids not in candidates: {invalid}")
        note_ids = {n.book_id for n in out.book_notes}
        bad_notes = [bid for bid in note_ids if bid not in valid_ids]
        if bad_notes:
            raise ValueError(f"book_notes ids not in candidates: {bad_notes}")
        missing_notes = [bid for bid in out.book_ids if bid not in note_ids]
        if missing_notes:
            raise ValueError(f"book_notes missing for book_ids: {missing_notes}")
        if not out.intro and not out.reasoning:
            raise ValueError("intro is required")
        if not out.intro:
            out.intro = out.reasoning
        return out

    system = get_recommend_system()
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            raw = await call_ollama(system, user_prompt)
            data = _extract_json(raw)
            parsed = RecommendOut.model_validate(data)
            parsed = validate_ids(parsed)
            await store.validate_book_ids(parsed.book_ids)
            return parsed, False
        except Exception as exc:
            last_error = exc
            user_prompt = (
                f"{user_prompt}\n\nPrevious attempt failed: {last_error}. Return valid JSON only."
            )
    return None, True


async def recommend_books_stream(
    user_msg: str,
    read_titles: list[str],
    candidate_books: list[dict[str, Any]],
    recommend_context: str = "",
    *,
    rec_want: str | None = None,
    rec_avoid: str | None = None,
    read_taste_summary: str = "",
    pick_min: int = 2,
    pick_max: int = 3,
    query_led: bool = False,
    retrieve_query_blob: str = "",
    read_rows: list[dict[str, Any]] | None = None,
) -> AsyncIterator[str]:
    """Stream a plain-text recommendation reply (CLI/Telegram perceived latency)."""
    prompt_candidates = candidate_books[:10]
    user_prompt = _build_recommend_user_prompt(
        user_msg,
        read_titles,
        prompt_candidates,
        recommend_context,
        rec_want=rec_want,
        rec_avoid=rec_avoid,
        read_taste_summary=read_taste_summary,
        pick_min=pick_min,
        pick_max=pick_max,
        query_led=query_led,
        retrieve_query_blob=retrieve_query_blob,
        read_rows=read_rows,
    )
    async for token in stream_ollama_tokens(
        get_recommend_stream_system(),
        user_prompt,
        model=OLLAMA_MODEL,
        json_format=False,
    ):
        yield token


async def decompose_rec_query(
    user_msg: str,
    entities: dict[str, Any],
    *,
    taste_summary: str = "",
) -> RecQueryDecomposeOut | None:
    """LLM JSON decompose for M1.6 retrieve_query_blob."""
    from app.catalog_enrichment import CANONICAL_TROPES

    allowed = ", ".join(CANONICAL_TROPES)
    system = get_rec_query_decompose_system(allowed)
    want = (entities.get("rec_want") or "").strip()
    avoid = (entities.get("rec_avoid") or "").strip()
    user_prompt = (
        f"User message: {user_msg}\n"
        f"rec_want: {want or '(none)'}\n"
        f"rec_avoid: {avoid or '(none)'}\n"
        f"Read taste summary: {taste_summary or '(none)'}"
    )
    try:
        raw = await call_ollama(system, user_prompt, temperature=0.1)
        data = _extract_json(raw)
        return RecQueryDecomposeOut.model_validate(data)
    except Exception:
        return None


def _format_backlog_candidate_block(
    candidate: dict[str, Any],
    *,
    read_rows: list[dict[str, Any]] | None = None,
    used_anchor_titles: set[str] | None = None,
) -> str:
    from app.recommend_notes import fit_anchor_titles_for_book

    lines = [
        f"key={candidate['key']} | *{candidate['title']}* by {candidate.get('author') or 'Unknown'}",
    ]
    evidence = candidate.get("evidence_lines") or []
    if evidence:
        for ev in evidence:
            lines.append(f"  - evidence: {ev}")
    else:
        lines.append("  - evidence: (none — user has not left a note)")
    blurb = (candidate.get("catalog_blurb") or "").strip()
    if blurb:
        from app.catalog_pitches import looks_non_english_catalog_text

        if looks_non_english_catalog_text(blurb):
            lines.append(
                "  - catalog: (non-English OL text suppressed — paraphrase from title/author only)"
            )
        else:
            lines.append(f"  - catalog: {blurb[:500]}")
    rank_reasons = candidate.get("rank_reasons") or []
    if rank_reasons:
        lines.append(f"  - rank signals: {'; '.join(rank_reasons[:4])}")
    if read_rows is not None:
        pick = {
            "title": candidate.get("title"),
            "author": candidate.get("author"),
            "description": candidate.get("catalog_blurb") or "",
            "genres": (candidate.get("genres") or ""),
        }
        anchors = fit_anchor_titles_for_book(
            pick, read_rows, used_titles=used_anchor_titles, limit=1
        )
        if anchors:
            if used_anchor_titles is not None:
                used_anchor_titles.update(anchors)
            lines.append(
                "  - preferred fit anchor: "
                + "; ".join(f"*{t}*" for t in anchors)
                + " — cite only with a concrete shared trait for THIS pick"
            )
        else:
            lines.append(
                "  - preferred fit anchor: (none — do NOT force a read-list analogy)"
            )
    return "\n".join(lines)


def _build_backlog_user_prompt(
    user_msg: str,
    candidates: list[dict[str, Any]],
    read_memory: list[dict[str, Any]],
    *,
    pick_min: int = 1,
    pick_max: int = 3,
    reader_state: dict[str, Any] | None = None,
) -> str:
    used_anchors: set[str] = set()
    candidate_text = "\n\n".join(
        _format_backlog_candidate_block(
            c, read_rows=read_memory, used_anchor_titles=used_anchors
        )
        for c in candidates
    )
    read_lines: list[str] = []
    for row in read_memory[:10]:
        title = row.get("title") or "Unknown"
        author = row.get("author") or "Unknown"
        note = (row.get("read_note") or "").strip()
        rating = row.get("rating")
        extra = f" — note: {note}" if note else ""
        if rating:
            extra += f" (rating={rating})"
        read_lines.append(f"- *{title}* by {author}{extra}")
    read_block = "\n".join(read_lines) if read_lines else "(none logged yet)"
    want_total = (reader_state or {}).get("want_count") or len(candidates)
    state_lines: list[str] = []
    if reader_state:
        traj = reader_state.get("trajectory") or {}
        persona = reader_state.get("persona") or {}
        state_lines.append("READER STATE (use for framing; do not invent mood beyond this):")
        state_lines.extend(persona.get("summary_lines") or [])
        if traj.get("palate_cleanser_suggested"):
            state_lines.append(
                "Recent heavy finish — reader may prefer shorter/lighter TBR picks "
                f"(last finish ~{traj.get('last_finish_pages')} pp)."
            )
        in_prog = (reader_state.get("currently_reading") or []) or traj.get(
            "in_progress_titles"
        )
        if in_prog:
            titles = (
                [r.get("title") for r in reader_state.get("currently_reading") or []]
                if isinstance(in_prog, list) and in_prog and isinstance(in_prog[0], dict)
                else list(traj.get("in_progress_titles") or [])
            )
            if titles:
                state_lines.append(
                    "Currently reading (excluded from picks): "
                    + ", ".join(f"*{t}*" for t in titles[:4])
                )
        if traj.get("in_progress_heavy_doorstop"):
            state_lines.append(
                "In progress: a long doorstop — avoid pushing another massive TBR "
                "unless the user asks for epic length."
            )
    state_block = ("\n".join(state_lines) + "\n\n") if state_lines else ""
    from app.telegram_routes import is_what_next_pinned_message

    pinned_note = ""
    if is_what_next_pinned_message(user_msg):
        pinned_note = (
            "PINNED What next?: intro must stay neutral — cite backlog size / notes / "
            "reader state only; do NOT invent today's mood.\n"
        )
    return "\n".join(
        [
            f"User message (today's criteria): {user_msg}",
            pinned_note,
            f"Pick between {pick_min} and {pick_max} books from BACKLOG ONLY.",
            f"pick_keys MUST be chosen ONLY from the candidate keys below (pre-ranked pool).",
            f"Backlog size: {want_total} saved titles; showing top-ranked {len(candidates)}.",
            "",
            state_block,
            "BACKLOG CANDIDATES (pre-ranked for fit):",
            candidate_text,
            "",
            "RECENT READS (contrast only — do not recommend these as new picks):",
            read_block,
        ]
    )


async def recommend_backlog_books(
    user_msg: str,
    candidates: list[dict[str, Any]],
    read_memory: list[dict[str, Any]],
    *,
    pick_min: int = 1,
    pick_max: int = 5,
    reader_state: dict[str, Any] | None = None,
) -> tuple[BacklogRecommendOut | None, bool]:
    if not candidates:
        return None, True
    valid_keys = {c["key"] for c in candidates}
    user_prompt = _build_backlog_user_prompt(
        user_msg,
        candidates,
        read_memory,
        pick_min=pick_min,
        pick_max=pick_max,
        reader_state=reader_state,
    )

    def validate_keys(out: BacklogRecommendOut) -> BacklogRecommendOut:
        if len(out.pick_keys) < pick_min:
            raise ValueError(f"need at least {pick_min} picks")
        if len(out.pick_keys) > pick_max:
            raise ValueError(f"at most {pick_max} picks")
        from app.backlog_postprocess import align_pick_notes_to_keys, constrain_backlog_pick_keys

        out.pick_keys = constrain_backlog_pick_keys(
            out.pick_keys, candidates, pick_min=pick_min, pick_max=pick_max
        )
        out = align_pick_notes_to_keys(out)
        bad = [k for k in out.pick_keys if k not in valid_keys]
        if bad:
            raise ValueError(f"invalid pick_keys after constrain: {bad}")
        if not out.intro:
            raise ValueError("intro is required")
        if not out.follow_up:
            raise ValueError("follow_up is required")
        from app.recommend_notes import normalize_title_markup

        for note in out.pick_notes:
            note.blurb = normalize_title_markup(note.blurb)
        from app.backlog_postprocess import postprocess_backlog_recommend_out

        want_total = (reader_state or {}).get("want_count") or len(candidates)
        return postprocess_backlog_recommend_out(
            out,
            candidates,
            read_memory,
            user_msg=user_msg,
            reader_state=reader_state,
            backlog_size=want_total,
            pick_min=pick_min,
            pick_max=pick_max,
        )

    system = get_backlog_recommend_system()
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            raw = await call_ollama(system, user_prompt)
            data = _extract_json(raw)
            parsed = BacklogRecommendOut.model_validate(data)
            parsed = validate_keys(parsed)
            return parsed, False
        except Exception as exc:
            last_error = exc
            user_prompt = (
                f"{user_prompt}\n\nPrevious attempt failed: {last_error}. Return valid JSON only."
            )
    return None, True


async def recommend_backlog_books_stream(
    user_msg: str,
    candidates: list[dict[str, Any]],
    read_memory: list[dict[str, Any]],
    *,
    pick_min: int = 1,
    pick_max: int = 3,
    reader_state: dict[str, Any] | None = None,
) -> AsyncIterator[str]:
    user_prompt = _build_backlog_user_prompt(
        user_msg,
        candidates,
        read_memory,
        pick_min=pick_min,
        pick_max=pick_max,
        reader_state=reader_state,
    )
    async for token in stream_ollama_tokens(
        get_backlog_recommend_stream_system(),
        user_prompt,
        model=OLLAMA_MODEL,
        json_format=False,
    ):
        yield token


def build_backlog_fallback_out(
    candidates: list[dict[str, Any]],
    *,
    pick_max: int = 3,
    backlog_size: int | None = None,
) -> BacklogRecommendOut:
    from app.formatting import default_backlog_recommendation_intro

    picks = candidates[: min(pick_max, len(candidates))]
    notes: list[BacklogPickNote] = []
    for candidate in picks:
        if candidate.get("evidence_lines"):
            evidence = candidate["evidence_lines"][0]
        else:
            evidence = "You haven't left a note on this one yet."
        about = (candidate.get("catalog_blurb") or "").strip()
        from app.catalog_pitches import looks_non_english_catalog_text

        if not about or looks_non_english_catalog_text(about):
            about = "Saved on your want list."
        elif len(about) > 240:
            about = about[:240] + "…"
        blurb = f"{evidence} {about}"
        notes.append(BacklogPickNote(candidate_key=candidate["key"], blurb=blurb))
    intro = default_backlog_recommendation_intro(
        len(picks),
        backlog_size=backlog_size if backlog_size is not None else len(candidates),
    )
    from app.backlog_postprocess import default_backlog_follow_up

    return BacklogRecommendOut(
        intro=intro,
        pick_keys=[c["key"] for c in picks],
        pick_notes=notes,
        follow_up=default_backlog_follow_up(len(picks)),
    )
