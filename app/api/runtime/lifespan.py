"""Startup and shutdown of the API."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import get_settings
from app.core.documents.catalog import DocumentCatalog
from app.core.domain.exceptions import ErrorCode, PdfSemanticSearchError
from app.core.index.vector_store import VectorStore
from app.core.retrieval.embeddings import create_embedding_model
from app.core.retrieval.search import SearchService

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Load the embedding model and the index once, before serving requests."""
    app.state.search_service = None
    app.state.index_chunk_count = 0
    app.state.search_error_code = None
    app.state.document_catalog = None
    settings = get_settings()
    try:
        store = VectorStore.load(settings.storage_dir)
        app.state.search_service = SearchService(
            create_embedding_model(settings), store
        )
        app.state.index_chunk_count = len(store)
        app.state.document_catalog = DocumentCatalog(
            store.count_documents(), settings.pdfs_dir
        )
    except (PdfSemanticSearchError, OSError) as error:
        # Kept for `/health` and for the 503 answers, so a client learns the cause.
        app.state.search_error_code = (
            error.error_code
            if isinstance(error, PdfSemanticSearchError)
            else ErrorCode.SEARCH_UNAVAILABLE
        )
        logger.warning(
            "Search is unavailable at startup (%s): %s",
            app.state.search_error_code,
            error,
        )
    yield
