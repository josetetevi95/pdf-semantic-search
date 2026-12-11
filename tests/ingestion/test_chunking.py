"""Tests for passage size, overlap and page tracking."""

from app.ingestion.preprocessing.chunking import split_text


def count_words(text: str) -> int:
    """Count the whitespace-separated words in a sample passage."""
    return len(text.split())


def test_chunks_overlap_and_keep_paragraph_breaks() -> None:
    chunks = split_text("one two\n\nthree four five", count_words, 3, 1)

    assert chunks == ["one two\n\nthree", "three four five"]


def test_unbroken_text_stays_within_the_token_limit() -> None:
    chunks = split_text("abcdefghijklmn", len, 5, 1)

    assert "".join(chunks) == "abcdefghijklmn"
    assert max(map(len, chunks)) == 5
