"""Routes for browsing indexed documents and opening their local PDF sources."""

from pathlib import Path
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request
from fastapi.responses import FileResponse

from app.api.runtime.dependencies import RequiredDocumentCatalogDep
from app.api.schemas import (
    DocumentItem,
    DocumentListResponse,
    ErrorResponse,
)
from app.core.documents.catalog import DocumentCatalog
from app.core.domain.exceptions import DocumentNotFoundError

router = APIRouter(prefix="/documents", tags=["documents"])


def build_source_url(
    request: Request,
    catalog: DocumentCatalog | None,
    document_name: str,
    page_number: int | None = None,
) -> str | None:
    """Link to an existing same-origin source, optionally opened on a specific page."""
    if catalog is None or catalog.find_source(document_name) is None:
        return None
    path = request.url_for("get_source_pdf").path
    query = urlencode({"document_name": document_name})
    page = f"#page={page_number}" if page_number is not None else ""
    return f"{path}?{query}{page}"


@router.get("", responses={503: {"model": ErrorResponse}})
def list_documents(
    request: Request, catalog: RequiredDocumentCatalogDep
) -> DocumentListResponse:
    """List indexed documents, passage counts and available sources."""
    return DocumentListResponse(
        documents=[
            DocumentItem(
                document_name=name,
                chunk_count=count,
                source_url=build_source_url(request, catalog, name),
            )
            for name, count in catalog.chunk_counts.items()
        ]
    )


@router.get(
    "/pdf",
    response_class=FileResponse,
    responses={
        200: {"content": {"application/pdf": {}}},
        206: {"content": {"application/pdf": {}}},
        404: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def get_source_pdf(
    document_name: Annotated[str, Query(min_length=1)],
    catalog: RequiredDocumentCatalogDep,
) -> FileResponse:
    """Serve the indexed document in a browser PDF viewer."""
    path = catalog.find_source(document_name)
    if path is None:
        raise DocumentNotFoundError("The indexed source PDF is unavailable.")
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=Path(document_name).name,
        content_disposition_type="inline",
        headers={"X-Content-Type-Options": "nosniff"},
    )
