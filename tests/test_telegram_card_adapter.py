"""Telegram card adapter — book-id-bound discuss (skip NL / last_rec)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.book_card_actions import like_utterance, thought_utterance, why_utterance


@pytest.mark.asyncio
async def test_will_like_adapter_uses_row_book_not_last_rec(test_store):
    """Solitaire Want card must discuss Solitaire even if Anathem is last_rec #1."""
    phone = "+15559999501"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(
        phone,
        "The Solitaire Mystery",
        "Jostein Gaarder",
        want_note="Loved Sophie's World",
    )
    want = await test_store.get_want_list(phone)
    row = next(r for r in want if "Solitaire" in (r.get("title") or ""))

    captured: dict = {}

    async def fake_stream(user_msg, conversation_context, books, **kwargs):
        captured["user_msg"] = user_msg
        captured["conversation_context"] = conversation_context
        captured["books"] = books
        captured["discuss_intent"] = kwargs.get("discuss_intent")
        captured["discuss_submode"] = kwargs.get("discuss_submode")
        yield "You'll like Solitaire for the philosophical puzzle energy."

    with (
        patch(
            "app.llm.discuss_recommendations_stream",
            side_effect=fake_stream,
        ),
        patch(
            "app.discuss_utils.resolve_discuss_books",
            new_callable=AsyncMock,
        ) as mock_resolve,
        patch("app.graph.run_agent", new_callable=AsyncMock) as mock_agent,
    ):
        from app.telegram_card_adapter import run_telegram_card_discuss

        reply, _kb = await run_telegram_card_discuss(
            test_store, phone, row, "will_like"
        )

    mock_resolve.assert_not_called()
    mock_agent.assert_not_called()
    assert "Solitaire" in reply
    assert "Anathem" not in reply
    assert len(captured["books"]) == 1
    assert "Solitaire Mystery" in captured["books"][0]["title"]
    assert captured["discuss_intent"] == "justify_prior"
    assert captured["discuss_submode"] is None
    assert captured["conversation_context"] == ""
    assert like_utterance("The Solitaire Mystery") == captured["user_msg"]


@pytest.mark.asyncio
async def test_memory_adapter_skips_agent_and_attaches_receipts(test_store):
    phone = "+15559999502"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(
        phone,
        "Hyperion",
        "Dan Simmons",
        want_note="Epic sci-fi",
    )
    want = await test_store.get_want_list(phone)
    row = want[0]

    async def fake_stream(*_a, **_kw):
        yield "You saved Hyperion for the epic worldbuilding."

    with (
        patch(
            "app.llm.discuss_recommendations_stream",
            side_effect=fake_stream,
        ),
        patch(
            "app.book_card_actions.load_memory_receipts_markdown",
            new_callable=AsyncMock,
            return_value="\n\n— Receipts —\n• 2024-01-01 saved",
        ),
        patch("app.graph.run_agent", new_callable=AsyncMock) as mock_agent,
        patch(
            "app.discuss_utils.resolve_discuss_books",
            new_callable=AsyncMock,
        ) as mock_resolve,
    ):
        from app.telegram_card_adapter import run_telegram_card_discuss

        reply, _kb = await run_telegram_card_discuss(test_store, phone, row, "memory")

    mock_agent.assert_not_called()
    mock_resolve.assert_not_called()
    assert "Hyperion" in reply
    assert "Receipts" in reply
    assert why_utterance("Hyperion")  # sanity: utterance helper still exists


@pytest.mark.asyncio
async def test_what_i_thought_adapter_uses_finished_row(test_store):
    phone = "+15559999503"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_read(
        phone,
        "The Martian",
        "Andy Weir",
        read_note="Loved the problem-solving",
    )
    read = await test_store.get_read_list(phone)
    row = read[0]

    captured: dict = {}

    async def fake_stream(user_msg, conversation_context, books, **kwargs):
        captured["books"] = books
        captured["discuss_intent"] = kwargs.get("discuss_intent")
        captured["discuss_submode"] = kwargs.get("discuss_submode")
        captured["user_msg"] = user_msg
        yield "You thought The Martian was a blast of hard-SF problem solving."

    with (
        patch(
            "app.llm.discuss_recommendations_stream",
            side_effect=fake_stream,
        ),
        patch("app.graph.run_agent", new_callable=AsyncMock) as mock_agent,
    ):
        from app.telegram_card_adapter import run_telegram_card_discuss

        reply, _kb = await run_telegram_card_discuss(
            test_store, phone, row, "what_i_thought"
        )

    mock_agent.assert_not_called()
    assert "Martian" in reply
    assert len(captured["books"]) == 1
    assert "Martian" in captured["books"][0]["title"]
    assert captured["discuss_intent"] == "memory_query"
    assert captured["discuss_submode"] == "what_i_thought"
    assert captured["user_msg"] == thought_utterance("The Martian")


