"""Core data structures shared by ingestion and search."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class Chunk(BaseModel):
    """A passage of text and where it comes from."""

    model_config = ConfigDict(frozen=True)

    document_name: str
    page_number: int = Field(ge=1)
    chunk_index: int = Field(ge=0)
    text: str

    @property
    def chunk_id(self) -> str:
        """Stable identifier, e.g. `report_2023.pdf#p12-c57`."""
        return f"{self.document_name}#p{self.page_number - 1}-c{self.chunk_index}"


class SearchResult(BaseModel):
    """A chunk returned by a search, with its similarity score."""

    model_config = ConfigDict(frozen=True)

    chunk: Chunk
    score: float


class IndexManifest(BaseModel):
    """Describes how an index was built, to detect incompatible settings."""

    model_config = ConfigDict(frozen=True)

    format_version: int
    model_name: str
    embedding_dimension: int
    query_prefix: str
    passage_prefix: str
    chunk_size_tokens: int
    chunk_overlap_tokens: int
    created_at: datetime
    document_count: int
    chunk_count: int
