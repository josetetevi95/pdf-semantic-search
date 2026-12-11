"""Cleans extracted text before it is split into chunks."""

import re
import unicodedata
from collections import Counter
from collections.abc import Sequence
from math import ceil

# A hyphen or a soft hyphen at a line end, between two letters. Both letters are
# captured because the case decides whether the hyphen belongs to the word.
_WRAPPED_HYPHEN = re.compile(r"([^\W\d_])([-\u00ad])[^\S\n]*\n[^\S\n]*(?=([^\W\d_]))")
_PARAGRAPH_BREAK = re.compile(r"\n[^\S\n]*\n(?:[^\S\n]*\n)*")
_NUMBER = re.compile(r"\d+")


def clean_text(text: str) -> str:
    """Normalize Unicode and whitespace, and rejoin words wrapped at a line end."""
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _WRAPPED_HYPHEN.sub(_rejoin_wrapped_word, text).replace("\u00ad", "")
    paragraphs = (" ".join(part.split()) for part in _PARAGRAPH_BREAK.split(text))
    return "\n\n".join(paragraph for paragraph in paragraphs if paragraph)


def remove_repeated_lines(page_texts: Sequence[str]) -> list[str]:
    """Drop lines repeated on most pages of a document: headers and footers.

    Only the first and the last line of a page are candidates. Numbers are
    ignored when lines are compared, so `Page 3 / 12` matches `Page 4 / 12`.
    """
    pages = [text.strip().splitlines() for text in page_texts]
    eligible_pages = [lines for lines in pages if len(lines) > 2]
    if len(eligible_pages) < 3:
        return list(page_texts)

    minimum_occurrences = ceil(0.6 * len(eligible_pages))
    headers = Counter(_mask_numbers(lines[0]) for lines in eligible_pages)
    footers = Counter(_mask_numbers(lines[-1]) for lines in eligible_pages)
    for lines in eligible_pages:
        if footers[_mask_numbers(lines[-1])] >= minimum_occurrences:
            lines.pop()
        if headers[_mask_numbers(lines[0])] >= minimum_occurrences:
            lines.pop(0)
    return ["\n".join(lines) for lines in pages]


def _rejoin_wrapped_word(match: re.Match[str]) -> str:
    """Join the two halves of a word, keeping the hyphen of a compound name.

    `déve-` / `loppement` is one word cut by the layout: the hyphen goes.
    `Saint-` / `Denis` goes from lowercase to uppercase: the hyphen stays.
    A lowercase compound (`peut-` / `être`) cannot be told apart from a cut
    word and loses its hyphen.
    """
    previous_letter, hyphen, next_letter = match.groups()
    is_compound_name = (
        hyphen == "-" and previous_letter.islower() and next_letter.isupper()
    )
    return previous_letter + ("-" if is_compound_name else "")


def _mask_numbers(line: str) -> str:
    """Return `line` with every number replaced by the same placeholder."""
    return _NUMBER.sub("0", line.strip())