@pytest.mark.asyncio
async def test_like_callback_routes_to_adapter_not_agent(test_store):
    """Want-card `like` must call the book-id adapter, never run_agent."""
    phone = "+15559999504"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_want(
        phone,
        "The Solitaire Mystery",
        "Jostein Gaarder",
        want_note="note",
    )
    want = await test_store.get_want_list(phone)
    row = want[0]
    # Custom wants may have no catalog id; callback routing still uses the row.
    book_id = int(row["id"]) if row.get("id") is not None else 109667

    from app.book_card import BookCardRef

    ref = BookCardRef(kind="id", book_id=book_id)
    callback = {
        "id": "cb1",
        "from": {"id": 42},
        "message": {"chat": {"id": 42}, "message_id": 9},
        "data": f"bc:like:i{book_id}",
    }

    with (
        patch(
            "app.telegram_handlers._book_card_callback_context",
            new_callable=AsyncMock,
            return_value=(42, phone, test_store, row, callback["message"]),
        ),
        patch(
            "app.telegram_handlers.answer_callback_query",
            new_callable=AsyncMock,
        ),
        patch(
            "app.moment_nav.clear_pending_capture",
            new_callable=AsyncMock,
        ),
        patch(
            "app.telegram_handlers._deliver_card_discuss_reply",
            new_callable=AsyncMock,
        ) as mock_deliver,
        patch(
            "app.telegram_handlers._deliver_agent_reply",
            new_callable=AsyncMock,
        ) as mock_agent_reply,
    ):
        from app.telegram_handlers import _handle_book_card_action_callback

        await _handle_book_card_action_callback(callback, "like", ref)

    mock_deliver.assert_awaited_once()
    args = mock_deliver.await_args.args
    assert args[0] == 42
    assert args[3] == row
    assert args[4] == "will_like"
    mock_agent_reply.assert_not_called()


@pytest.mark.asyncio
async def test_like_on_read_routes_to_what_i_thought(test_store):
    phone = "+15559999505"
    await test_store.get_or_create_user(phone)
    await test_store.add_custom_read(
        phone,
        "The Martian",
        "Andy Weir",
        read_note="great",
    )
    read = await test_store.get_read_list(phone)
    row = read[0]
    book_id = int(row["id"])

    from app.book_card import BookCardRef

    ref = BookCardRef(kind="id", book_id=book_id)
    callback = {
        "id": "cb2",
        "from": {"id": 43},
        "message": {"chat": {"id": 43}, "message_id": 10},
        "data": f"bc:like:i{book_id}",
    }

    with (
        patch(
            "app.telegram_handlers._book_card_callback_context",
            new_callable=AsyncMock,
            return_value=(43, phone, test_store, row, callback["message"]),
        ),
        patch(
            "app.telegram_handlers.answer_callback_query",
            new_callable=AsyncMock,
        ),
        patch(
            "app.moment_nav.clear_pending_capture",
            new_callable=AsyncMock,
        ),
        patch(
            "app.telegram_handlers._deliver_card_discuss_reply",
            new_callable=AsyncMock,
        ) as mock_deliver,
        patch(
            "app.telegram_handlers._deliver_agent_reply",
            new_callable=AsyncMock,
        ) as mock_agent_reply,
    ):
        from app.telegram_handlers import _handle_book_card_action_callback

        await _handle_book_card_action_callback(callback, "like", ref)

    mock_deliver.assert_awaited_once()
    assert mock_deliver.await_args.args[4] == "what_i_thought"
    mock_agent_reply.assert_not_called()
