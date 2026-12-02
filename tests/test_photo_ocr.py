"""M1.9 Slice A1 — OCR title extraction + gold scoring (no model load)."""

from __future__ import annotations

from app.photo_ocr import (
    OcrResult,
    OcrTitleCandidate,
    evaluate_ocr_against_fixture,
    extract_title_candidates,
    score_candidates_against_gold,
    titles_fuzzy_match,
)


def test_extract_cover_style_two_line_title():
    raw = "VINTAGE TOLSTOY\nANNA\nKARENINA\nLeo Tolstoy"
    cands = extract_title_candidates(raw)
    titles = [c.title.casefold() for c in cands]
    assert any("anna karenina" in t for t in titles)


def test_extract_amazon_screenshot_lines():
    from app.photo_screenshot import polish_screenshot_candidates

    raw = (
        "Search or ask a question\n"
        "Jostein Gaarder\n"
        "The Solitaire Mystery\n"
        "4.2 on Goodreads (27,770)\n"
        "Format: Paperback\n"
        "$19.18\n"
    )
    cands = polish_screenshot_candidates(raw, extract_title_candidates(raw))
    blob = " | ".join(c.title.casefold() for c in cands)
    assert "solitaire mystery" in blob
    assert any(
        "solitaire" in c.title.casefold() and c.author and "gaarder" in c.author.casefold()
        for c in cands
    )
    assert not any("search" in c.title.casefold() for c in cands)


def test_shelf_does_not_pair_adjacent_surnames_as_title_author():
    """Regression: DOSTOEVSKY must not become a title with HERMANN HESSE as author."""
    raw = (
        "CRIME AND PUNISHMENT\n"
        "DOSTOEVSKY\n"
        "HERMANN HESSE\n"
        "SIDDHARTHA\n"
    )
    cands = extract_title_candidates(raw)
    # No candidate whose title is just Dostoevsky
    assert not any(c.title.casefold().strip() in {"dostoevsky", "dostoyevsky"} for c in cands)
    titles = {c.title.casefold() for c in cands}
    assert any("crime and punishment" in t for t in titles)
    assert any("siddhartha" in t for t in titles)
    # Siddhartha should get Hesse, Crime should get Dostoevsky
    crime = next(c for c in cands if "crime" in c.title.casefold())
    sid = next(c for c in cands if "siddhartha" in c.title.casefold())
    assert crime.author and "dosto" in crime.author.casefold()
    assert sid.author and "hesse" in sid.author.casefold()


def test_given_name_before_title_defers_to_surname_after():
    """FYODOR / CRIME / DOSTOEVSKY → Crime pairs with Dostoevsky, not Fyodor."""
    raw = "FYODOR\nCRIME AND PUNISHMENT\nDOSTOEVSKY\n"
    cands = extract_title_candidates(raw)
    crime = next(c for c in cands if "crime" in c.title.casefold())
    assert crime.author and "dosto" in crime.author.casefold()


def test_title_then_split_author_tokens():
    raw = "Educated\nTARA\nWESTOVER\n"
    cands = extract_title_candidates(raw)
    edu = next(c for c in cands if "educated" in c.title.casefold())
    assert edu.author and "westover" in edu.author.casefold()


def test_title_then_surname_not_swapped():
    raw = "DEEP LEARNING\nKELLEHER\n"
    cands = extract_title_candidates(raw)
    assert any(
        "deep learning" in c.title.casefold() and c.author and "kelleher" in c.author.casefold()
        for c in cands
    )


def test_author_then_title_all_caps():
    raw = "KIM MAUBORGNE\nBLUE OCEAN STRATEGY\n"
    cands = extract_title_candidates(raw)
    assert any("blue ocean" in c.title.casefold() for c in cands)


def test_joiner_title_merge_not_trailing_author():
    raw = "INTO THE\nMAGIC SHOP\n"
    cands = extract_title_candidates(raw)
    assert any("magic shop" in c.title.casefold() for c in cands)
    assert not any(c.author and c.author.casefold() == "shop" for c in cands)


def test_compound_title_plus_first_last_same_line():
    """Spine OCR often emits 'Supercommunicators Charles Duhigg' as one line."""
    from app.photo_ocr import _split_trailing_author

    split = _split_trailing_author("Supercommunicators Charles Duhigg")
    assert split is not None
    title, author = split
    assert title.casefold() == "supercommunicators"
    assert "duhigg" in author.casefold()

    cands = extract_title_candidates("Supercommunicators Charles Duhigg")
    assert any(
        "supercommunicators" in c.title.casefold()
        and c.author
        and "duhigg" in c.author.casefold()
        for c in cands
    )


