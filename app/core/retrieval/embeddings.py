"""Embedding model interface and its sentence-transformers implementation."""

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol

import numpy as np

from app.core.config import Settings
from app.core.domain.exceptions import EmbeddingModelError

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer


class EmbeddingModel(Protocol):
    """What ingestion and search need from an embedding model.

    Attributes:
        model_name: Identifier of the model, recorded in the index manifest.
        dimension: Size of the vectors the model produces.
        max_tokens: Largest text, counted with `count_tokens`, that the model
            reads in full. Longer text is truncated without any error.
        query_prefix: Text added in front of every query before embedding.
        passage_prefix: Text added in front of every passage before embedding.
    """

    model_name: str
    dimension: int
    max_tokens: int
    query_prefix: str
    passage_prefix: str

    def embed_passages(self, texts: Sequence[str]) -> np.ndarray:
        """Return normalized float32 vectors of shape `(len(texts), dimension)`."""
        ...

    def embed_query(self, text: str) -> np.ndarray:
        """Return one normalized float32 vector of shape `(dimension,)`."""
        ...

    def count_tokens(self, text: str) -> int:
        """Return the number of model tokens in `text`."""
        ...


class SentenceTransformerEmbeddingModel:
    """Embedding model backed by sentence-transformers, running on CPU.

    The only class allowed to use `sentence_transformers`. It implements
    `EmbeddingModel`; the attributes are documented there.
    """

    def __init__(
        self,
        model_name: str,
        query_prefix: str = "",
        passage_prefix: str = "",
        batch_size: int = 32,
    ) -> None:
        """Load the model on CPU.

        Raises:
            EmbeddingModelError: The model cannot be found, downloaded or loaded.
        """
        self.model_name = model_name
        self.query_prefix = query_prefix
        self.passage_prefix = passage_prefix
        self._batch_size = batch_size

        self._model = _load_sentence_transformer(model_name)
        self.dimension = self._model.get_embedding_dimension()
        self.max_tokens = self._compute_max_tokens()

    def embed_passages(self, texts: Sequence[str]) -> np.ndarray:
        """Return normalized float32 vectors of shape `(len(texts), dimension)`."""
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)
        return self._encode([self.passage_prefix + text for text in texts])

    def embed_query(self, text: str) -> np.ndarray:
        """Return one normalized float32 vector of shape `(dimension,)`."""
        return self._encode([self.query_prefix + text])[0]

    def count_tokens(self, text: str) -> int:
        """Return the number of model tokens in `text`, without special tokens."""
        return len(self._model.tokenizer.tokenize(text))

    def _compute_max_tokens(self) -> int:
        """Return the room left for a text inside the model's input limit.

        The limit also covers the special tokens and the prefix, so a text of
        exactly `max_seq_length` tokens would lose its end.
        """
        special_token_count = self._model.tokenizer.num_special_tokens_to_add()
        prefix_token_count = max(
            self.count_tokens(self.query_prefix),
            self.count_tokens(self.passage_prefix),
        )
        return self._model.max_seq_length - special_token_count - prefix_token_count

    def _encode(self, prefixed_texts: list[str]) -> np.ndarray:
        """Embed texts that already carry their prefix into unit vectors."""
        try:
            embeddings = self._model.encode(
                prefixed_texts,
                batch_size=self._batch_size,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            )
        # Any failure of the library becomes one domain error for the callers.
        except Exception as error:
            raise EmbeddingModelError(
                f"the embedding model '{self.model_name}' failed to encode "
                f"{len(prefixed_texts)} text(s): {error}"
            ) from error
        return np.asarray(embeddings, dtype=np.float32)


def create_embedding_model(settings: Settings) -> SentenceTransformerEmbeddingModel:
    """Load the model with the settings shared by ingestion and search."""
    return SentenceTransformerEmbeddingModel(
        settings.embedding_model_name,
        query_prefix=settings.query_prefix,
        passage_prefix=settings.passage_prefix,
        batch_size=settings.embedding_batch_size,
    )


def _load_sentence_transformer(model_name: str) -> "SentenceTransformer":
    """Load a model on CPU and check that it declares what this module needs.

    Raises:
        EmbeddingModelError: The model cannot be found, downloaded or loaded, or
            it does not declare its dimension or its input limit.
    """
    # Imported here, not at module level: importing this module for the
    # `EmbeddingModel` protocol must not load PyTorch.
    from sentence_transformers import SentenceTransformer

    try:
        model = SentenceTransformer(model_name, device="cpu")
    # Unknown name, no network, broken files: all become one domain error.
    except Exception as error:
        raise EmbeddingModelError(
            f"could not load the embedding model '{model_name}': {error}"
        ) from error

    if model.get_embedding_dimension() is None or model.max_seq_length is None:
        raise EmbeddingModelError(
            f"the embedding model '{model_name}' does not declare its "
            "dimension or its maximum sequence length"
        )
    return model
