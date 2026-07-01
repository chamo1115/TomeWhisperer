"""Bot capability boundaries — no unsupported CTAs or link promises."""

from app.formatting import format_recommendations
from app.recommend_notes import (
    default_recommendation_follow_up,
    normalize_streamed_recommend_follow_up,
    strip_llm_follow_up,
)
from app.llm import BookNote, RecommendOut
from app.prompts import bot_capabilities_block, follow_up_rules_block, get_recommend_system
from app.purchase_links import (
    FIND_BOOK_FOOTER_HINT,
    is_purchase_link_primary_request,
    purchase_links_enabled,
    recommendation_footer_lines,
    user_requested_purchase_links,
)


def test_footer_backlog_mode_skips_add_want():
    footer = "\n".join(recommendation_footer_lines(from_want_list=True))
    assert "add first" not in footer.lower()
    assert "already on your want list" in footer.lower()


def test_footer_includes_find_hint_when_enabled():
    assert purchase_links_enabled()
    footer = "\n".join(recommendation_footer_lines())
    assert FIND_BOOK_FOOTER_HINT in footer
    assert "add first" in footer.lower()
    assert "amazon.com" not in footer.lower()


def test_prompts_allow_find_book_when_enabled():
    caps = bot_capabilities_block().lower()
    rules = follow_up_rules_block().lower()
    assert "libby" in caps or "help me find" in caps
    assert "find where" in caps or "where to get" in caps
    assert "want me to find" in rules or "find where" in rules


def test_default_follow_up_second_person():
    follow = default_recommendation_follow_up().lower()
    assert "you" in follow
    assert "tell me more about #1" not in follow


def test_strip_llm_follow_up():
    text = "Here are picks.\n\n1. *Dune* by Frank Herbert\n   Great.\n\nTell me more about #1?"
    stripped = strip_llm_follow_up(text)
    assert "Tell me more" not in stripped
    normalized = normalize_streamed_recommend_follow_up(text)
    assert default_recommendation_follow_up() in normalized


def test_strip_llm_follow_up_variant_want_me_phrasing():
    text = (
        "1. *Dune* by Frank Herbert\n   Great.\n\n"
        "Want me to tell you more about a specific pick or suggest more options in this vein?"
    )
    stripped = strip_llm_follow_up(text)
    assert "Want me to tell you more" not in stripped
    normalized = normalize_streamed_recommend_follow_up(text)
    assert normalized.count("ask for more options in the same vein") == 1


def test_formatted_rec_has_no_inline_links():
    out = RecommendOut(
        intro="Here are three picks.",
        book_ids=[1],
        book_notes=[BookNote(book_id=1, blurb="A great read.")],
        follow_up="Want more options?",
    )
    text = format_recommendations(out, [{"id": 1, "title": "Dune", "author": "Frank Herbert"}])
    assert "amazon.com" not in text
    assert "libbyapp.com" not in text
    assert "add first" in text.lower()


def test_user_requested_find_book():
    assert user_requested_purchase_links("help me find The Martian")
    assert user_requested_purchase_links("where can I get #2")


def test_link_primary_not_new_rec():
    assert is_purchase_link_primary_request("where can I get #2")
    assert not is_purchase_link_primary_request("recommend sci-fi and send me links")


def test_recommend_system_includes_capability_rules():
    system = get_recommend_system()
    assert "follow_up" in system
    assert "CANNOT" in system
