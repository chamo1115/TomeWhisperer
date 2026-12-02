"""Routing guards — memory discuss must not trigger batch add-to-want."""

from __future__ import annotations

from app.discuss_utils import (
    classify_discuss_intent,
    extract_named_book_for_discuss,
    looks_like_justify_prior_pick,
    looks_like_saved_book_discuss_query,
)
from app.intent_utils import looks_like_add_want_request, looks_like_rec_request
from app.list_utils import looks_like_list_request
from app.memory_retrieve import apply_friend_whisper_attribution, looks_like_memory_discuss_query
from app.want_list_log import extract_want_titles_from_message, looks_like_batch_add_want


def test_why_did_i_save_klara_not_batch_add_want():
    msg = "why did I save klara and the sun?"
    assert not looks_like_add_want_request(msg)
    assert not looks_like_batch_add_want(msg, {})
    assert extract_want_titles_from_message(msg) == []


def test_why_did_i_save_kite_runner_not_add_want():
    msg = "Why did I save the Kite Runner?"
    assert not looks_like_add_want_request(msg)


def test_tell_me_more_about_saved_book_routes_to_discuss_not_rec():
    msg = "Tell me more about Klara and the Sun. Why is this a good next book for me?"
    assert looks_like_saved_book_discuss_query(msg)
    assert not looks_like_rec_request(msg)
    assert classify_discuss_intent(msg) == "memory_query"


def test_extract_named_book_for_discuss_stops_at_sentence():
    msg = "Tell me more about Klara and the Sun. Why is this a good next book for me?"
    assert extract_named_book_for_discuss(msg) == "Klara and the Sun"


def test_why_like_named_title_routes_to_justify_prior():
    """Card / NL: 'Why do you think I'll like Anathem?' must be justify, not Synthesis."""
    msg = "Why do you think I'll like Anathem?"
    assert looks_like_justify_prior_pick(msg)
    assert not looks_like_memory_discuss_query(msg)
    assert classify_discuss_intent(msg) == "justify_prior"


def test_justify_prior_pick_with_read_history_routes_to_last_rec():
    msg = "Given my previous read books why do you think I'll like this?"
    assert looks_like_justify_prior_pick(msg)
    assert not looks_like_memory_discuss_query(msg)
    assert classify_discuss_intent(msg) == "justify_prior"


def test_justify_with_curly_apostrophe_and_ordinal():
    msg = "Given my previous read books why do you think I\u2019ll like #3?"
    assert looks_like_justify_prior_pick(msg)
    assert not looks_like_list_request(msg)
    assert classify_discuss_intent(msg) == "justify_prior"


def test_why_like_number_n_routes_to_justify_prior():
    """Survey payoff ask after backlog — must not be killed as memory Why."""
    msg = "Why do you think I'll like number 3?"
    assert looks_like_justify_prior_pick(msg)
    assert not looks_like_memory_discuss_query(msg)
    assert classify_discuss_intent(msg) == "justify_prior"


def test_recommend_not_in_catalog_is_catalog_discovery():
    from app.memory_retrieve import (
        infer_recommend_mode,
        looks_like_explicit_catalog_request,
    )

    msg = "Recommend reads not in my catalog"
    assert looks_like_explicit_catalog_request(msg)
    assert infer_recommend_mode(msg, want_count=19, actions=["recommend"]) == "catalog"


def test_recommend_not_in_backlog_is_catalog_not_backlog():
    from app.memory_retrieve import (
        infer_recommend_mode,
        looks_like_backlog_rec_request,
        looks_like_explicit_catalog_request,
    )

    msg = "Recommend books not in my backlog"
    assert looks_like_explicit_catalog_request(msg)
    assert not looks_like_backlog_rec_request(msg)
    assert infer_recommend_mode(msg, want_count=19, actions=["recommend"]) == "catalog"


def test_recommend_outside_of_my_backlog_is_catalog():
    from app.memory_retrieve import (
        infer_recommend_mode,
        looks_like_backlog_rec_request,
        looks_like_explicit_catalog_request,
    )

    msg = "Recommend books outside of my backlog"
    assert looks_like_explicit_catalog_request(msg)
    assert not looks_like_backlog_rec_request(msg)
    assert infer_recommend_mode(msg, want_count=15, actions=["recommend"]) == "catalog"


def test_list_utils_does_not_steal_justify_query():
    from app.list_utils import looks_like_list_request

    msg = "Given my previous read books why do you think I'll like Project Hail Mary?"
    assert not looks_like_list_request(msg)


def test_list_tbr_does_not_recursion_error():
    assert not looks_like_memory_discuss_query("list my TBR")


