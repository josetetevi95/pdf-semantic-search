"""Search service: turns a question into ranked passages. No FastAPI here."""

from app.core.domain.exceptions import ModelMismatchError
from app.core.domain.models import IndexManifest, SearchResult
from app.core.index.vector_store import VectorStore
from app.core.retrieval.embeddings import EmbeddingModel


class SearchService:
    """Embeds a query and looks up the closest chunks in the vector store."""

    def __init__(
        self, embedding_model: EmbeddingModel, vector_store: VectorStore
    ) -> None:
        """Bind a model to a store.

        Raises:
            ModelMismatchError: The store was built with another model, another
                dimension or other prefixes.
        """
        _require_same_model_settings(vector_store.manifest, embedding_model)

        self._embedding_model = embedding_model
        self._vector_store = vector_store

    def search(self, query: str, top_k: int) -> list[SearchResult]:
        """Return the `top_k` passages most relevant to `query`, best first.

        Raises:
            ValueError: `query` is blank, or `top_k` is below 1.
        """
        cleaned_query = query.strip()
        if not cleaned_query:
            raise ValueError("query must not be blank")

        query_embedding = self._embedding_model.embed_query(cleaned_query)
        return self._vector_store.search(query_embedding, top_k)


def _require_same_model_settings(
    manifest: IndexManifest, embedding_model: EmbeddingModel
) -> None:
    """Raise `ModelMismatchError` unless the model matches the one the index used.

    Vectors produced by two different setups cannot be compared: a search would
    run without error and return meaningless results.
    """
    index_and_model_values = {
        "model name": (manifest.model_name, embedding_model.model_name),
        "embedding dimension": (
            manifest.embedding_dimension,
            embedding_model.dimension,
        ),
        "query prefix": (manifest.query_prefix, embedding_model.query_prefix),
        "passage prefix": (manifest.passage_prefix, embedding_model.passage_prefix),
    }
    differences = [
        f"{setting}: index built with {index_value!r}, "
        f"model configured with {model_value!r}"
        for setting, (index_value, model_value) in index_and_model_values.items()
        if index_value != model_value
    ]
    if differences:
        raise ModelMismatchError(
            "the index does not match the embedding model ("
            + "; ".join(differences)
            + "). Run the ingestion again or fix the settings."
        )
