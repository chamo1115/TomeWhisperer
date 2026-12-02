"""Tests for beta observability helpers."""

from app.observability import (
    apply_discuss_guard,
    assess_weak_match,
    detect_feedback,
    discuss_reply_has_foreign_titles,
    is_taste_or_refinement_rec_want,
)
from app.discuss_utils import looks_like_alternate_rec_request, looks_like_discuss_followup
from app.actions import infer_actions_from_message
from app.intent_utils import looks_like_new_rec_request

CTX = """Recent conversation:
Bot: 1. *The Hunting Apes* by Craig B. Stanford

Last recommendations:
1. id=1: The Hunting Apes by Craig B. Stanford
"""


def test_detect_feedback_wrong():
    assert detect_feedback("wrong") == "wrong"
    assert detect_feedback("bad rec") == "wrong"
    assert detect_feedback("recommend sci-fi") is None


def test_weak_match_energy_topic():
    candidates = [
        {
            "title": "Catching Fire",
            "author": "Wrangham",
            "genres": "science",
            "description": "Cooking and fire in human evolution.",
        },
    ]
    weak, _ = assess_weak_match(
        "Books about how energy sources shaped human evolution",
        candidates,
    )
    assert weak is True


def test_circe_style_refinement_not_weak_match():
    msg = (
        "I just finished reading Circe but I want a book that's less mythological "
        "and keeps the same historical component. What do you recommend?"
    )
    rec_want = "Fiction like Circe but less mythological, same historical setting"
    assert is_taste_or_refinement_rec_want(rec_want, msg)
    candidates = [
        {
            "title": "The Song of Achilles",
            "author": "Miller",
            "genres": "fiction",
            "description": "Greek myth retelling.",
        },
    ]
    weak, reason = assess_weak_match(rec_want, candidates, user_msg=msg)
    assert not weak
    assert "taste" in reason


def test_weak_match_strong_hit():
    candidates = [
        {
            "title": "Energy and Civilization",
            "author": "Smil",
            "description": "History of energy sources and human societies.",
            "genres": "history",
        },
    ]
    weak, _ = assess_weak_match("Books about energy sources", candidates)
    assert weak is False


def test_discuss_guard_blocks_unlogged_read_cite():
    from app.observability import apply_discuss_guard

    reply = (
        "You'll love *Project Hail Mary* the way you loved *The Martian* — "
        "same problem-solving energy."
    )
    out, triggered = apply_discuss_guard(
        reply,
        [{"title": "Project Hail Mary", "author": "Andy Weir"}],
        read_list=[{"title": "Crime and Punishment"}],
        user_msg="Tell me more about #1",
        discuss_intent="last_rec",
    )
    assert triggered is True
    assert "Martian" in out
    assert "finished-read" in out.lower() or "read list" in out.lower()


def test_discuss_guard_blocks_soft_martian_comparison():
    from app.observability import apply_discuss_guard

    reply = (
        "Like *The Martian*, *Project Hail Mary* leans on engineering improvisation "
        "and that problem-solving vibe you enjoy."
    )
    out, triggered = apply_discuss_guard(
        reply,
        [{"title": "Project Hail Mary", "author": "Andy Weir"}],
        read_list=[{"title": "Chip War"}],
        user_msg="Why do you think I'll like number 2?",
        discuss_intent="last_rec",
    )
    assert triggered is True
    assert "Martian" in out


def test_discuss_guard_blocks_martian_energy_metaphor():
    from app.observability import apply_discuss_guard

    reply = (
        "*Project Hail Mary* has that Martian energy but weirder — "
        "perfect after Chip War."
    )
    out, triggered = apply_discuss_guard(
        reply,
        [{"title": "Project Hail Mary", "author": "Andy Weir"}],
        read_list=[{"title": "Chip War"}],
        user_msg="Why do you think I'll like number 2?",
        discuss_intent="last_rec",
    )
    assert triggered is True
    assert "Martian" in out


def test_discuss_guard_foreign_titles():
    reply = (
        'Sure! Try **"The Story of the Human Body"** by Lieberman '
        'and **"Catching Fire"** by Wrangham.'
    )
    allowed = [{"title": "The Hunting Apes", "author": "Stanford"}]
    triggered, foreign = discuss_reply_has_foreign_titles(reply, allowed)
    assert triggered is True
    assert foreign


def test_discuss_guard_blocks_rec_list_shape():
    reply = (
        "1. **The Martian** by Andy Weir — already on your list.\n"
        "2. **Dune** by Frank Herbert — also read.\n"
        "3. **The Road** by Cormac McCarthy — try this one."
    )
    allowed = [{"title": "Futuristic Violence and Fancy Suits", "author": "David Wong"}]
    read_list = [{"title": "The Martian"}, {"title": "Dune"}]
    out, triggered = apply_discuss_guard(reply, allowed, read_list=read_list)
    assert triggered is True
    assert "read list" in out.lower() or "fresh picks" in out.lower()


