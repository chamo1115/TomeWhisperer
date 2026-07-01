"""Tests for find_book routing and title resolution."""

import pytest

from app.actions import infer_actions_from_message, normalize_actions
from app.find_book_utils import (
    extract_find_book_title,
    looks_like_find_book_request,
    parse_find_book_ordinal,
)


def test_normalize_find_book_action():
    assert normalize_actions(["find"]) == ["find_book"]
    assert normalize_actions(["get_links"]) == ["find_book"]


def test_infer_find_book_short_form():
    actions = infer_actions_from_message("find book Dune")
    assert actions == ["find_book"]


def test_pride_and_prejudice_strips_trailing_instruction():
    assert (
        extract_find_book_title(
            "help me find Pride and Prejudice — also need the audiobook links"
        )
        == "Pride and Prejudice"
    )


def test_find_the_named_book_strips_suffix():
    assert (
        extract_find_book_title("find the Futuristic Violence and Fancy Suits book")
        == "Futuristic Violence and Fancy Suits"
    )


def test_find_this_book_is_pronoun_not_title():
    assert extract_find_book_title("find this book. Where can") is None


def test_extract_where_can_i_find():
    assert extract_find_book_title("Where can I find Demon Copperhead?") == "Demon Copperhead"
    assert extract_find_book_title("where do I find The Martian") == "The Martian"


def test_infer_where_can_i_find():
    actions = infer_actions_from_message("Where can I find Demon Copperhead?")
    assert actions == ["find_book"]


def test_infer_find_book_ordinal():
    actions = infer_actions_from_message("where can I get #2?")
    assert actions == ["find_book"]


def test_does_not_steal_recommend():
    actions = infer_actions_from_message("recommend something like Dune")
    assert "find_book" not in actions
    assert "recommend" in actions


def test_extract_title():
    assert extract_find_book_title("help me find The Martian") == "The Martian"
    assert extract_find_book_title("where can I get Dune") == "Dune"
    assert extract_find_book_title("where can I find it") is None


def test_pronoun_not_extracted_as_title():
    from app.find_book_utils import (
        is_vague_book_reference,
        looks_like_context_book_reference,
        normalize_find_book_message,
    )

    assert is_vague_book_reference("it")
    assert looks_like_context_book_reference("Where can I find it?")
    assert normalize_find_book_message("Can you help me find it? Where can I buy it?") == (
        "Can you help me find it?"
    )
    assert extract_find_book_title("Can you help me find it? Where can I buy it?") is None


def test_parse_ordinal():
    assert parse_find_book_ordinal("links for #2") == 2
    assert parse_find_book_ordinal("where can I get the second one") == 2
    assert parse_find_book_ordinal("help me find number 2") == 2
    assert parse_find_book_ordinal("help me find number two") == 2
    assert parse_find_book_ordinal("where can I get no. 3") == 3


def test_looks_like_find_book():
    assert looks_like_find_book_request("help me find The Martian")
    assert looks_like_find_book_request("where can I get #1")
    assert not looks_like_find_book_request("recommend sci-fi")


def test_find_book_not_list_paste_with_linky_header():
    msg = (
        "where to get next:\n"
        "- [ ] Hyperion by Dan Simmons\n"
        "- [ ] Foundation by Isaac Asimov"
    )
    assert not looks_like_find_book_request(msg)


def test_find_book_not_help_me_find_time_section():
    msg = "help me find time for these:\nDune\nHyperion"
    assert not looks_like_find_book_request(msg)


@pytest.mark.asyncio
async def test_resolve_find_book_named_title():
    from app.find_book_utils import resolve_find_book_target

    class FakeStore:
        async def get_last_recommendations(self, phone):
            return []

        async def search_books_by_title_author(self, title, author=None, limit=8):
            return []

        async def get_want_list(self, phone):
            return []

        async def get_read_list(self, phone):
            return []

    target = await resolve_find_book_target(
        FakeStore(), "+1", "help me find The Martian"
    )
    assert target is not None
    assert target.title == "The Martian"
    assert target.in_catalog is False


@pytest.mark.asyncio
async def test_resolve_find_book_ordinal():
    from app.find_book_utils import resolve_find_book_target

    class FakeStore:
        async def get_or_create_user(self, phone):
            return {"phone": phone, "profile_json": {}}

        async def update_profile(self, phone, profile):
            return None

        async def get_last_recommendations(self, phone):
            return [42]

        async def get_books_by_ids(self, ids):
            return [{"id": 42, "title": "Dune", "author": "Frank Herbert"}]

        async def search_books_by_title_author(self, *args, **kwargs):
            return []

        async def get_want_list(self, phone):
            return []

        async def get_read_list(self, phone):
            return []

    target = await resolve_find_book_target(FakeStore(), "+1", "where can I get #1?")
    assert target is not None
    assert target.title == "Dune"
    assert target.in_catalog is True


