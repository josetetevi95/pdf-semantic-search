"""Orchestrates ingestion: read, clean, chunk, embed, persist."""

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from app.core.config import Settings
from app.core.documents.catalog import get_document_name, list_pdf_files
from app.core.domain.exceptions import IngestionError, PdfReadError
from app.core.domain.models import Chunk, IndexManifest
from app.core.index.vector_store import INDEX_FORMAT_VERSION, VectorStore
from app.core.retrieval.embeddings import EmbeddingModel, create_embedding_model
from app.ingestion.preprocessing.chunking import split_text
from app.ingestion.preprocessing.pdf_reader import PageText, read_pdf_pages
from app.ingestion.preprocessing.text_cleaning import (
    clean_text,
    remove_repeated_lines,
)

logger = logging.getLogger(__name__)

# Passages embedded between two progress messages: a few seconds of work on CPU.
_EMBEDDING_PROGRESS_STEP = 256


@dataclass(frozen=True)
class IngestionReport:
    """What an ingestion run produced."""

    document_count: int
    chunk_count: int
    skipped_documents: tuple[str, ...]


def run_ingestion(
    pdf_dir: Path,
    settings: Settings,
    embedding_model: EmbeddingModel | None = None,
) -> IngestionReport:
    """Build the index from the PDFs in `pdf_dir` and write it to storage."""
    pdf_files = list_pdf_files(pdf_dir)
    if not pdf_files:
        raise IngestionError(f"No PDF files found in {pdf_dir}.")

    model = (
        embedding_model
        if embedding_model is not None
        else create_embedding_model(settings)
    )
    chunk_size = min(settings.chunk_size_tokens, model.max_tokens)
    overlap = settings.chunk_overlap_tokens
    if not 0 <= overlap < chunk_size:
        raise IngestionError(
            "Chunk overlap must be smaller than the effective token budget."
        )

    chunks: list[Chunk] = []
    skipped_documents: list[str] = []
    for pdf_path in pdf_files:
        name = get_document_name(pdf_path, pdf_dir)
        try:
            pages = read_pdf_pages(pdf_path, name)
        except PdfReadError as error:
            skipped_documents.append(name)
            logger.warning("Skipping %s: %s", name, error)
            continue

        document_chunks = _chunk_document(pages, model, chunk_size, overlap)
        if not document_chunks:
            skipped_documents.append(name)
            logger.warning(
                "Skipping %s: no usable text across %d page(s)", name, len(pages)
            )
            continue

        pages_with_passages = {chunk.page_number for chunk in document_chunks}
        logger.info(
            "%s: %d page(s), %d without passages, %d passage(s)",
            name,
            len(pages),
            len(pages) - len(pages_with_passages),
            len(document_chunks),
        )
        chunks.extend(document_chunks)

    if not chunks:
        raise IngestionError("No indexable text found. The existing index was kept.")

    document_count = len(pdf_files) - len(skipped_documents)
    manifest = IndexManifest(
        format_version=INDEX_FORMAT_VERSION,
        model_name=model.model_name,
        embedding_dimension=model.dimension,
        query_prefix=model.query_prefix,
        passage_prefix=model.passage_prefix,
        chunk_size_tokens=chunk_size,
        chunk_overlap_tokens=overlap,
        created_at=datetime.now(UTC),
        document_count=document_count,
        chunk_count=len(chunks),
        skipped_documents=tuple(skipped_documents),
    )
    embeddings = _embed_chunks(chunks, model)
    VectorStore.build(chunks, embeddings, manifest).save(settings.storage_dir)
    return IngestionReport(document_count, len(chunks), tuple(skipped_documents))


def _chunk_document(
    pages: Sequence[PageText],
    model: EmbeddingModel,
    chunk_size: int,
    overlap: int,
) -> list[Chunk]:
    """Clean the pages of one document and split them into passages.

    A passage never spans two pages. `chunk_index` counts the passages of the
    whole document, from 0.
    """
    chunks: list[Chunk] = []
    cleaned_pages = remove_repeated_lines([page.text for page in pages])
    for page, page_text in zip(pages, cleaned_pages, strict=True):
        passages = split_text(
            clean_text(page_text), model.count_tokens, chunk_size, overlap
        )
        # A passage without any letter is a stray page number or a rule line.
        passages = [passage for passage in passages if any(map(str.isalpha, passage))]
        chunks.extend(
            Chunk(
                document_name=page.document_name,
                page_number=page.page_number,
                chunk_index=index,
                text=text,
            )
            for index, text in enumerate(passages, start=len(chunks))
        )
    return chunks


def _embed_chunks(chunks: Sequence[Chunk], model: EmbeddingModel) -> np.ndarray:
    """Embed the passages slice by slice, reporting progress after each slice.

    Embedding is the slow step on CPU: without these messages a large corpus
    would run for minutes with nothing on screen.
    """
    slices = []
    for start in range(0, len(chunks), _EMBEDDING_PROGRESS_STEP):
        batch = chunks[start : start + _EMBEDDING_PROGRESS_STEP]
        slices.append(model.embed_passages([chunk.text for chunk in batch]))
        logger.info("Embedded %d/%d passage(s)", start + len(batch), len(chunks))
    return np.concatenate(slices)
