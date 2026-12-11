"""End-to-end test with the real model: ingest a sample PDF, then search it."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.core.config import get_settings
from app.ingestion.__main__ import main


@pytest.mark.slow
def test_cli_builds_the_index_served_by_the_api(
    sample_pdf: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PDF_SEARCH_STORAGE_DIR", str(tmp_path / "index"))
    get_settings.cache_clear()
    try:
        assert main([str(sample_pdf.parents[1])]) == 0

        with TestClient(create_app()) as client:
            health = client.get("/health")
            search = client.post(
                "/search", json={"query": "piste cyclable", "top_k": 1}
            )

        assert health.status_code == 200
        assert health.json()["chunk_count"] == 2
        assert search.status_code == 200
        result = search.json()["results"][0]
        assert result["document_name"] == "municipal/transport.PDF"
        assert result["page_number"] == 2
        assert result["chunk_index"] == 1
        assert "piste cyclable" in result["text"]
    finally:
        get_settings.cache_clear()