@pytest.mark.asyncio
async def test_resolve_find_book_number_ordinal():
    from app.find_book_utils import resolve_find_book_target

    class FakeStore:
        async def get_or_create_user(self, phone):
            return {"phone": phone, "profile_json": {}}

        async def update_profile(self, phone, profile):
            return None

        async def get_last_recommendations(self, phone):
            return [10, 20, 30]

        async def get_books_by_ids(self, ids):
            books = {
                10: {"id": 10, "title": "Book One", "author": "A"},
                20: {"id": 20, "title": "The Poisonwood Bible", "author": "Barbara Kingsolver"},
                30: {"id": 30, "title": "Book Three", "author": "C"},
            }
            return [books[i] for i in ids if i in books]

        async def search_books_by_title_author(self, *args, **kwargs):
            return []

        async def get_want_list(self, phone):
            return []

        async def get_read_list(self, phone):
            return []

    target = await resolve_find_book_target(FakeStore(), "+1", "help me find number 2")
    assert target is not None
    assert target.title == "The Poisonwood Bible"
    assert target.author == "Barbara Kingsolver"


@pytest.mark.asyncio
async def test_resolve_find_book_pronoun_after_discuss_focus():
    from app.find_book_context import record_discuss_focus
    from app.find_book_utils import resolve_find_book_target

    class FakeStore:
        def __init__(self) -> None:
            self._profile_json: dict = {}

        async def get_or_create_user(self, phone):
            return {"profile_json": self._profile_json}

        async def update_profile(self, phone, profile):
            self._profile_json = dict(profile)

        async def get_last_recommendations(self, phone):
            return [42, 43]

        async def get_books_by_ids(self, ids):
            if 42 in ids:
                return [
                    {
                        "id": 42,
                        "title": "The Monsters of Templeton",
                        "author": "Lauren Groff",
                    }
                ]
            return []

        async def get_book_by_id(self, book_id):
            if book_id == 42:
                return {
                    "id": 42,
                    "title": "The Monsters of Templeton",
                    "author": "Lauren Groff",
                }
            return None

        async def search_books_by_title_author(self, *args, **kwargs):
            return []

        async def get_want_list(self, phone):
            return []

        async def get_read_list(self, phone):
            return []

    store = FakeStore()
    await record_discuss_focus(
        store,
        "+1",
        [{"id": 42, "title": "The Monsters of Templeton", "author": "Lauren Groff"}],
        "Tell me more about The Monsters of Templeton by Lauren Groff",
    )
    target = await resolve_find_book_target(store, "+1", "Where can I find it?")
    assert target is not None
    assert target.title == "The Monsters of Templeton"
    assert target.in_catalog is True


@pytest.mark.asyncio
async def test_resolve_pronoun_after_ordinal_discuss():
    from app.find_book_context import record_discuss_focus, record_recommendation_session
    from app.find_book_utils import resolve_find_book_target

    class FakeStore:
        def __init__(self) -> None:
            self._profile_json: dict = {}

        async def get_or_create_user(self, phone):
            return {"profile_json": self._profile_json}

        async def update_profile(self, phone, profile):
            self._profile_json = dict(profile)

        async def get_last_recommendations(self, phone):
            return [10, 20, 30]

        async def get_books_by_ids(self, ids):
            books = {
                10: {"id": 10, "title": "Alpha", "author": "A"},
                20: {"id": 20, "title": "Beta", "author": "B"},
                30: {"id": 30, "title": "Gamma", "author": "C"},
            }
            return [books[i] for i in ids if i in books]

        async def get_book_by_id(self, book_id):
            books = await self.get_books_by_ids([book_id])
            return books[0] if books else None

        async def search_books_by_title_author(self, *args, **kwargs):
            return []

        async def get_want_list(self, phone):
            return []

        async def get_read_list(self, phone):
            return []

    store = FakeStore()
    rec_books = [
        {"id": 10, "title": "Alpha", "author": "A"},
        {"id": 20, "title": "Beta", "author": "B"},
        {"id": 30, "title": "Gamma", "author": "C"},
    ]
    await record_recommendation_session(store, "+1", [10, 20, 30])
    await record_discuss_focus(store, "+1", rec_books, "tell me more about pick #2")
    target = await resolve_find_book_target(store, "+1", "Where can I find it?")
    assert target is not None
    assert target.title == "Beta"
    from app.find_book_context import record_discuss_focus
    from app.find_book_utils import resolve_find_book_target

    class FakeStore:
        def __init__(self) -> None:
            self._profile_json: dict = {}

        async def get_or_create_user(self, phone):
            return {"profile_json": self._profile_json}

        async def update_profile(self, phone, profile):
            self._profile_json = dict(profile)

        async def get_last_recommendations(self, phone):
            return [99]

        async def get_books_by_ids(self, ids):
            if 99 in ids:
                return [{"id": 99, "title": "Tanequil", "author": "Terry Brooks"}]
            return []

        async def get_book_by_id(self, book_id):
            if book_id == 99:
                return {"id": 99, "title": "Tanequil", "author": "Terry Brooks"}
            return None

        async def search_books_by_title_author(self, *args, **kwargs):
            return []

        async def get_want_list(self, phone):
            return []

        async def get_read_list(self, phone):
            return []

    store = FakeStore()
    await record_discuss_focus(
        store,
        "+1",
        [{"id": 99, "title": "Tanequil", "author": "Terry Brooks"}],
        "What about Tanequil makes you think I'll like it?",
    )
    target = await resolve_find_book_target(
        store, "+1", "Can you help me find it? Where can I buy it?"
    )
    assert target is not None
    assert target.title == "Tanequil"
    assert target.in_catalog is True