def test_apply_friend_whisper_attribution_rewrites_you_noted():
    books = [
        {
            "title": "The Kite Runner",
            "description": (
                'Friend recommendation from Simon (whisper): "Heavy but beautiful — '
                'reminded me why you liked Demon Copperhead\'s perspective."'
            ),
        }
    ]
    bad = (
        "You noted that it was heavy but beautiful when you saved this book. "
        "It fits your taste for emotional literary fiction."
    )
    fixed = apply_friend_whisper_attribution(bad, books)
    assert "*Simon* thinks you'll like *The Kite Runner*" in fixed
    assert "you noted" not in fixed.lower()
    assert "Demon Copperhead" in fixed or "heavy but beautiful" in fixed.lower()


def test_genres_enjoyed_routes_to_reading_profile_not_rec():
    from app.discuss_utils import classify_discuss_intent, classify_discuss_submode
    from app.intent_utils import looks_like_rec_request
    from app.memory_retrieve import looks_like_memory_discuss_query, looks_like_reading_profile_query

    msg = "What genres do I seem to enjoy?"
    assert looks_like_reading_profile_query(msg)
    assert looks_like_memory_discuss_query(msg)
    assert not looks_like_rec_request(msg)
    assert classify_discuss_intent(msg) == "reading_profile"
    assert classify_discuss_submode(msg, "reading_profile") == "genres_enjoyed"


def test_should_i_read_a_or_b_routes_to_compare_not_rec():
    from app.discuss_utils import classify_discuss_intent
    from app.intent_utils import looks_like_rec_request
    from app.memory_retrieve import (
        extract_should_i_choose_segment,
        looks_like_compare_backlog_query,
        looks_like_memory_discuss_query,
    )

    msg = (
        "I'm exhausted tonight. Should I read Project Hail Mary "
        "or Doce cuentos peregrinos?"
    )
    segment = extract_should_i_choose_segment(msg)
    assert segment is not None
    assert "Project Hail Mary" in segment
    assert "Doce cuentos" in segment
    assert looks_like_compare_backlog_query(msg)
    assert looks_like_memory_discuss_query(msg)
    assert not looks_like_rec_request(msg)
    assert classify_discuss_intent(msg) == "compare_backlog"


def test_bare_what_should_i_read_still_is_rec_not_compare():
    from app.intent_utils import looks_like_rec_request
    from app.memory_retrieve import looks_like_compare_backlog_query

    msg = "What should I read next?"
    assert not looks_like_compare_backlog_query(msg)
    assert looks_like_rec_request(msg)


def test_format_genres_enjoyed_reply_empty_and_ranked():
    from app.taste import aggregate_enjoyed_genres, format_genres_enjoyed_reply

    assert "don't have finished books" in format_genres_enjoyed_reply([], read_count=0).lower()
    books = [
        {"title": "Dune", "genres": "science fiction, space opera"},
        {"title": "Foundation", "genres": "science fiction, classics"},
        {"title": "Klara and the Sun", "genres": "literary fiction, science fiction"},
    ]
    ranked = aggregate_enjoyed_genres(books)
    assert ranked[0][0] == "Science fiction"
    assert ranked[0][1] == 3
    reply = format_genres_enjoyed_reply(ranked, read_count=3)
    assert "Science fiction" in reply
    assert "Dune" in reply


def test_genre_buckets_prefer_business_over_nonfiction_and_dedupe_examples():
    from app.taste import aggregate_enjoyed_genres, format_genres_enjoyed_reply

    books = [
        {
            "title": "My Country and My People",
            "genres": "nonfiction, history, culture, china, essays",
        },
        {
            "title": "The Shortest History of China",
            "genres": "nonfiction, history, china, culture",
        },
        {
            "title": "Zero to One: Notes on Startups",
            "genres": "business, non-fiction, startup, entrepreneurship",
        },
        {
            "title": "The Lean Startup: How Today's Entrepreneurs…",
            "genres": "business, non-fiction, entrepreneurship, startup",
        },
        {
            "title": "The Psychology of Money",
            "genres": "nonfiction, finance, psychology, business",
        },
    ]
    ranked = aggregate_enjoyed_genres(books)
    buckets = {name: (count, examples) for name, count, examples in ranked}
    assert "Business" in buckets
    assert buckets["Business"][0] == 3
    assert "History" in buckets
    assert buckets["History"][0] == 2
    # Nonfiction catch-all must not steal history/business books.
    assert "Nonfiction" not in buckets
    hist_examples = set(buckets["History"][1])
    biz_examples = set(buckets["Business"][1])
    assert not (hist_examples & biz_examples)
    reply = format_genres_enjoyed_reply(ranked, read_count=5)
    assert "Zero to One" in reply
    assert "Notes on Startups" not in reply  # subtitle stripped
