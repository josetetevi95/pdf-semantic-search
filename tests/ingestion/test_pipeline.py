"""Tests for the full ingestion run and the files it writes."""

from pathlib import Path

import pytest

from app.core.config import Settings, get_settings
from app.core.domain.exceptions import IngestionError
from app.core.index.vector_store import VectorStore
from app.core.retrieval.embeddings import EmbeddingModel
from app.ingestion import run_ingestion
from app.ingestion.__main__ import main


def test_ingestion_indexes_nested_pdf_and_skips_unreadable_file(
    sample_pdf: Path, tmp_path: Path, fake_embedding_model: EmbeddingModel
) -> None:
    pdf_dir = sample_pdf.parents[1]
    (pdf_dir / "broken.pdf").write_bytes(b"not a PDF")
    settings = Settings(storage_dir=tmp_path / "index", chunk_size_tokens=64)

    report = run_ingestion(pdf_dir, settings, fake_embedding_model)

    assert report.document_count == 1
    assert report.chunk_count == 2
    assert report.skipped_documents == ("broken.pdf",)
    assert len(VectorStore.load(settings.storage_dir)) == 2


def test_cli_exits_with_an_error_when_no_pdfs_exist(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    exit_code = main([str(tmp_path)])

    assert exit_code != 0
    assert "No PDF files found" in capsys.readouterr().err


def test_unreadable_corpus_keeps_the_existing_index(
    tmp_path: Path, fake_embedding_model: EmbeddingModel, vector_store: VectorStore
) -> None:
    pdf_dir = tmp_path / "pdfs"
    pdf_dir.mkdir()
    (pdf_dir / "broken.pdf").write_bytes(b"not a PDF")
    settings = Settings(storage_dir=tmp_path / "index")
    vector_store.save(settings.storage_dir)

    with pytest.raises(IngestionError, match="No indexable text"):
        run_ingestion(pdf_dir, settings, fake_embedding_model)

    assert VectorStore.load(settings.storage_dir).manifest == vector_store.manifest


def test_ingestion_records_skipped_documents_in_the_manifest(
    sample_pdf: Path, tmp_path: Path, fake_embedding_model: EmbeddingModel
) -> None:
    pdf_dir = sample_pdf.parents[1]
    (pdf_dir / "broken.pdf").write_bytes(b"not a PDF")
    settings = Settings(storage_dir=tmp_path / "index", chunk_size_tokens=64)

    run_ingestion(pdf_dir, settings, fake_embedding_model)

    manifest = VectorStore.load(settings.storage_dir).manifest
    assert manifest.skipped_documents == ("broken.pdf",)


def test_cli_prints_the_error_code_of_a_domain_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    main([str(tmp_path)])

    assert "[ingestion_failed]" in capsys.readouterr().err


def test_cli_exits_with_an_error_when_a_setting_is_invalid(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PDF_SEARCH_CHUNK_OVERLAP_TOKENS", "9999")
    get_settings.cache_clear()
    try:
        exit_code = main([str(tmp_path)])
    finally:
        get_settings.cache_clear()

    assert exit_code != 0
    assert "chunk_overlap_tokens" in capsys.readouterr().err


def test_ingestion_logs_how_many_passages_are_embedded(
    sample_pdf: Path,
    tmp_path: Path,
    fake_embedding_model: EmbeddingModel,
    caplog: pytest.LogCaptureFixture,
) -> None:
    settings = Settings(storage_dir=tmp_path / "index", chunk_size_tokens=64)

    with caplog.at_level("INFO", logger="app.ingestion.pipeline"):
        run_ingestion(sample_pdf.parents[1], settings, fake_embedding_model)

    assert "Embedded 2/2 passage(s)" in caplog.text
