"""Schemas for `POST /search`."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import get_settings


def _default_top_k() -> int:
    settings = get_settings()
    return min(settings.default_top_k, settings.max_top_k)


class SearchRequest(BaseModel):
    """A question and the number of passages wanted."""

    model_config = ConfigDict(str_strip_whitespace=True)

    query: str = Field(min_length=1)
    # The default and the maximum come from the settings, so they are read when
    # a request is validated, not when this module is imported.
    top_k: int = Field(default_factory=_default_top_k, ge=1, strict=True)

    @field_validator("top_k")
    @classmethod
    def check_top_k_maximum(cls, top_k: int) -> int:
        """Reject a `top_k` above the configured maximum."""
        max_top_k = get_settings().max_top_k
        if top_k > max_top_k:
            raise ValueError(f"top_k must be at most {max_top_k}")
        return top_k


class SearchResultItem(BaseModel):
    """One passage, with its source and similarity score."""

    document_name: str
    page_number: int
    chunk_index: int
    score: float
    text: str
    source_url: str | None = None


class SearchResponse(BaseModel):
    """The passages most relevant to the query, best score first."""

    query: str
    results: list[SearchResultItem]
