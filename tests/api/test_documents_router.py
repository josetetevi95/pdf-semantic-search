"""Tests for the indexed document list and source PDFs."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.api.runtime import lifespan
from app.core.config import Settings, get_settings
from app.core.retrieval.embeddings import EmbeddingModel
from app.ingestion.pipeline import run_ingestion


@pytest.fixture
def corpus_client(
    sample_pdf: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fake_embedding_model: EmbeddingModel,
) -> Iterator[TestClient]:
    """Serve the index and its source directory using the fake model."""
    pdfs_dir = sample_pdf.parents[1]
    storage_dir = tmp_path / "index"
    run_ingestion(
        pdfs_dir,
        Settings(storage_dir=storage_dir, chunk_overlap_tokens=20),
        fake_embedding_model,
    )
    (pdfs_dir / "unindexed.pdf").write_bytes(sample_pdf.read_bytes())
    monkeypatch.setenv("PDF_SEARCH_STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("PDF_SEARCH_PDFS_DIR", str(pdfs_dir))
    monkeypatch.setattr(
        lifespan, "create_embedding_model", lambda _: fake_embedding_model
    )
    get_settings.cache_clear()
    try:
        with TestClient(create_app()) as client:
            yield client
    finally:
        get_settings.cache_clear()


def test_documents_list_includes_only_indexed_files(corpus_client: TestClient) -> None:
    response = corpus_client.get("/documents")

    assert response.status_code == 200
    assert response.json()["documents"] == [
        {
            "document_name": "municipal/transport.PDF",
            "chunk_count": 2,
            "source_url": "/documents/pdf?document_name=municipal%2Ftransport.PDF",
        }
    ]


def test_search_links_to_the_exact_pdf_page(corpus_client: TestClient) -> None:
    search = corpus_client.post("/search", json={"query": "piste cyclable", "top_k": 1})
    source_url = search.json()["results"][0]["source_url"]
    pdf = corpus_client.get(source_url.split("#")[0], headers={"Range": "bytes=0-4"})

    assert source_url.endswith("#page=2")
    assert pdf.status_code == 206
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.headers["content-disposition"].startswith("inline")
    assert pdf.content == b"%PDF-"


def test_pdf_route_does_not_serve_files_outside_the_index(
    corpus_client: TestClient,
) -> None:
    response = corpus_client.get(
        "/documents/pdf", params={"document_name": "unindexed.pdf"}
    )

    assert response.status_code == 404
    assert response.json()["error_code"] == "document_not_found"


def test_pdf_link_disappears_when_source_is_removed(
    corpus_client: TestClient, sample_pdf: Path
) -> None:
    sample_pdf.unlink()

    response = corpus_client.get("/documents")

    assert response.json()["documents"][0]["source_url"] is None


def test_documents_list_reports_unavailable_index() -> None:
    response = TestClient(create_app()).get("/documents")

    assert response.status_code == 503
    assert response.json()["error_code"] == "search_unavailable"
