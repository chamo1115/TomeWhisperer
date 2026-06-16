"""Tests for catalog title matching."""

from app.book_match import pick_best_match, score_title_match


def _book(title: str, author: str, **kwargs) -> dict:
    return {"id": 1, "title": title, "author": author, "avg_rating": 4.0, **kwargs}


def test_ishmael_prefers_quinn_not_olson():
    matches = [
        _book("Call Me Ishmael", "Charles Olson"),
        _book("Ishmael", "Daniel Quinn"),
    ]
    best = pick_best_match("Ishmael", matches)
    assert best is not None
    assert best["author"] == "Daniel Quinn"


def test_martian_not_chronicles():
    matches = [
        _book("The Martian Chronicles", "Ray Bradbury"),
        _book("The Martian", "Andy Weir"),
    ]
    best = pick_best_match("The Martian", matches)
    assert best["title"] == "The Martian"


def test_dune_prefers_first_in_series():
    matches = [
        _book("God Emperor of Dune (Dune Chronicles, #4)", "Frank Herbert"),
        _book("Dune Messiah (Dune Chronicles, #2)", "Frank Herbert"),
        _book("Dune", "Frank Herbert"),
    ]
    best = pick_best_match("Dune", matches)
    assert best["title"] == "Dune"


def test_road_to_dune_rejected_for_dune_frank_herbert():
    matches = [_book("The road to Dune", "Frank Herbert, Kevin J. Anderson")]
    assert pick_best_match("Dune", matches, "Frank Herbert") is None


def test_demian_typo_damien():
    matches = [
        _book("Damien the Leper", "John Farrow"),
        _book("Demian", "Hermann Hesse"),
    ]
    best = pick_best_match("Damien", matches)
    assert best is not None
    assert "Demian" in best["title"] or best["author"] == "Hermann Hesse"
    assert score_title_match("Damien", None, matches[1]) > score_title_match(
        "Damien", None, matches[0]
    )


def test_lord_of_the_rings_prefers_first_volume():
    matches = [
        _book("The Return of the King (The Lord of the Rings, #3)", "J.R.R. Tolkien"),
        _book("The Fellowship of the Ring (The Lord of the Rings, #1)", "J.R.R. Tolkien"),
        _book("The Lord of the Rings", "J.R.R. Tolkien"),
    ]
    best = pick_best_match("Lord of the Rings", matches)
    assert best is not None
    assert best["title"] in {
        "The Lord of the Rings",
        "The Fellowship of the Ring (The Lord of the Rings, #1)",
    }


def test_delete_from_read_list_not_log_read():
    from app.actions import infer_actions_from_message

    msg = 'delete "God Emperor of Dune" from my read list'
    actions = infer_actions_from_message(msg, {})
    assert actions == ["remove_read"]
    assert "log_read" not in actions


def test_emit_message_preserves_newlines():
    from app.streaming import TerminalReplyStream

    stream = TerminalReplyStream(enabled=False)
    text = "*Books You've Read*\n- Book 1 by Author 1\n- Book 2 by Author 2"
    assert stream.emit_message(text) == text