def test_immortal_life_fragment_merge_keeps_subject_in_title():
    """Shelf wrap: 'The Immortal' + 'Life of Henrietta Lacks' (+ garbled author)."""
    from app.photo_ocr import _split_trailing_author, _title_looks_incomplete

    assert _title_looks_incomplete("The Immortal")
    assert _split_trailing_author("The Immortal Life of Henrietta Lacks") is None
    cands = extract_title_candidates(
        "The Immortal\nLife of Henrietta Lacks\nRabeeco Swooll\n"
    )
    assert any(
        "immortal life of henrietta lacks" in c.title.casefold()
        for c in cands
    )
    assert not any(c.title.casefold().strip() == "the immortal" for c in cands)


def test_three_word_title_not_carved_into_fake_author():
    """Don't turn 'Blue Ocean Strategy' into title='Blue' author='Ocean Strategy'."""
    from app.photo_ocr import _split_trailing_author

    assert _split_trailing_author("Blue Ocean Strategy") is None
    cands = extract_title_candidates("Blue Ocean Strategy")
    assert any("blue ocean" in c.title.casefold() for c in cands)
    assert not any(c.title.casefold().strip() == "blue" for c in cands)


def test_subtitle_does_not_swallow_next_book():
    raw = "A BRIEF HISTORY OF TIME\nThe Stranger\nALBERT CAMUS\n"
    cands = extract_title_candidates(raw)
    titles = [c.title.casefold() for c in cands]
    assert any("brief history" in t for t in titles)
    assert any("stranger" in t for t in titles)
    assert not any("brief history" in t and "stranger" in t for t in titles)


def test_titles_fuzzy_match_ocr_typos():
    assert titles_fuzzy_match("Rochet Boys", "Rocket Boys")
    assert titles_fuzzy_match("Energy and Civilization A History", "Energy And Civilization A History")
    # Series prefix must not equal a longer volume title
    assert not titles_fuzzy_match("Harry Potter", "Harry Potter The Prisoner of Azkaban")
    assert titles_fuzzy_match(
        "Potter The Prisoner Of Azkaban",
        "Harry Potter The Prisoner of Azkaban",
    )


def test_dedupe_near_duplicate_titles():
    from app.photo_ocr import _dedupe_title_candidates, OcrTitleCandidate

    cands = [
        OcrTitleCandidate(title="Hands-On Machine Learning", author=None, confidence=0.7),
        OcrTitleCandidate(
            title="Hands-On Machine Learning with Scikit-Learn, Keras, and TensorFlow",
            author=None,
            confidence=0.7,
        ),
    ]
    out = _dedupe_title_candidates(cands)
    assert len(out) == 1
    assert "scikit" in out[0].title.casefold()


def test_cluster_spine_columns_groups_by_x():
    from app.photo_ocr import _OcrBoxToken, _cluster_spine_columns

    toks = [
        _OcrBoxToken("LEFT", 1.0, 0.10, 0.8, 0.05, 0.7, 0.1, 0.2),
        _OcrBoxToken("LEFT2", 1.0, 0.11, 0.5, 0.06, 0.4, 0.1, 0.2),
        _OcrBoxToken("RIGHT", 1.0, 0.80, 0.8, 0.75, 0.7, 0.1, 0.2),
    ]
    cols = _cluster_spine_columns(toks, gap=0.05)
    assert len(cols) == 2
    assert [t.text for t in cols[0]] == ["LEFT", "LEFT2"]
    assert [t.text for t in cols[1]] == ["RIGHT"]


