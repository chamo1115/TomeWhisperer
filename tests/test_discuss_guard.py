"""Discuss guard behavior."""

from app.observability import apply_discuss_guard


def test_discuss_guard_skips_read_list_for_named_pick_question():
    reply = (
        "East of Eden fits because of the family saga themes, "
        "similar to what you enjoyed in Brothers Karamazov."
    )
    allowed = [{"id": 1, "title": "East of Eden", "author": "John Steinbeck"}]
    read_list = [{"id": 99, "title": "East of Eden", "author": "John Steinbeck"}]
    user_msg = "Why do you think East of Eden fits my mood?"

    guarded, triggered = apply_discuss_guard(
        reply,
        allowed,
        read_list=read_list,
        user_msg=user_msg,
    )
    assert not triggered
    assert guarded == reply
