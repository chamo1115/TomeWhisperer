"""Tests for list intent helpers."""

from app.list_utils import looks_like_list_request, resolve_list_target


def test_want_to_read_books_resolves_want_not_both():
    assert resolve_list_target("List my want to read books", {}) == "want"


def test_read_list_still_resolves_read():
    assert resolve_list_target("list my read books", {}) == "read"


def test_list_my_want_list_is_list_not_backlog_rec():
    assert looks_like_list_request("list my want list")
    from app.intent_utils import looks_like_rec_request
    from app.memory_retrieve import looks_like_backlog_rec_request

    assert not looks_like_rec_request("list my want list")
    assert not looks_like_backlog_rec_request("list my want list")


def test_pick_from_want_list_is_not_list_display():
    assert not looks_like_list_request("pick something from my want list")


def test_recommend_my_next_read_is_not_list():
    assert not looks_like_list_request("Please recommend my next read.")
    assert not looks_like_list_request("recommend my next read")


def test_next_read_books_pagination_still_list():
    assert looks_like_list_request("next read books")
    assert looks_like_list_request("more read list")


def test_add_dune_to_read_list_is_not_list_display():
    assert not looks_like_list_request("please add Dune to my read list")
    assert not looks_like_list_request("add The Martian to my read list")


def test_whisper_from_read_list_is_not_list_display():
    assert not looks_like_list_request("whisper number 2 from my read list")
    assert not looks_like_list_request("whisper #3 from my want list to a friend")


def test_list_my_tbrs_is_want_list():
    assert looks_like_list_request("List my TBRs")
    assert looks_like_list_request("list my TBR")
    assert looks_like_list_request("show my tbr")
    assert resolve_list_target("List my TBRs", {}) == "want"
    assert resolve_list_target("list my unread books", {}) == "want"
    assert looks_like_list_request("list my unread books")


def test_list_my_tbr_is_not_help_or_rec():
    from app.intent_utils import looks_like_rec_request
    from app.onboarding import looks_like_greeting

    msg = "List my TBRs"
    assert looks_like_list_request(msg)
    assert not looks_like_rec_request(msg)
    assert not looks_like_greeting(msg)