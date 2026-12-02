"""Tests for M1.68 onboarding welcome module (Phase 1)."""

import pytest

from app.onboarding import (
    MAX_IMPORT_TITLES,
    ONBOARDING_WELCOME_SENT_KEY,
    format_import_confirmation,
    is_new_user,
    looks_like_greeting,
    mark_welcome_sent,
    render_welcome,
    welcome_was_sent,
)

pytestmark = pytest.mark.usefixtures("bind_stores")


def test_default_welcome_lists_all_capabilities():
    text = render_welcome("default")
    for keyword in ("Import", "Decide", "Discuss", "Find", "Whisper", "Remember"):
        assert keyword in text
    assert "TomeWhisperer" in text
    assert "reading memory" in text
    assert "whisper second to a friend" in text
    assert "Recommend" not in text
    assert "child" not in text.lower()


def test_default_welcome_includes_memory_query_examples():
    """M1.73.5 — signature Why / Who / What-I-thought asks in welcome try-list."""
    text = render_welcome("default")
    assert "why did I save [title]?" in text
    assert "who recommended [title]?" in text
    assert "what did I think about [title]?" in text
    assert "Remember" in text


def test_default_welcome_mentions_photo_ingest():
    text = render_welcome("default").lower()
    assert "photo" in text or "screenshot" in text


def test_returning_welcome_mentions_memory_asks():
    text = render_welcome("returning").lower()
    assert "why did i save" in text
    assert "who recommended" in text


def test_import_follow_up_includes_memory_asks():
    from app.onboarding import import_confirmation_follow_up

    text = import_confirmation_follow_up()
    assert "why did I save [title]?" in text
    assert "who recommended [title]?" in text
    assert "what did I think about [title]?" in text


def test_help_text_includes_memory_query_section():
    from app.action_runner import HELP_TEXT

    assert "Ask your memory" in HELP_TEXT
    assert "why did I save [title]?" in HELP_TEXT
    assert "who recommended [title]?" in HELP_TEXT
    assert "what did I think about [title]?" in HELP_TEXT
    assert "photo" in HELP_TEXT.lower() or "screenshot" in HELP_TEXT.lower()


def test_default_welcome_memory_first_framing():
    text = render_welcome("default")
    assert "anything messy" in text
    assert "backlog" in text
    assert "I loved Project Hail Mary because the humor" in text


def test_returning_welcome_is_short_ack():
    text = render_welcome("returning")
    assert "Welcome back" in text
    assert "Import" not in text
    assert "help" in text.lower()


def test_whisper_variant_mentions_sender_and_title():
    text = render_welcome("whisper", sender_name="Benny", book_title="Dune")
    assert "Benny" in text
    assert "Dune" in text
    assert "whispered" in text.lower()
    assert "reading memory" in text


def test_whisper_variant_includes_author_and_sender_note():
    text = render_welcome(
        "whisper",
        sender_name="Benny",
        book_title="Dune",
        book_author="Frank Herbert",
        sender_note="the worldbuilding is incredible",
    )
    assert "*Benny* whispered *Dune* by *Frank Herbert* to you." in text
    assert "*Benny* thinks you'll like it because the worldbuilding is incredible." in text
    assert text.count("\n\n") >= 2


def test_whisper_variant_omits_author_and_note_when_empty():
    text = render_welcome("whisper", sender_name="Benny", book_title="Dune")
    assert " by *" not in text
    assert "thinks you'll like it because" not in text


def test_whisper_variant_snapshot():
    """M1.68 Phase 8 — stable whisper welcome for M1.696 recipient flow."""
    text = render_welcome("whisper", sender_name="Alex", book_title="Hyperion")
    assert text == (
        "Hi — I'm **TomeWhisperer**. *Alex* whispered *Hyperion* to you.\n\n"
        "Discuss it, find where to get it, or ask for something similar. "
        "Paste books you've read anytime — I'll build your reading memory "
        "and help you decide what to read next."
    )


def test_whisper_variant_defaults_when_empty():
    text = render_welcome("whisper")
    assert "A friend" in text
    assert "this book" in text


def test_after_import_delegates_to_confirmation():
    text = render_welcome(
        "after_import",
        count=5,
        list_type="read",
        notes_count=3,
        custom_count=2,
    )
    assert "Added 5 book(s) to Reading Memory (read list)." in text
    assert "2 weren't in my catalog" in text
    assert "Saved personal notes on 3 books." in text
    assert "What would you like to do next?" in text


def test_format_import_confirmation_single_newlines_within_list_block():
    text = format_import_confirmation(count=3, list_type="read", notes_count=2)
    assert (
        "Added 3 book(s) to Reading Memory (read list).\n"
        "Saved personal notes on 2 books.\n\n"
        "You can paste want or read lists anytime.\n\n"
        "**What would you like to do next?**"
    ) in text
    assert "read list).\n\nSaved" not in text


