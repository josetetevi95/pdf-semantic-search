"""Tests for startup failures: missing index, model mismatch."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.core.config import get_settings
from app.core.index.vector_store import VectorStore


def test_missing_index_keeps_api_up_with_search_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PDF_SEARCH_STORAGE_DIR", str(tmp_path))
    get_settings.cache_clear()
    try:
        with TestClient(create_app()) as client:
            health = client.get("/health")
            search = client.post("/search", json={"query": "transport"})

        assert health.status_code == 503
        assert health.json() == {
            "status": "unavailable",
            "index_loaded": False,
            "chunk_count": 0,
            "error_code": "index_not_found",
        }
        assert search.status_code == 503
        assert search.json()["error_code"] == "index_not_found"
    finally:
        get_settings.cache_clear()


def test_corrupted_index_keeps_api_up_and_reports_the_cause(
    vector_store: VectorStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    vector_store.save(tmp_path)
    (tmp_path / "manifest.json").write_text("{ not json", encoding="utf-8")
    monkeypatch.setenv("PDF_SEARCH_STORAGE_DIR", str(tmp_path))
    get_settings.cache_clear()
    try:
        with TestClient(create_app()) as client:
            health = client.get("/health")
            search = client.post("/search", json={"query": "transport"})

        assert health.status_code == 503
        assert health.json()["error_code"] == "index_corrupted"
        assert search.status_code == 503
        assert search.json()["error_code"] == "index_corrupted"
    finally:
        get_settings.cache_clear()
