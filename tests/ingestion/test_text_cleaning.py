"""Tests for text cleaning rules."""

import pytest

from app.ingestion.preprocessing.text_cleaning import (
    clean_text,
    remove_repeated_lines,
)


def test_cleaning_joins_line_wraps_and_keeps_paragraphs() -> None:
    cleaned = clean_text("Le budg-\net\u00a0ﬁnal.\n\nDeuxième  paragraphe.")

    assert cleaned == "Le budget final.\n\nDeuxième paragraphe."


def test_repeated_headers_are_removed_without_losing_repeated_body_lines() -> None:
    pages = ["Header\nA\nRepeat\nB", "Header\nC\nRepeat\nD", "Header\nE\nRepeat\nF"]

    cleaned = remove_repeated_lines(pages)

    assert cleaned == ["A\nRepeat\nB", "C\nRepeat\nD", "E\nRepeat\nF"]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("le déve-\nloppement durable", "le développement durable"),
        ("LE DÉVE-\nLOPPEMENT DURABLE", "LE DÉVELOPPEMENT DURABLE"),
        ("le déve\u00ad\nloppement durable", "le développement durable"),
    ],
)
def test_cleaning_rejoins_a_word_wrapped_at_a_line_end(raw: str, expected: str) -> None:
    assert clean_text(raw) == expected


def test_cleaning_keeps_the_hyphen_of_a_compound_name_split_across_lines() -> None:
    cleaned = clean_text("La mairie de Saint-\nDenis")

    assert cleaned == "La mairie de Saint-Denis"


def test_numbered_footers_are_removed() -> None:
    pages = [
        f"Texte {name}.\nSuite {name}.\nPage {number} / 3"
        for number, name in enumerate(("un", "deux", "trois"), start=1)
    ]

    cleaned = remove_repeated_lines(pages)

    assert cleaned == [
        "Texte un.\nSuite un.",
        "Texte deux.\nSuite deux.",
        "Texte trois.\nSuite trois.",
    ]
