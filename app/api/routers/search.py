"""`POST /search`: returns the passages most relevant to a question."""

from fastapi import APIRouter, Request

from app.api.routers.documents import build_source_url
from app.api.runtime.dependencies import DocumentCatalogDep, SearchServiceDep
from app.api.schemas import (
    ErrorResponse,
    SearchRequest,
    SearchResponse,
    SearchResultItem,
)

router = APIRouter(tags=["search"])


@router.post("/search", responses={503: {"model": ErrorResponse}})
def search(
    request: Request,
    search_request: SearchRequest,
    search_service: SearchServiceDep,
    catalog: DocumentCatalogDep,
) -> SearchResponse:
    """Search the indexed passages."""
    results = search_service.search(search_request.query, search_request.top_k)
    return SearchResponse(
        query=search_request.query,
        results=[
            SearchResultItem(
                document_name=result.chunk.document_name,
                page_number=result.chunk.page_number,
                chunk_index=result.chunk.chunk_index,
                score=result.score,
                text=result.chunk.text,
                source_url=build_source_url(
                    request,
                    catalog,
                    result.chunk.document_name,
                    result.chunk.page_number,
                ),
            )
            for result in results
        ],
    )
