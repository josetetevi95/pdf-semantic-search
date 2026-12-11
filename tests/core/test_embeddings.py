"""Tests for the sentence-transformers embedding model.

Every test here loads the real model, so the whole module is marked `slow`.
"""

import numpy as np
import pytest

from app.core.config import Settings
from app.core.domain.exceptions import EmbeddingModelError
from app.core.retrieval.embeddings import SentenceTransformerEmbeddingModel

pytestmark = pytest.mark.slow

MODEL_SEQUENCE_LIMIT = 512
EXPECTED_DIMENSION = 384


@pytest.fixture(scope="module")
def embedding_model() -> SentenceTransformerEmbeddingModel:
    """The default model, loaded once for the module with the default prefixes."""
    settings = Settings()
    return SentenceTransformerEmbeddingModel(
        settings.embedding_model_name,
        query_prefix=settings.query_prefix,
        passage_prefix=settings.passage_prefix,
    )


def test_model_exposes_dimension_and_token_budget(
    embedding_model: SentenceTransformerEmbeddingModel,
) -> None:
    assert embedding_model.dimension == EXPECTED_DIMENSION
    assert 0 < embedding_model.max_tokens < MODEL_SEQUENCE_LIMIT


def test_embed_passages_returns_unit_float32_vectors(
    embedding_model: SentenceTransformerEmbeddingModel,
) -> None:
    texts = ["Le budget de la commune augmente.", "Le réseau de bus sera étendu."]

    embeddings = embedding_model.embed_passages(texts)

    assert embeddings.shape == (2, EXPECTED_DIMENSION)
    assert embeddings.dtype == np.float32
    assert np.linalg.norm(embeddings, axis=1) == pytest.approx([1.0, 1.0], abs=1e-4)


def test_embed_passages_returns_empty_matrix_for_no_text(
    embedding_model: SentenceTransformerEmbeddingModel,
) -> None:
    embeddings = embedding_model.embed_passages([])

    assert embeddings.shape == (0, EXPECTED_DIMENSION)


def test_embed_query_returns_one_unit_vector(
    embedding_model: SentenceTransformerEmbeddingModel,
) -> None:
    embedding = embedding_model.embed_query("Quel est le budget de la commune ?")

    assert embedding.shape == (EXPECTED_DIMENSION,)
    assert np.linalg.norm(embedding) == pytest.approx(1.0, abs=1e-4)


def test_query_is_closer_to_the_passage_that_answers_it(
    embedding_model: SentenceTransformerEmbeddingModel,
) -> None:
    passages = [
        "La taxe foncière augmentera de deux pour cent l'année prochaine.",
        "Une nouvelle piste cyclable relie la gare au centre-ville.",
    ]

    query_embedding = embedding_model.embed_query("hausse des impôts locaux")
    scores = embedding_model.embed_passages(passages) @ query_embedding

    assert scores[0] > scores[1]


def test_count_tokens_grows_with_text_length(
    embedding_model: SentenceTransformerEmbeddingModel,
) -> None:
    short_count = embedding_model.count_tokens("Le budget.")
    long_count = embedding_model.count_tokens(
        "Le budget de la commune augmente de trois pour cent."
    )

    assert embedding_model.count_tokens("") == 0
    assert 0 < short_count < long_count


def test_last_word_of_a_passage_at_max_tokens_still_counts(
    embedding_model: SentenceTransformerEmbeddingModel,
) -> None:
    token_count = embedding_model.max_tokens
    passages = [
        _build_passage(embedding_model, token_count, last_word="Paris"),
        _build_passage(embedding_model, token_count, last_word="Lyon"),
    ]

    paris_embedding, lyon_embedding = embedding_model.embed_passages(passages)

    assert not np.allclose(paris_embedding, lyon_embedding, atol=1e-3)


def test_last_word_of_a_passage_beyond_max_tokens_is_silently_ignored(
    embedding_model: SentenceTransformerEmbeddingModel,
) -> None:
    token_count = embedding_model.max_tokens + 10
    passages = [
        _build_passage(embedding_model, token_count, last_word="Paris"),
        _build_passage(embedding_model, token_count, last_word="Lyon"),
    ]

    paris_embedding, lyon_embedding = embedding_model.embed_passages(passages)

    assert np.allclose(paris_embedding, lyon_embedding, atol=1e-5)


def test_unknown_model_raises_embedding_model_error() -> None:
    with pytest.raises(EmbeddingModelError, match="could not load"):
        SentenceTransformerEmbeddingModel(
            "pdf-semantic-search/this-model-does-not-exist"
        )


def _build_passage(
    embedding_model: SentenceTransformerEmbeddingModel, token_count: int, last_word: str
) -> str:
    """Return a passage of exactly `token_count` tokens that ends with `last_word`."""
    filler_count = token_count - embedding_model.count_tokens(last_word)
    passage = "budget " * filler_count + last_word
    assert embedding_model.count_tokens(passage) == token_count
    return passage
