from app.discuss_postprocess import strip_memory_template_headers


def test_strip_synthesis_header_last_rec():
    raw = "**Synthesis**\n\n*Never Let Me Go* is quiet and devastating."
    out = strip_memory_template_headers(
        raw, discuss_intent="last_rec", discuss_submode="pick_synthesis"
    )
    assert "**Synthesis**" not in out
    assert "Never Let Me Go" in out


def test_memory_query_unchanged():
    raw = "**Synthesis**\n\nYou saved this because…"
    out = strip_memory_template_headers(
        raw, discuss_intent="memory_query", discuss_submode="why_saved"
    )
    assert "**Synthesis**" in out