def test_detect_layout_and_join_fragments():
    import os
    from app.photo_ocr import (
        _OcrBoxToken,
        _detect_layout_orientation,
        _join_nearby_fragments_in_group,
        _promote_author_spill_candidates,
        OcrTitleCandidate,
    )

    tall = [
        _OcrBoxToken("A", 1.0, 0.1, 0.5, 0.05, 0.2, 0.05, 0.4),
        _OcrBoxToken("B", 1.0, 0.2, 0.5, 0.15, 0.2, 0.05, 0.4),
    ]
    assert _detect_layout_orientation(tall) == "vertical"

    wide = [
        _OcrBoxToken("A", 1.0, 0.3, 0.2, 0.1, 0.15, 0.5, 0.06),
        _OcrBoxToken("B", 1.0, 0.3, 0.5, 0.1, 0.45, 0.5, 0.06),
        _OcrBoxToken("C", 1.0, 0.3, 0.8, 0.1, 0.75, 0.5, 0.06),
        _OcrBoxToken("D", 1.0, 0.3, 0.35, 0.1, 0.3, 0.5, 0.06),
        _OcrBoxToken("E", 1.0, 0.3, 0.65, 0.1, 0.6, 0.5, 0.06),
        _OcrBoxToken("F", 1.0, 0.3, 0.95, 0.1, 0.9, 0.5, 0.06),
    ]
    # Default stays vertical; horizontal only when forced.
    assert _detect_layout_orientation(wide) == "vertical"
    os.environ["PHOTO_OCR_LAYOUT"] = "horizontal"
    try:
        assert _detect_layout_orientation(wide) == "horizontal"
    finally:
        os.environ.pop("PHOTO_OCR_LAYOUT", None)

    frags = [
        _OcrBoxToken("A Brief", 1.0, 0.1, 0.8, 0.05, 0.7, 0.1, 0.15),
        _OcrBoxToken("History Of Time", 1.0, 0.1, 0.55, 0.05, 0.45, 0.1, 0.15),
    ]
    joined = _join_nearby_fragments_in_group(frags)
    assert len(joined) == 1
    assert "Brief" in joined[0].text and "Time" in joined[0].text

    # Adjacent complete titles must not glue (Stranger + Educated).
    separate = _join_nearby_fragments_in_group(
        [
            _OcrBoxToken("The Stranger", 1.0, 0.1, 0.8, 0.05, 0.7, 0.1, 0.15),
            _OcrBoxToken("Educated", 1.0, 0.1, 0.55, 0.05, 0.45, 0.1, 0.15),
        ]
    )
    assert [t.text for t in separate] == ["The Stranger", "Educated"]

    # Author surname fragments must not glue before the title.
    authors = _join_nearby_fragments_in_group(
        [
            _OcrBoxToken("DOSTOEVSKY", 1.0, 0.1, 0.9, 0.05, 0.8, 0.1, 0.12),
            _OcrBoxToken("FYODOR", 1.0, 0.1, 0.7, 0.05, 0.6, 0.1, 0.12),
            _OcrBoxToken("CRIME AND PUNISHMENT", 1.0, 0.1, 0.4, 0.05, 0.3, 0.1, 0.2),
        ]
    )
    assert [t.text for t in authors] == [
        "DOSTOEVSKY",
        "FYODOR",
        "CRIME AND PUNISHMENT",
    ]

    promoted = _promote_author_spill_candidates(
        [
            OcrTitleCandidate("The Stranger", "Educated", 0.8, "x"),
            OcrTitleCandidate("A Man", "Called Ove", 0.7, "y"),
            OcrTitleCandidate("Into The Magic Shop", "Deep Learning Kelleher", 0.9, "z"),
        ]
    )
    titles = {c.title for c in promoted}
    assert any("Educated" == t or "Educated" in t for t in titles)
    assert any("Ove" in t for t in titles)
    assert any("Deep Learning" in t for t in titles)

def test_score_against_gold_recall():
    gold = [
        {"title": "Crime and Punishment", "author": "Fyodor Dostoevsky"},
        {"title": "Siddhartha", "author": "Hermann Hesse"},
    ]
    cands = [
        OcrTitleCandidate(title="Crime And Punishment", author="Dostoevsky"),
        OcrTitleCandidate(title="Siddhartha", author="Hermann Hesse"),
        OcrTitleCandidate(title="Junk Fragment", author=None),
    ]
    score = score_candidates_against_gold(cands, gold)
    assert score["recall"] == 1.0
    assert score["precision"] == round(2 / 3, 3)


def test_evaluate_cover_fixture_gate():
    result = OcrResult(
        image_path="cover_01.jpg",
        raw_text="ANNA KARENINA\nTOLSTOY",
        candidates=[OcrTitleCandidate(title="Anna Karenina", author="Tolstoy", confidence=0.9)],
    )
    ev = evaluate_ocr_against_fixture("cover_01.jpg", result)
    assert ev["pass"] is True
