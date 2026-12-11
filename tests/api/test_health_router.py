"""Tests for GET /health."""

import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.core.domain.exceptions import ErrorCode
from app.core.domain.models import Chunk
from app.core.index.vector_store import VectorStore
from app.core.retrieval.embeddings import EmbeddingModel
from app.core.retrieval.search import SearchService


def test_health_reports_ok_when_search_is_loaded(
    fake_embedding_model: EmbeddingModel,
    vector_store: VectorStore,
    sample_chunks: list[Chunk],
) -> None:
    app = create_app()
    app.state.search_service = SearchService(fake_embedding_model, vector_store)
    app.state.index_chunk_count = len(vector_store)

    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "index_loaded": True,
        "chunk_count": len(sample_chunks),
        "error_code": None,
    }


@pytest.mark.parametrize(
    "startup_error_code",
    [
        ErrorCode.INDEX_NOT_FOUND,
        ErrorCode.INDEX_CORRUPTED,
        ErrorCode.MODEL_MISMATCH,
        ErrorCode.EMBEDDING_MODEL_ERROR,
    ],
)
def test_health_reports_why_search_is_unavailable(
    startup_error_code: ErrorCode,
) -> None:
    app = create_app()
    app.state.search_service = None
    app.state.search_error_code = startup_error_code

    response = TestClient(app).get("/health")

    assert response.status_code == 503
    assert response.json() == {
        "status": "unavailable",
        "index_loaded": False,
        "chunk_count": 0,
        "error_code": startup_error_code.value,
    }


def test_health_reports_the_generic_code_when_the_cause_is_unknown() -> None:
    app = create_app()

    response = TestClient(app).get("/health")

    assert response.status_code == 503
    assert response.json()["error_code"] == "search_unavailable"
