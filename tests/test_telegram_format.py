"""Tests for Telegram HTML conversion of find_book replies."""

from app.telegram_format import (
    looks_like_find_book_reply,
    plain_find_book_to_html,
    telegram_parse_mode_for_reply,
)


def test_looks_like_find_book_reply():
    assert looks_like_find_book_reply("Here's where to look for Dune:\n\n• Libby: https://x")
    assert not looks_like_find_book_reply("Here are three picks.")


def test_plain_to_html_makes_links():
    text = (
        "Here's where to look for Dune:\n\n"
        "• Libby: https://libbyapp.com/search?q=dune\n"
    )
    html = plain_find_book_to_html(text)
    assert '<a href="https://libbyapp.com/search?q=dune">Libby</a>' in html
    assert "• Libby:" not in html or "<a href" in html


def test_parse_mode_for_find_book_only():
    text = "Here's where to look for X:\n\n• Libby: https://libbyapp.com\n"
    assert telegram_parse_mode_for_reply(text) == "HTML"
    assert telegram_parse_mode_for_reply("plain help text") is None
