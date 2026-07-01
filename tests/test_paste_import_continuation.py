"""Paste continuation must not swallow normal chat after import."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.usefixtures("bind_stores")

from app.paste_import_session import looks_like_paste_continuation


def test_rec_question_is_not_paste_continuation():
    assert not looks_like_paste_continuation("What should I read next?", "read")


def test_find_book_is_not_paste_continuation():
    assert not looks_like_paste_continuation("Help me find #2", "want")


def test_single_title_line_can_still_continue():
    assert looks_like_paste_continuation(
        "Material World by Ed Conway - bought it and waiting",
        "want",
    )
