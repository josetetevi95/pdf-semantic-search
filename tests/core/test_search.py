"""Tests for the search service: ordering and result fields."""

from collections.abc import Callable

import pytest

from app.core.domain.exceptions import ModelMismatchError
from app.core.index.vector_store import VectorStore
from app.core.retrieval.embeddings import EmbeddingModel
from app.core.retrieval.search import SearchService


@pytest.fixture
def search_service(
    fake_embedding_model: EmbeddingModel, vector_store: VectorStore
) -> SearchService:
    """Search service over the sample chunks, with the fake model."""
    return SearchService(fake_embedding_model, vector_store)


def test_search_returns_the_most_relevant_chunk_first(
    search_service: SearchService,
) -> None:
    results = search_service.search("extension du réseau de bus", top_k=3)

    best_chunk = results[0].chunk
    assert best_chunk.document_name == "transport.pdf"
    assert best_chunk.page_number == 1
    assert best_chunk.chunk_index == 0
    assert "réseau de bus" in best_chunk.text


def test_search_returns_scores_in_decreasing_order(
    search_service: SearchService,
) -> None:
    results = search_service.search("taxe foncière des habitants", top_k=4)

    scores = [result.score for result in results]
    assert scores == sorted(scores, reverse=True)


def test_search_returns_at_most_top_k_results(search_service: SearchService) -> None:
    results = search_service.search("budget de la commune", top_k=2)

    assert len(results) == 2


def test_search_ignores_whitespace_around_the_query(
    search_service: SearchService,
) -> None:
    padded_results = search_service.search("  piste cyclable \n", top_k=4)

    assert padded_results == search_service.search("piste cyclable", top_k=4)


@pytest.mark.parametrize("blank_query", ["", "   ", "\n\t"])
def test_search_rejects_blank_query(
    search_service: SearchService, blank_query: str
) -> None:
    with pytest.raises(ValueError, match="query"):
        search_service.search(blank_query, top_k=3)


@pytest.mark.parametrize(
    ("model_overrides", "mismatched_setting"),
    [
        ({"model_name": "another-model"}, "model name"),
        ({"dimension": 8}, "embedding dimension"),
        ({"query_prefix": "query: "}, "query prefix"),
        ({"passage_prefix": "passage: "}, "passage prefix"),
    ],
)
def test_service_rejects_a_store_built_with_other_model_settings(
    make_fake_embedding_model: Callable[..., EmbeddingModel],
    vector_store: VectorStore,
    model_overrides: dict[str, str | int],
    mismatched_setting: str,
) -> None:
    other_model = make_fake_embedding_model(**model_overrides)

    with pytest.raises(ModelMismatchError, match=mismatched_setting):
        SearchService(other_model, vector_store)
