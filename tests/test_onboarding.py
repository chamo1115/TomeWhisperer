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
    for keyword in ("Import", "Recommend", "Discuss", "Find", "Whisper"):
        assert keyword in text
    assert "TomeWhisperer" in text
    assert "whisper second to a friend" in text
    assert "child" not in text.lower()


def test_returning_welcome_is_short_ack():
    text = render_welcome("returning")
    assert "Welcome back" in text
    assert "Import" not in text


def test_whisper_variant_mentions_sender_and_title():
    text = render_welcome("whisper", sender_name="Benny", book_title="Dune")
    assert "Benny" in text
    assert "Dune" in text
    assert "whispered" in text.lower()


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
    assert "Added 5 book(s) to your read list." in text
    assert "2 weren't in my catalog" in text
    assert "Saved personal notes on 3 books." in text


def test_format_import_confirmation_want_list():
    text = format_import_confirmation(count=4, list_type="want")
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
