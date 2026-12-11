"""Tests for POST /search: valid requests and validation errors."""

import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.api.runtime.dependencies import get_search_service
from app.core.config import get_settings
from app.core.domain.exceptions import EmbeddingModelError, ErrorCode
from app.core.index.vector_store import VectorStore
from app.core.retrieval.embeddings import EmbeddingModel
from app.core.retrieval.search import SearchService


@pytest.fixture
def search_client(
    fake_embedding_model: EmbeddingModel, vector_store: VectorStore
) -> TestClient:
    """Serve routes with an in-memory index and a deterministic embedding model."""
    app = create_app()
    service = SearchService(fake_embedding_model, vector_store)
    app.dependency_overrides[get_search_service] = lambda: service
    return TestClient(app)


def test_search_returns_ranked_passages(search_client: TestClient) -> None:
    response = search_client.post(
        "/search", json={"query": "  extension du réseau de bus  ", "top_k": 1}
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["query"] == "extension du réseau de bus"
    assert len(payload["results"]) == 1
    assert payload["results"][0]["document_name"] == "transport.pdf"


@pytest.mark.parametrize(
    "body",
    [
        {"query": " "},
        {"query": "transport", "top_k": 0},
        {"query": "transport", "top_k": 51},
        {"query": "transport", "top_k": True},
        {"query": "transport", "top_k": None},
    ],
)
def test_search_rejects_invalid_requests(
    search_client: TestClient, body: dict[str, object]
) -> None:
    response = search_client.post("/search", json=body)

    assert response.status_code == 422


def test_search_uses_configured_default_top_k_when_omitted(
    search_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PDF_SEARCH_DEFAULT_TOP_K", "2")
    get_settings.cache_clear()
    try:
        response = search_client.post("/search", json={"query": "transport"})
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    assert len(response.json()["results"]) == 2


def test_search_rejects_top_k_above_configured_maximum(
    search_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PDF_SEARCH_MAX_TOP_K", "2")
    get_settings.cache_clear()
    try:
        response = search_client.post(
            "/search", json={"query": "transport", "top_k": 3}
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "top_k"]


def test_search_caps_default_top_k_at_configured_maximum(
    search_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PDF_SEARCH_MAX_TOP_K", "2")
    get_settings.cache_clear()
    try:
        response = search_client.post("/search", json={"query": "transport"})
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    assert len(response.json()["results"]) == 2


@pytest.mark.parametrize(
    "startup_error_code",
    [
        ErrorCode.INDEX_NOT_FOUND,
        ErrorCode.INDEX_CORRUPTED,
        ErrorCode.MODEL_MISMATCH,
        ErrorCode.EMBEDDING_MODEL_ERROR,
    ],
)
def test_search_returns_503_with_the_startup_error_code(
    startup_error_code: ErrorCode,
) -> None:
    app = create_app()
    app.state.search_service = None
    app.state.search_error_code = startup_error_code

    response = TestClient(app).post("/search", json={"query": "transport"})

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Search is temporarily unavailable.",
        "error_code": startup_error_code.value,
    }


def test_search_returns_503_when_the_embedding_model_fails(
    search_client: TestClient,
    fake_embedding_model: EmbeddingModel,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_to_embed(text: str) -> None:
        raise EmbeddingModelError("the model failed to encode 1 text(s)")

    monkeypatch.setattr(fake_embedding_model, "embed_query", fail_to_embed)

    response = search_client.post("/search", json={"query": "transport"})

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Search is temporarily unavailable.",
        "error_code": "embedding_model_error",
    }


def test_search_returns_a_safe_json_error_for_unexpected_failures() -> None:
    def fail() -> SearchService:
        raise RuntimeError("private diagnostic detail")

    app = create_app()
    app.dependency_overrides[get_search_service] = fail
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post("/search", json={"query": "transport"})

    assert response.status_code == 500
    assert response.json() == {
        "detail": "The server could not complete the request.",
        "error_code": "internal_error",
    }
