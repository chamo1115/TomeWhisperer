"""Tests for reply streaming helpers."""

from app.streaming import TerminalReplyStream


def test_emit_message_chunks(capsys):
    stream = TerminalReplyStream(enabled=True, word_chunk=3)
    text = "one two three four five"
    assert stream.emit_message(text) == text
    out = capsys.readouterr()
    assert "Bot:" in out.out
    assert "one two three" in out.out
    assert stream.full_reply == text
