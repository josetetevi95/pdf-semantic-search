"""Register HTTP exception handlers and construct JSON error responses."""

import logging
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException

from app.api.errors import ERROR_HEADERS
from app.api.errors.pages import PDF_PATH, render_error_page
from app.api.schemas import ErrorResponse
from app.core.domain.exceptions import (
    DocumentNotFoundError,
    EmbeddingModelError,
    PdfSemanticSearchError,
    SearchUnavailableError,
)

logger = logging.getLogger(__name__)

SEARCH_UNAVAILABLE_DETAIL = "Search is temporarily unavailable."


def _json_error(status_code: int, body: ErrorResponse) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(mode="json"),
        headers=ERROR_HEADERS,
    )


def register_exception_handlers(app: FastAPI, index: Path) -> None:
    """Keep JSON errors stable and render error pages for browser navigation."""

    async def handle_search_unavailable(
        request: Request, error: PdfSemanticSearchError
    ) -> Response:
        if isinstance(error, EmbeddingModelError):
            logger.error("Search failed for %s: %s", request.url.path, error)
        code = status.HTTP_503_SERVICE_UNAVAILABLE
        if request.url.path == PDF_PATH:
            page = await render_error_page(request, index, code)
            if page is not None:
                return page
        return _json_error(
            code,
            ErrorResponse(
                detail=SEARCH_UNAVAILABLE_DETAIL, error_code=error.error_code
            ),
        )

    async def handle_document_not_found(
        request: Request, error: DocumentNotFoundError
    ) -> Response:
        code = status.HTTP_404_NOT_FOUND
        page = await render_error_page(request, index, code)
        return (
            page
            if page is not None
            else _json_error(
                code, ErrorResponse(detail=str(error), error_code=error.error_code)
            )
        )

    async def handle_http_error(request: Request, error: HTTPException) -> Response:
        if error.status_code == status.HTTP_404_NOT_FOUND:
            page = await render_error_page(request, index, error.status_code)
            if page is not None:
                return page
        return await http_exception_handler(request, error)

    async def handle_validation_error(
        request: Request, error: RequestValidationError
    ) -> Response:
        if request.url.path == PDF_PATH:
            page = await render_error_page(request, index, 422)
            if page is not None:
                return page
        return await request_validation_exception_handler(request, error)

    async def handle_unexpected_error(request: Request, _error: Exception) -> Response:
        # Starlette re-raises after sending the response for server-side logging.
        code = status.HTTP_500_INTERNAL_SERVER_ERROR
        page = await render_error_page(request, index, code)
        return (
            page
            if page is not None
            else _json_error(
                code,
                ErrorResponse(
                    detail="The server could not complete the request.",
                    error_code="internal_error",
                ),
            )
        )

    app.add_exception_handler(SearchUnavailableError, handle_search_unavailable)
    app.add_exception_handler(EmbeddingModelError, handle_search_unavailable)
    app.add_exception_handler(DocumentNotFoundError, handle_document_not_found)
    app.add_exception_handler(HTTPException, handle_http_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(Exception, handle_unexpected_error)
