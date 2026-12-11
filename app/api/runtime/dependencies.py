"""FastAPI dependencies that give the routers access to shared resources."""

from typing import Annotated

from fastapi import Depends, Request

from app.core.documents.catalog import DocumentCatalog
from app.core.domain.exceptions import ErrorCode, SearchUnavailableError
from app.core.retrieval.search import SearchService


def get_search_error_code(request: Request) -> ErrorCode | None:
    """Return why search is unavailable, or `None` when it works."""
    state = request.app.state
    if getattr(state, "search_service", None) is not None:
        return None
    # The lifespan records the cause; without it, only the generic code is known.
    return getattr(state, "search_error_code", None) or ErrorCode.SEARCH_UNAVAILABLE


def get_search_service(request: Request) -> SearchService:
    """Return the search service created at startup."""
    error_code = get_search_error_code(request)
    if error_code is not None:
        raise SearchUnavailableError("The search index is unavailable.", error_code)
    return request.app.state.search_service


def get_document_catalog(request: Request) -> DocumentCatalog | None:
    """Return indexed documents if startup initialized the catalog."""
    return getattr(request.app.state, "document_catalog", None)


DocumentCatalogDep = Annotated[DocumentCatalog | None, Depends(get_document_catalog)]
SearchErrorCodeDep = Annotated[ErrorCode | None, Depends(get_search_error_code)]
SearchServiceDep = Annotated[SearchService, Depends(get_search_service)]


def require_document_catalog(
    catalog: DocumentCatalogDep, error_code: SearchErrorCodeDep
) -> DocumentCatalog:
    """Require a loaded corpus, exposing the same startup errors as search."""
    if catalog is None or error_code is not None:
        raise SearchUnavailableError(
            "The document catalog is unavailable.",
            error_code or ErrorCode.SEARCH_UNAVAILABLE,
        )
    return catalog


RequiredDocumentCatalogDep = Annotated[
    DocumentCatalog, Depends(require_document_catalog)
]
