"""Schema of the error responses."""

from typing import Literal

from pydantic import BaseModel

from app.core.domain.exceptions import ErrorCode


class ErrorResponse(BaseModel):
    """Why a request failed: a stable code for programs, a message for people."""

    detail: str
    error_code: ErrorCode | Literal["internal_error"]
