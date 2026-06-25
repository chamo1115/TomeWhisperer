"""Tests for find_book deep-link builders."""

from urllib.parse import unquote_plus

from app.acquisition_links import (
    BookAcquisitionTarget,
    PROTOTYPE_DISCLAIMER,
    build_acquisition_sections,
    format_find_book_reply,
    gutenberg_url,
    is_likely_public_domain,
    libby_url,
    open_library_url,
    target_from_book_dict,
)
from app.utils import amazon_link


def test_amazon_isbn_deep_link():
    url = amazon_link("9781451673319", "The Martian")
    assert url.startswith("https://www.amazon.com/dp/9781451673319")


def test_amazon_search_fallback():
    url = amazon_link(None, "The Martian Andy Weir")
    assert "amazon.com/s?k=" in url
    assert "Martian" in unquote_plus(url.split("k=")[-1])


def test_amazon_search_with_tag_uses_ampersand(monkeypatch):
    monkeypatch.setenv("AMAZON_AFFILIATE_TAG", "yourtag-20")
    url = amazon_link(None, "Dune")
    assert "amazon.com/s?k=" in url
    assert "&tag=yourtag-20" in url
    assert "?k=" in url and "?tag=" not in url.split("k=")[-1]


def test_open_library_work_key():
    url = open_library_url("Dune", "Frank Herbert", "/works/OL893415W")
    assert url == "https://openlibrary.org/works/OL893415W"


def test_libby_search_encodes_title():
    url = libby_url("The Martian", "Andy Weir")
    assert url.startswith("https://libbyapp.com/search/library/all?query=")
    assert "Martian" in unquote_plus(url.split("query=")[-1])


def test_gutenberg_search():
    url = gutenberg_url("Pride and Prejudice")
    assert "gutenberg.org" in url
    assert "Pride" in unquote_plus(url)


def test_public_domain_adds_internet_archive():
    target = BookAcquisitionTarget(
        title="Pride and Prejudice",
        author="Jane Austen",
        first_publish_year=1813,
        in_catalog=True,
    )
    sections = build_acquisition_sections(target)
    free_labels = [e.label for e in sections[0].links]
    assert "Project Gutenberg" in free_labels
    assert "Internet Archive" in free_labels


def test_modern_book_three_free_links():
    target = BookAcquisitionTarget(
        title="The Martian",
        author="Andy Weir",
        first_publish_year=2011,
        in_catalog=True,
    )
    free = build_acquisition_sections(target)[0]
    assert len(free.links) == 3


def test_format_includes_sections_and_disclaimer():
    book = {
        "title": "The Martian",
        "author": "Andy Weir",
        "isbn13": "9781451673319",
        "first_publish_year": 2011,
    }
    text = format_find_book_reply(target_from_book_dict(book))
    assert "Free / library" in text
    assert "Buy / ebooks" in text
    assert "Audiobooks" in text
    assert "Libby:" in text
    assert "Audible:" in text
    assert PROTOTYPE_DISCLAIMER in text
    assert "amazon.com/dp/9781451673319" in text
    assert "If you have a library card" in text
    assert "Quick map:" in text
    assert "Copy & share" not in text
    assert "want list" in text.lower()
    assert "same vein" in text.lower()
    assert "**" not in text
    assert text.count("_") == 0


def test_public_domain_callout_in_reply():
    target = BookAcquisitionTarget(
        title="Pride and Prejudice",
        author="Jane Austen",
        first_publish_year=1813,
        in_catalog=True,
    )
    text = format_find_book_reply(target)
    assert "public-domain" in text.lower()
    assert "Project Gutenberg before buying" in text


def test_next_ordinal_hint():
    target = BookAcquisitionTarget(title="Dune", in_catalog=True)
    text = format_find_book_reply(target, next_ordinal_hint=2)
    assert "help me find #2" in text


def test_out_of_catalog_notice():
    target = BookAcquisitionTarget(title="A Court of Thorns and Roses", in_catalog=False)
    text = format_find_book_reply(target)
    assert "don't have this title in my catalog" in text
    assert "libbyapp.com" in text


def test_is_likely_public_domain():
    assert is_likely_public_domain(1813)
    assert not is_likely_public_domain(2011)
    assert not is_likely_public_domain(None)