def test_format_import_confirmation_inline_skipped_titles():
    text = format_import_confirmation(
        count=9,
        list_type="read",
        parsed_count=10,
        skipped_count=1,
        skipped_titles=["Deep Learning"],
        custom_count=7,
        custom_titles=["Animal Farm", "Fahrenheit 451"],
        notes_count=4,
        include_follow_up=False,
    )
    assert "Parsed 10 titles — added 9 to Reading Memory (read list)." in text
    assert "1 title already on your read list (skipped: *Deep Learning*)." in text
    assert "7 weren't in my catalog but I saved them anyway:" in text
    assert "Saved personal notes on 4 books." in text
    assert "Skipped:" not in text


def test_format_import_confirmation_combined_read_and_want_blocks():
    read_block = format_import_confirmation(
        count=3,
        list_type="read",
        notes_count=2,
        include_follow_up=False,
    )
    want_block = format_import_confirmation(
        count=2,
        list_type="want",
        custom_count=2,
        custom_titles=["Hyperion", "Foundation"],
        include_follow_up=False,
    )
    combined = f"{read_block}\n\n{want_block}\n\n**What would you like to do next?**"
    assert read_block == (
        "Added 3 book(s) to Reading Memory (read list).\n"
        "Saved personal notes on 2 books."
    )
    assert want_block == (
        "Added 2 book(s) to Reading Memory (want list).\n"
        "2 weren't in my catalog but I saved them anyway: *Hyperion*, *Foundation*."
    )
    assert combined.count("\n\n") == 2
    assert combined.index("read list") < combined.index("want list")


def test_format_import_confirmation_nudge_after_success():
    text = format_import_confirmation(count=2, list_type="read")
    assert "What would you like to do next?" in text


def test_format_import_confirmation_no_nudge_when_zero_added():
    text = format_import_confirmation(
        count=0, skipped_count=2, parsed_count=2, include_follow_up=False
    )
    assert "What would you like to do next?" not in text
    assert "nothing new added" in text


def test_format_import_confirmation_already_saved_still_shows_menu():
    text = format_import_confirmation(count=0, skipped_count=2, parsed_count=2)
    assert "nothing new added" in text
    assert "What would you like to do next?" in text


def test_format_import_confirmation_note_only_leads_with_notes():
    text = format_import_confirmation(
        count=0,
        skipped_count=2,
        parsed_count=2,
        notes_count=2,
        skipped_titles=["The Martian", "Atomic Habits"],
        list_type="want",
    )
    assert "only saved personal notes on 2 books" in text
    assert "nothing new added" not in text
    assert "What would you like to do next?" in text
    assert "You can paste want or read lists anytime." in text


def test_format_import_confirmation_want_list():
    text = format_import_confirmation(count=4, list_type="want")
    assert "Reading Memory" in text
    assert "want list" in text


def test_format_import_confirmation_truncated():
    text = format_import_confirmation(count=50, truncated=True)
    assert str(MAX_IMPORT_TITLES) in text
    assert "paste again" in text


def test_format_import_confirmation_names_custom_titles():
    text = format_import_confirmation(
        count=2,
        custom_count=1,
        custom_titles=["Neuromancer"],
    )
    assert "Neuromancer" in text
    assert "weren't in my catalog" in text


@pytest.mark.parametrize(
    "msg,expected",
    [
        ("hi", True),
        ("Hello!", True),
        ("/start", True),
        ("/start@TomeWhispererBot", True),
        ("", True),
        ("I finished Dune", False),
        ("help me find The Martian", False),
    ],
)
def test_looks_like_greeting(msg, expected):
    assert looks_like_greeting(msg) is expected


@pytest.mark.asyncio
async def test_is_new_user_empty_profile(test_store):
    phone = "+15559999100"
    assert await is_new_user(test_store, phone) is True


@pytest.mark.asyncio
async def test_is_new_user_false_after_read(test_store):
    phone = "+15559999101"
    await test_store.add_to_read_list(phone, 1)
    assert await is_new_user(test_store, phone) is False


@pytest.mark.asyncio
async def test_is_new_user_false_after_interaction(test_store):
    phone = "+15559999102"
    await test_store.log_interaction(
        phone,
        user_msg="hi",
        intent="help",
        bot_msg="help text",
    )
    assert await is_new_user(test_store, phone) is False


@pytest.mark.asyncio
async def test_mark_welcome_sent_sets_profile_flag(test_store):
    phone = "+15559999103"
    assert await welcome_was_sent(test_store, phone) is False
    await mark_welcome_sent(test_store, phone)
    assert await welcome_was_sent(test_store, phone) is True
    user = await test_store.get_or_create_user(phone)
    assert ONBOARDING_WELCOME_SENT_KEY in user["profile_json"]
