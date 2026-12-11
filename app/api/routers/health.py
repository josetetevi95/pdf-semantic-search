"""`GET /health`: reports whether the index is loaded, and why not otherwise."""

from fastapi import APIRouter, Request, Response, status

from app.api.runtime.dependencies import SearchErrorCodeDep
from app.api.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", responses={503: {"model": HealthResponse}})
def get_health(
    request: Request, response: Response, error_code: SearchErrorCodeDep
) -> HealthResponse:
    """Report the state of the index."""
    if error_code is not None:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return HealthResponse(
            status="unavailable",
            index_loaded=False,
            chunk_count=0,
            error_code=error_code,
        )
    return HealthResponse(
        status="ok", index_loaded=True, chunk_count=request.app.state.index_chunk_count
    )
