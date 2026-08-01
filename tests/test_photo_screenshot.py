"""M1.9 Slice E — screenshot chrome detection + title ranking."""

from __future__ import annotations

from app.photo_ocr import OcrTitleCandidate, extract_title_candidates
from app.photo_screenshot import (
    detect_screenshot_kind,
    extract_screenshot_title_hints,
    is_chrome_candidate,
    is_screenshot_chrome_line,
    polish_screenshot_candidates,
)


def test_detect_amazon_vs_instagram_vs_shelf():
    amazon = (
        "Search or ask a question\n"
        "The Solitaire Mystery\n"
        "Jostein Gaarder\n"
        "4.2 on Goodreads\n"
        "Format: Paperback\n"
        "$19.18\n"
    )
    ig = (
        "Add comment...\n"
        "Vote • 66 responses\n"
        "BookTok is always creating trends\n"
        "Rebel Witch\n"
        "by Kristen Ciccarelli\n"
    )
    shelf = "CRIME AND PUNISHMENT\nDOSTOEVSKY\nSIDDHARTHA\nHERMANN HESSE\n"
    assert detect_screenshot_kind(amazon) == "amazon"
    assert detect_screenshot_kind(ig) in {"instagram", "tiktok", "generic_social"}
    assert detect_screenshot_kind(shelf) == "none"


def test_chrome_lines_filtered():
    assert is_screenshot_chrome_line("Add comment...")
    assert is_screenshot_chrome_line("Q Search or ask a question")
    assert is_screenshot_chrome_line("9:18 41")
    assert is_screenshot_chrome_line("uppercaserecs")
    assert is_screenshot_chrome_line("$19.18")
    assert not is_screenshot_chrome_line("Rebel Witch")
    assert not is_screenshot_chrome_line("The Solitaire Mystery")


def test_instagram_by_author_hint():
    raw = (
        "Add comment...\n"
        "BookTok is always creating trends - and these are\n"
        "Rebel Witch\n"
        "by Kristen Ciccarelli\n"
        "Vote • 66 responses\n"
    )
    hints = extract_screenshot_title_hints(raw)
    assert any(
        "rebel witch" in h.title.casefold()
        and h.author
        and "ciccarelli" in h.author.casefold()
        for h in hints
    )


def test_polish_instagram_prefers_rebel_witch():
    raw = (
        "9:18 41\n"
        "LOVE HAS NEVER BEEN\n"
        "SO DEADLY.:\n"
        "REBEL\n"
        "WITCH\n"
        "THE CRIMSON MOTH: BOOK TWO\n"
        "KRISTEN\n"
        "CICCARELLI\n"
        "Vote • 66 responses\n"
        "uppercaserecs\n"
        "Add comment...\n"
        "Rebel Witch\n"
        "by Kristen Ciccarelli\n"
        "BookTok is always creating trends - and these are\n"
    )
    noisy = extract_title_candidates(raw)
    polished = polish_screenshot_candidates(raw, noisy)
    assert polished, "expected at least one candidate"
    top = polished[0]
    assert "rebel witch" in top.title.casefold()
    assert top.author and "ciccarelli" in top.author.casefold()
    assert not any(is_chrome_candidate(c) for c in polished)
    assert not any("add comment" in c.title.casefold() for c in polished)
    assert not any("booktok" in c.title.casefold() for c in polished)


def test_polish_amazon_prefers_solitaire():
    raw = (
        "10:20 40\n"
        "Jostein Gaarder\n"
        "The Solitaire Mystery\n"
        "4.2 on Goodreads (27,770)\n"
        "Format: Paperback\n"
        "$19.18\n"
        "Q Search or ask a question\n"
    )
    noisy = extract_title_candidates(raw)
    polished = polish_screenshot_candidates(raw, noisy)
    assert len(polished) >= 1
    assert "solitaire" in polished[0].title.casefold()
    assert polished[0].author and "gaarder" in polished[0].author.casefold()


def test_strip_marketing_subtitle():
    from app.photo_screenshot import strip_marketing_subtitle

    assert strip_marketing_subtitle("Whistler: A Novel") == "Whistler"
    assert "Yesteryear" == strip_marketing_subtitle("Yesteryear: A GMA Book Club Pick:")


