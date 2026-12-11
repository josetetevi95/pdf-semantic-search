"""Response schema for the indexed corpus."""

from pydantic import BaseModel


class DocumentItem(BaseModel):
    """An indexed document, with a link when its source is available."""

    document_name: str
    chunk_count: int
    source_url: str | None


class DocumentListResponse(BaseModel):
    """Documents represented in the loaded index."""

    documents: list[DocumentItem]
