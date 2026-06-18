"""Title list parsing — compound titles and comma handling."""

from app.title_list_parse import (
    is_compound_book_title,
    parse_title_list_from_add_message,
    split_title_segments,
)


def test_comma_list_keeps_crime_and_punishment():
    titles = split_title_segments("The Martian, Crime and Punishment")
    assert titles == ["The Martian", "Crime and Punishment"]


def test_comma_does_not_split_internal_and():
    parsed = parse_title_list_from_add_message(
        "add The Martian, Crime and Punishment to my want list"
    )
    assert parsed == ["The Martian", "Crime and Punishment"]


def test_and_without_comma_splits_two_books():
    parsed = parse_title_list_from_add_message(
        "add The Martian and Harry Potter #1 to my wants list"
    )
    assert parsed == ["The Martian", "Harry Potter #1"]


def test_comma_list_splits_trailing_and_pair():
    titles = split_title_segments(
        "The Martian, Crime and Punishment, Inferno and Ishmael"
    )
    assert titles == ["The Martian", "Crime and Punishment", "Inferno", "Ishmael"]


def test_crime_and_punishment_stays_one_title():
    assert is_compound_book_title("Crime and Punishment")
    assert is_compound_book_title("Crime and Punishment by Dostoevsky")
    parsed = parse_title_list_from_add_message(
        "now add the book Crime and Punishment by Dostoevsky"
    )
    assert parsed == ["Crime and Punishment by Dostoevsky"]


def test_delete_compound_title_one_book():
    from app.list_remove_utils import extract_remove_titles

    titles = extract_remove_titles("delete Crime and Punishment from my want list")
    assert titles == ["Crime and Punishment"]