def test_detect_audible_vs_shelf():
    audible = (
        "Included in Premium\n"
        "Whistler: A Novel\n"
        "Ann Patchett\n"
        "Try out the book\n"
        "Narrated by the author\n"
        "Chapters\n"
        "Recap\n"
    )
    shelf = "CRIME AND PUNISHMENT\nDOSTOEVSKY\nSIDDHARTHA\n"
    assert detect_screenshot_kind(audible) == "audible"
    assert detect_screenshot_kind(shelf) == "none"


def test_stacked_tiktok_hating_game():
    raw = (
        "Find related content\n"
        "THORNE\n"
        "THE\n"
        "HATING\n"
        "GAME\n"
        "A NOVEL\n"
        "SALLY\n"
        "THORNE\n"
        "Add comment...\n"
        "#BookTok\n"
    )
    hints = extract_screenshot_title_hints(raw)
    assert any("hating game" in h.title.casefold() for h in hints)
    polished = polish_screenshot_candidates(raw, extract_title_candidates(raw))
    assert any("hating game" in c.title.casefold() for c in polished)


def test_grid_extracts_multiple_covers():
    raw = (
        "adapted to screen\n"
        "romance\n"
        "EMILY HENRY\n"
        "PEOPLE WE\n"
        "- MEET ON\n"
        "VACATION\n"
        "no adaptation\n"
        "mystery thriller\n"
        "WILD DARK\n"
        "SHORE\n"
        "A NOVEL\n"
        "CHARLOTTE\n"
        "MCCONAGHY\n"
        "WUTHERING\n"
        "HEIGHTS\n"
        "EMILY BRONTE\n"
        "Add comment...\n"
    )
    polished = polish_screenshot_candidates(raw, [])
    titles = " | ".join(c.title.casefold() for c in polished)
    assert "people we meet on vacation" in titles or "meet on vacation" in titles
    assert "wild dark shore" in titles
    assert "wuthering heights" in titles
    assert not any(c.title.casefold() == "the heights" for c in polished)


def test_grid_repairs_wedding_people_and_theo():
    raw = (
        "literary fiction\n"
        "Wedding a depressed, recently divorced\n"
        "professor checks into a luxury hotel\n"
        "to end her life, but is mistaken for an uninvited wedding guest\n"
        "NATIONAL RESTSERCEN\n"
        "Theo o Golden\n"
        "Allen Levi\n"
        "an old man moves to a small town\n"
        "Add comment...\n"
    )
    polished = polish_screenshot_candidates(raw, extract_title_candidates(raw))
    titles = {c.title.casefold() for c in polished}
    assert any("wedding people" in t for t in titles)
    assert any("theo of golden" in t for t in titles)
    assert not any(t == "theo o golden" for t in titles)
    wedding = next(c for c in polished if "wedding" in c.title.casefold())
    assert wedding.author and "espach" in wedding.author.casefold()


def test_audible_yesteryear_filters_narrated_chrome():
    raw = (
        "Included in Premium\n"
        "A Novel\n"
        "Caro Claire Burke\n"
        "Narrated by Rebecca Lowman\n"
        "Intro (A London Welcome)\n"
        "Guy Kelton Jones I\n"
        "YESTERYEAR\n"
        "CARO CLAIRE BURKE\n"
        "Yesteryear: A GMA Book Club Pick:\n"
        "More like this\n"
        "Americal Search\n"
        '"Pertect wite" -MITA PROSE. #1 NEW YORK TIMES BESTSELLING AUTHOR\n'
    )
    polished = polish_screenshot_candidates(raw, extract_title_candidates(raw))
    assert polished
    assert any("yesteryear" in c.title.casefold() for c in polished)
    assert not any(c.title.casefold() == "narrated" for c in polished)
    assert not any("mita prose" in c.title.casefold() for c in polished)
    top = next(c for c in polished if "yesteryear" in c.title.casefold())
    assert top.author and "burke" in top.author.casefold()
    assert "guy" not in (top.author or "").casefold()
    assert "search" not in (top.author or "").casefold()
