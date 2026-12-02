"""M1.74 Phase 3 — persistent jobs keyboard + two-step Add books hub."""

from __future__ import annotations

import pytest

from app.moment_nav import (
    BTN_ADD_BOOKS,
    BTN_MY_BOOKS,
    BTN_WHAT_NEXT,
    add_books_destination_keyboard,
    add_books_hub_message,
    add_books_method_keyboard,
    add_books_method_message,
    attach_main_keyboard_if_needed,
    capture_prompt,
    is_main_nav_button,
    main_jobs_keyboard,
    parse_add_books_callback,
    paste_capture_to_agent_message,
    title_capture_to_agent_message,
    what_next_agent_message,
)


def test_nav_button_detection():
    assert is_main_nav_button("What next?")
    assert is_main_nav_button("My books")
    assert is_main_nav_button("Add books")
    assert is_main_nav_button("/whatnext")
    assert is_main_nav_button("/mybooks@TomeWhispererBot")
    assert is_main_nav_button("/addbooks")
    assert not is_main_nav_button("show Anathem")
    assert not is_main_nav_button("add Dune")


def test_main_jobs_keyboard_has_three_buttons():
    kb = main_jobs_keyboard()
    labels = [btn["text"] for row in kb["keyboard"] for btn in row]
    assert labels == [BTN_WHAT_NEXT, BTN_MY_BOOKS, BTN_ADD_BOOKS]
    assert kb.get("resize_keyboard") is True
    assert kb.get("is_persistent") is True
    assert kb.get("one_time_keyboard") is False


def test_jobs_bot_commands_cover_three_jobs():
    from app.moment_nav import jobs_bot_commands

    cmds = {c["command"] for c in jobs_bot_commands()}
    assert cmds == {"whatnext", "mybooks", "addbooks", "whispers"}


def test_add_books_step1_destination_keyboard():
    assert "where should they go" in add_books_hub_message().lower()
    kb = add_books_destination_keyboard()
    data = [btn["callback_data"] for row in kb["inline_keyboard"] for btn in row]
    assert data == ["ab:dest:want", "ab:dest:read"]
    assert parse_add_books_callback("ab:dest:want") == "dest:want"
    assert parse_add_books_callback("ab:method:title") == "method:title"
    assert parse_add_books_callback("bc:open:i1") is None


def test_add_books_step2_method_keyboard():
    assert "Want (TBR)" in add_books_method_message("want")
    assert "Already Read" in add_books_method_message("read")
    kb = add_books_method_keyboard("want")
    # One row: Photo | Title & Author | Paste list
    assert len(kb["inline_keyboard"]) == 1
    labels = [btn["text"] for btn in kb["inline_keyboard"][0]]
    assert labels == ["Photo", "Title & Author", "Paste list"]
    data = [btn["callback_data"] for btn in kb["inline_keyboard"][0]]
    assert data == ["ab:method:photo", "ab:method:title", "ab:method:paste"]


def test_title_capture_routes_by_destination():
    assert title_capture_to_agent_message(
        "The Martian by Andy Weir", destination="want"
    ) == ("add The Martian by Andy Weir")
    assert title_capture_to_agent_message(
        "The Martian by Andy Weir", destination="read"
    ) == ("I finished The Martian by Andy Weir")
    assert title_capture_to_agent_message("add Dune", destination="want") == "add Dune"


def test_paste_capture_prefixes_section():
    from app.moment_nav import looks_like_non_book_capture_text

    want = paste_capture_to_agent_message("Dune\nCirce", destination="want")
    assert want.startswith("Want to read:")
    read = paste_capture_to_agent_message("Dune\nCirce", destination="read")
    assert read.startswith("Have read:")
    # Don't double-prefix when header already present
    assert paste_capture_to_agent_message(
        "Want list:\nDune", destination="want"
    ).startswith("Want list:")
    assert paste_capture_to_agent_message(
        "Have read:\nDune", destination="read"
    ).startswith("Have read:")
    # "previous read" in a justify sentence is NOT a section header.
    justify = 'Given my previous read books, why do you think I\'ll like "Anathem"?'
    assert paste_capture_to_agent_message(justify, destination="read").startswith(
        "Have read:"
    )
    assert looks_like_non_book_capture_text(justify)
    assert looks_like_non_book_capture_text("I'm in between Anathem")
    assert looks_like_non_book_capture_text("Im in between Anathem")
    assert not looks_like_non_book_capture_text("Project Hail Mary")


def test_capture_prompts_mention_destination():
    assert "want list" in capture_prompt("title", "want").lower()
    assert "read list" in capture_prompt("title", "read").lower()
    assert "want list" in capture_prompt("photo", "want").lower()


def test_what_next_routes_to_decide_utterance():
    assert "read next" in what_next_agent_message().lower()


def test_attach_keyboard_preserves_whisper_reply_kb():
    whisper_kb = {"keyboard": [[{"text": "Choose friend"}]], "resize_keyboard": True}
    assert attach_main_keyboard_if_needed(whisper_kb) is whisper_kb
    assert attach_main_keyboard_if_needed(None)["keyboard"][0][0]["text"] == BTN_WHAT_NEXT
    inline = {"inline_keyboard": [[{"text": "x", "callback_data": "y"}]]}
    # Inline-only must not replace the jobs bar on text replies.
    assert attach_main_keyboard_if_needed(inline)["keyboard"][0][0]["text"] == BTN_WHAT_NEXT
    assert "remove_keyboard" not in attach_main_keyboard_if_needed({"remove_keyboard": True})


@pytest.mark.asyncio
async def test_pending_capture_destination_and_mode(test_store):
    from app.moment_nav import (
        clear_pending_capture,
        get_pending_capture,
        set_pending_capture,
    )

    phone = "tg:phase3"
    await test_store.get_or_create_user(phone)
    assert await get_pending_capture(test_store, phone) is None
    await set_pending_capture(test_store, phone, destination="read", mode=None)
    pending = await get_pending_capture(test_store, phone)
    assert pending == {"destination": "read", "mode": None}
    await set_pending_capture(test_store, phone, mode="title")
    pending = await get_pending_capture(test_store, phone)
    assert pending == {"destination": "read", "mode": "title"}
    await clear_pending_capture(test_store, phone)
    assert await get_pending_capture(test_store, phone) is None
