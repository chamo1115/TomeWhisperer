"""Bot capability boundaries — no unsupported CTAs or link promises."""

from app.formatting import format_recommendations
from app.recommend_notes import default_recommendation_follow_up, normalize_streamed_recommend_follow_up, strip_llm_follow_up
from app.llm import BookNote, RecommendOut
from app.prompts import bot_capabilities_block, follow_up_rules_block, get_recommend_system
from app.purchase_links import (
    is_purchase_link_primary_request,
    purchase_links_enabled,
    recommendation_footer_lines,
    user_requested_purchase_links,
)


def test_footer_omits_links_by_default():
    assert not purchase_links_enabled()
    footer = "\n".join(recommendation_footer_lines())
    assert "buy" not in footer.lower()
    assert "link" not in footer.lower()
    assert "add first" in footer.lower()


def test_prompts_forbid_buy_links_by_default():
    caps = bot_capabilities_block().lower()
    rules = follow_up_rules_block().lower()
    assert "not available yet" in caps or "cannot" in caps
    assert "amazon" in caps or "buy links" in caps
    assert "want links" not in rules.split("bad:")[0]
    assert "tell me more about #1" not in rules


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


def test_formatted_rec_has_no_link_footer():
    out = RecommendOut(
        intro="Here are three picks.",
        book_ids=[1],
        book_notes=[BookNote(book_id=1, blurb="A great read.")],
        follow_up="Want more options?",
    )
    text = format_recommendations(out, [{"id": 1, "title": "Dune", "author": "Frank Herbert"}])
    assert "Ask me for links" not in text
    assert "add first" in text.lower()


def test_user_requested_links_disabled_by_default():
    assert not user_requested_purchase_links("send me amazon links for those")


def test_link_primary_not_new_rec():
    assert is_purchase_link_primary_request("send me amazon links for those")
    assert not is_purchase_link_primary_request("recommend sci-fi and send me links")


def test_recommend_system_includes_capability_rules():
    system = get_recommend_system()
    assert "follow_up" in system
    assert "CANNOT" in system
