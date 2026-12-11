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
    # Documents left out of the index (unreadable, or without usable text).
    # Absent from manifests written before this field existed.
    skipped_documents: tuple[str, ...] = ()
    # SHA-256 of `index.faiss` and `metadata.json`, filled in when the index is
    # saved. They tie the three files to one save: see `VectorStore.load`.
    index_sha256: str | None = None
    metadata_sha256: str | None = None