def test_apply_discuss_guard_replaces():
    reply = 'Try **"Catching Fire"** by Wrangham for cooking.'
    allowed = [{"title": "Homo Deus", "author": "Harari"}]
    out, triggered = apply_discuss_guard(reply, allowed)
    assert triggered is True
    assert "recommend" in out.lower()
    assert "library" in out.lower()


def test_tell_me_more_ordinal_not_replaced_by_want_stub():
    from app.observability import apply_discuss_guard

    reply = (
        "Since you tore through *The Da Vinci Code*, *Never Let Me Go* offers "
        "quieter emotional devastation instead of puzzle-chasing."
    )
    out, triggered = apply_discuss_guard(
        reply,
        allowed_books=[{"title": "Never Let Me Go", "author": "Kazuo Ishiguro"}],
        read_list=[{"title": "The Da Vinci Code"}],
        want_list=[
            {"title": "The Lost Symbol"},
            {"title": "Never Let Me Go"},
        ],
        user_msg="Tell me more about #3",
        discuss_intent="last_rec",
    )
    assert triggered is False
    assert "still on your want list" not in out.lower()
    assert "Never Let Me Go" in out


def test_justify_prior_allows_note_anchor_not_on_read_list():
    """Will I like must not be replaced when LLM cites a note-mentioned title not logged as read."""
    from app.observability import apply_discuss_guard

    reply = (
        "You'll like *Sand and Foam* for its aphoristic rhythm — your note nods to "
        "*Deception Point*, and this is lighter but still idea-dense."
    )
    out, triggered = apply_discuss_guard(
        reply,
        allowed_books=[{"title": "Sand and Foam"}],
        read_list=[{"title": "The Martian"}],
        want_list=[{"title": "Sand and Foam", "want_note": "I loved Deception Point"}],
        user_msg="Why do you think I'll like Sand and Foam?",
        discuss_intent="justify_prior",
    )
    assert triggered is False
    assert "finished-read list" not in out.lower()


def test_will_i_like_want_title_not_treated_as_finished_read():
    """Will I like on TBR must keep the fit pitch (past cues about finished reads OK)."""
    from app.observability import apply_discuss_guard

    # Real failure mode: LLM cites "you loved Sophie's World" while naming the Want title.
    reply = (
        "You'll like *The Solitaire Mystery* because you loved *Sophie's World* — "
        "the same philosophical puzzle energy, father-son quest, and wonder.\n\n"
        "**About this book**\n"
        "A boy receives a mysterious deck of cards and sets out to find his father."
    )
    out, triggered = apply_discuss_guard(
        reply,
        allowed_books=[{"title": "The Solitaire Mystery", "author": "Jostein Gaarder"}],
        read_list=[{"title": "Sophie's World"}],
        want_list=[{"title": "The Solitaire Mystery", "author": "Jostein Gaarder"}],
        user_msg="Why do you think I'll like The Solitaire Mystery?",
        discuss_intent="justify_prior",
    )
    assert triggered is False
    assert "still on your want list" not in out.lower()
    assert "finished-read list" not in out
    assert "Solitaire Mystery" in out


def test_about_this_book_heading_not_unlogged_title():
    """Regression: **About this book** must never fire the unlogged-read guard."""
    from app.observability import (
        apply_discuss_guard,
        discuss_reply_cites_unlogged_as_finished,
        extract_mentioned_titles,
    )

    reply = (
        "You'll like *Project Hail Mary* because you loved *The Martian*'s "
        "problem-solving energy.\n\n"
        "**About this book**\n"
        "A stranded astronaut solves problems with science."
    )
    titles = extract_mentioned_titles(reply)
    assert "About this book" not in titles
    assert "Project Hail Mary" in titles or "The Martian" in titles

    unlogged = discuss_reply_cites_unlogged_as_finished(
        reply,
        read_list=[{"title": "The Martian", "rating": 5}, {"title": "Dune"}],
        allowed_books=[{"title": "Project Hail Mary"}],
    )
    assert unlogged is None

    out, triggered = apply_discuss_guard(
        reply,
        [{"id": 1, "title": "Project Hail Mary", "author": "Andy Weir"}],
        read_list=[{"title": "The Martian", "rating": 5}],
        user_msg="Why do you think I'll like number 3?",
        discuss_intent="justify_prior",
    )
    assert triggered is False
    assert "About this book" not in out or "finished-read list" not in out
    assert "Project Hail Mary" in out or "Martian" in out


def test_energy_followup_routes_recommend():
    msg = (
        "hmm not super interesting. Are there any books that talk about "
        "how energy sources shaped human evolution?"
    )
    assert looks_like_alternate_rec_request(msg)
    assert looks_like_new_rec_request(msg)
    assert not looks_like_discuss_followup(msg, CTX)
    assert infer_actions_from_message(msg, {}, conversation_context=CTX) == ["recommend"]
