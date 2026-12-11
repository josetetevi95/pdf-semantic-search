"""Request and response schemas of the API."""

from app.api.schemas.documents import DocumentItem, DocumentListResponse
from app.api.schemas.error import ErrorResponse
from app.api.schemas.health import HealthResponse
from app.api.schemas.search import (
    SearchRequest,
    SearchResponse,
    SearchResultItem,
)

__all__ = [
    "DocumentItem",
    "DocumentListResponse",
    "ErrorResponse",
    "HealthResponse",
    "SearchRequest",
    "SearchResponse",
    "SearchResultItem",
]
