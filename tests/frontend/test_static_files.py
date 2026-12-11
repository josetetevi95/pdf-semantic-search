"""Tests that the API serves the built frontend page and its assets."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.api.runtime.dependencies import require_document_catalog
from app.core.documents.catalog import DocumentCatalog


def test_api_serves_the_default_frontend_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    frontend = Path("app/frontend/dist")
    frontend.mkdir(parents=True)
    (frontend / "index.html").write_text("<title>Built frontend</title>")
    client = TestClient(create_app())

    page = client.get("/")

    assert page.status_code == 200
    assert "Built frontend" in page.text


def test_api_serves_frontend_build_from_the_same_origin(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text('<script src="/assets/index.js"></script>')
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "index.js").write_text("console.log('search')")
    client = TestClient(create_app(frontend_dir=tmp_path))

    page = client.get("/")
    asset = client.get("/assets/index.js")

    assert page.status_code == 200
    assert "/assets/index.js" in page.text
    assert asset.status_code == 200
    assert "console.log" in asset.text


def test_api_routes_take_priority_over_frontend_files(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<title>search</title>")
    client = TestClient(create_app(frontend_dir=tmp_path))

    health = client.get("/health")
    openapi_docs = client.get("/docs")

    assert health.json()["status"] == "unavailable"
    assert openapi_docs.status_code == 200
    assert "swagger" in openapi_docs.text.lower()


def test_api_starts_without_a_frontend_build(tmp_path: Path) -> None:
    client = TestClient(create_app(frontend_dir=tmp_path / "missing"))

    assert client.get("/").status_code == 404
    assert client.get("/health").status_code == 503


def test_corpus_and_navigation_not_found_use_the_frontend(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<title>search application</title>")
    client = TestClient(create_app(frontend_dir=tmp_path))

    corpus = client.get("/corpus")
    missing = client.get("/missing-page", headers={"Accept": "text/html"})
    asset = client.get("/assets/missing.js")

    assert corpus.status_code == 200
    assert "search application" in corpus.text
    assert client.get("/corpus/", follow_redirects=False).status_code == 200
    assert client.head("/corpus").status_code == 200
    assert missing.status_code == 404
    assert "search application" in missing.text
    assert asset.status_code == 404
    assert asset.json() == {"detail": "Not Found"}


def test_pdf_navigation_gets_an_error_page_but_api_clients_receive_json(
    tmp_path: Path,
) -> None:
    (tmp_path / "index.html").write_text("<html><head></head><body></body></html>")
    app = create_app(frontend_dir=tmp_path)
    client = TestClient(app)
    url = "/documents/pdf?document_name=missing.pdf"

    navigation = client.get(url, headers={"Accept": "text/html"})
    api = client.get(url)

    assert navigation.status_code == api.status_code == 503
    assert navigation.headers["content-type"].startswith("text/html")
    assert navigation.headers["cache-control"] == "no-store"
    assert 'name="pdf-search-error" content="503"' in navigation.text
    assert api.json()["error_code"] == "search_unavailable"

    app.dependency_overrides[require_document_catalog] = lambda: DocumentCatalog(
        {}, tmp_path
    )
    missing = client.get(url, headers={"Accept": "text/html"})
    assert missing.status_code == 404
    assert 'name="pdf-search-error" content="404"' in missing.text
    assert client.get(url).json()["error_code"] == "document_not_found"

    invalid = client.get("/documents/pdf", headers={"Accept": "text/html"})
    invalid_api = client.get("/documents/pdf")
    assert invalid.status_code == invalid_api.status_code == 422
    assert 'name="pdf-search-error" content="422"' in invalid.text
    assert invalid_api.json()["detail"][0]["loc"] == ["query", "document_name"]


def test_unexpected_navigation_error_keeps_the_500_status(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<html><head></head><body></body></html>")
    app = create_app(frontend_dir=tmp_path)

    def broken_catalog() -> DocumentCatalog:
        raise RuntimeError("private diagnostic detail")

    app.dependency_overrides[require_document_catalog] = broken_catalog
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get(
            "/documents/pdf?document_name=missing.pdf", headers={"Accept": "text/html"}
        )

    assert response.status_code == 500
    assert 'name="pdf-search-error" content="500"' in response.text
    assert "private diagnostic detail" not in response.text
