"""M1.73b Phase 1 — PP19 meaning-recovery Why/Who prompt contract."""

from __future__ import annotations

from app.llm import _discuss_books_prompt
from app.prompts import get_discuss_system


def test_why_saved_prompt_encodes_pp19_meaning_recovery():
    text = get_discuss_system("memory_query", discuss_submode="why_saved")
    assert "WHY-SAVED MODE" in text
    assert "PP19" in text
    assert "meaningful" in text.lower() or "meaning" in text.lower()
    assert "person" in text.lower()  # person↔book
    # Natural rewrite + beats, not quote dump / count filler
    assert "rewrite" in text.lower() or "paraphrase" in text.lower()
    assert "N-friends" in text or "n friends" in text.lower() or "pointed you here" in text.lower()
    # Sparse → concise
    assert "sparse" in text.lower() or "concise" in text.lower()
    # No catalog fill in Synthesis
    assert "NEVER put catalog" in text or "catalog plot" in text.lower()
    # Not Job 2
    assert "why should I read this now" in text.lower() or "read this now" in text.lower()
    # No invent life/taste
    assert "life stage" in text.lower() or "taste" in text.lower()


def test_who_recommended_prompt_encodes_pp19():
    text = get_discuss_system("memory_query", discuss_submode="who_recommended")
    assert "WHO-RECOMMENDED MODE" in text
    assert "PP19" in text
    assert "angle" in text.lower() or "angles" in text.lower()
    assert "NEVER put catalog" in text or "catalog plot" in text.lower()
    assert "pointed you here" in text.lower() or "N-friends" in text or "vacuous" in text.lower()
    assert "read it now" in text.lower() or "read now" in text.lower()


def test_why_saved_prompt_forbids_catalog_in_synthesis_instructions():
    """Phase 1 gate: Synthesis instructions must not invite catalog substance."""
    text = get_discuss_system("memory_query", discuss_submode="why_saved")
    # About may use catalog; Synthesis must be banned from it.
    synth_idx = text.lower().find("**synthesis**")
    about_idx = text.lower().find("**about this book**")
    assert synth_idx != -1 and about_idx != -1 and synth_idx < about_idx
    synth_block = text[synth_idx:about_idx].lower()
    assert "catalog substance" not in synth_block
    assert "only from \"## catalog" not in synth_block


def test_discuss_inline_hint_mentions_pp19():
    prompt = _discuss_books_prompt(
        "Why did I save Anathem?",
        "",
        [
            {
                "id": 1,
                "title": "Anathem",
                "author": "Neal Stephenson",
                "genres": "",
                "description": '## Raw memory\nYour note (the user wrote this): "math monastery"',
            }
        ],
        discuss_intent="memory_query",
        discuss_submode="why_saved",
    )
    assert "PP19" in prompt
    assert "WHY-SAVED" in prompt
