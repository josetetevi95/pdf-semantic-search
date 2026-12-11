"""Schemas for `GET /health`."""

from typing import Literal

from pydantic import BaseModel

from app.core.domain.exceptions import ErrorCode


class HealthResponse(BaseModel):
    """Whether the API can answer searches, and why not when it cannot."""

    status: Literal["ok", "unavailable"]
    index_loaded: bool
    chunk_count: int
    error_code: ErrorCode | None = None
