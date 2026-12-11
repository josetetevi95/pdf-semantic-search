"""Splits page text into passages sized for the embedding model."""

import re
from bisect import bisect_left, bisect_right
from collections.abc import Callable


def split_text(
    text: str,
    count_tokens: Callable[[str], int],
    chunk_size_tokens: int,
    chunk_overlap_tokens: int,
) -> list[str]:
    """Split `text` into overlapping passages of at most `chunk_size_tokens`."""
    if not 0 <= chunk_overlap_tokens < chunk_size_tokens:
        raise ValueError("Chunk size must be positive and overlap smaller than size.")

    words = list(re.finditer(r"\S+", text))
    if not words:
        return []
    starts = [word.start() for word in words]
    ends = [word.end() for word in words]
    chunks: list[str] = []
    start = starts[0]
    while start < ends[-1]:
        first_word = bisect_right(ends, start)
        start = max(start, starts[first_word])
        end_word = bisect_right(
            ends,
            chunk_size_tokens,
            lo=first_word,
            key=lambda offset: count_tokens(text[start:offset]),
        )
        if end_word == first_word:
            # A single word can exceed the budget, for example a long URL.
            positions = range(start + 1, ends[first_word] + 1)
            next_index = bisect_right(
                positions,
                chunk_size_tokens,
                key=lambda offset: count_tokens(text[start:offset]),
            )
            if next_index == 0:
                raise ValueError("The token budget cannot fit a single character.")
            end = positions[next_index - 1]
            chunks.append(text[start:end])
            start = end
            continue

        end = ends[end_word - 1]
        chunks.append(text[start:end])
        if end_word == len(words):
            break

        next_word = bisect_left(
            starts,
            -chunk_overlap_tokens,
            lo=bisect_right(starts, start),
            hi=end_word,
            key=lambda offset: -count_tokens(text[offset:end]),
        )
        start = starts[next_word]

    return chunks
