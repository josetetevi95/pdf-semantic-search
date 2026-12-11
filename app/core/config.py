"""Application settings read from the environment (prefix `PDF_SEARCH_`)."""

from functools import lru_cache
from pathlib import Path
from typing import Self

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Every setting has a default, so the project runs without configuration.

    An impossible value (a batch of zero texts, an overlap larger than the chunk)
    is rejected here, when the settings are read, with the name of the field.
    """

    model_config = SettingsConfigDict(env_prefix="PDF_SEARCH_")

    storage_dir: Path = Path("storage")
    pdfs_dir: Path = Path("data/pdfs")

    embedding_model_name: str = "intfloat/multilingual-e5-small"
    query_prefix: str = "query: "
    passage_prefix: str = "passage: "
    embedding_batch_size: int = Field(default=32, ge=1)

    chunk_size_tokens: int = Field(default=256, ge=1)
    chunk_overlap_tokens: int = Field(default=40, ge=0)

    default_top_k: int = Field(default=5, ge=1)
    max_top_k: int = Field(default=50, ge=1)

    @model_validator(mode="after")
    def check_overlap_is_smaller_than_chunk(self) -> Self:
        """Reject an overlap that would stop the chunks from moving forward."""
        if self.chunk_overlap_tokens >= self.chunk_size_tokens:
            raise ValueError(
                f"chunk_overlap_tokens ({self.chunk_overlap_tokens}) must be smaller "
                f"than chunk_size_tokens ({self.chunk_size_tokens})"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    """Return the settings, read once per process."""
    return Settings()
