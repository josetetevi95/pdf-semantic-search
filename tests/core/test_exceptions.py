"""Tests for the domain errors and their error codes."""

import pytest

from app.core.domain.exceptions import (
    DocumentNotFoundError,
    EmbeddingModelError,
    ErrorCode,
    IndexCorruptedError,
    IndexNotFoundError,
    IngestionError,
    ModelMismatchError,
    PdfReadError,
    PdfSemanticSearchError,
    SearchUnavailableError,
)

DOMAIN_ERRORS = [
    IndexNotFoundError,
    IndexCorruptedError,
    ModelMismatchError,
    EmbeddingModelError,
    SearchUnavailableError,
    DocumentNotFoundError,
    IngestionError,
    PdfReadError,
]


@pytest.mark.parametrize("error_class", DOMAIN_ERRORS)
def test_domain_error_declares_an_error_code(
    error_class: type[PdfSemanticSearchError],
) -> None:
    assert isinstance(error_class.error_code, ErrorCode)


def test_each_error_code_belongs_to_exactly_one_domain_error() -> None:
    codes = [error_class.error_code for error_class in DOMAIN_ERRORS]

    assert sorted(codes) == sorted(ErrorCode)


def test_search_unavailable_error_defaults_to_the_generic_code() -> None:
    error = SearchUnavailableError("search is down")

    assert error.error_code == ErrorCode.SEARCH_UNAVAILABLE


def test_search_unavailable_error_carries_the_code_of_its_cause() -> None:
    error = SearchUnavailableError("search is down", ErrorCode.INDEX_NOT_FOUND)

    assert error.error_code == ErrorCode.INDEX_NOT_FOUND
    assert str(error) == "search is down"
