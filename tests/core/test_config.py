"""Tests for the settings and the values they reject."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_default_settings_are_valid() -> None:
    settings = Settings()

    assert settings.chunk_overlap_tokens < settings.chunk_size_tokens
    assert settings.default_top_k <= settings.max_top_k


@pytest.mark.parametrize(
    "field_name",
    ["embedding_batch_size", "chunk_size_tokens", "default_top_k", "max_top_k"],
)
def test_settings_reject_a_value_below_one(field_name: str) -> None:
    with pytest.raises(ValidationError, match=field_name):
        Settings(**{field_name: 0})


def test_settings_reject_a_negative_overlap() -> None:
    with pytest.raises(ValidationError, match="chunk_overlap_tokens"):
        Settings(chunk_overlap_tokens=-1)


@pytest.mark.parametrize("overlap", [64, 100])
def test_settings_reject_an_overlap_that_is_not_smaller_than_the_chunk(
    overlap: int,
) -> None:
    with pytest.raises(ValidationError, match="must be smaller"):
        Settings(chunk_size_tokens=64, chunk_overlap_tokens=overlap)


def test_settings_read_values_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PDF_SEARCH_MAX_TOP_K", "7")

    assert Settings().max_top_k == 7
