"""Shared fixtures: fake embedding model, small index, API test client."""

import re
import zlib
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.core.domain.models import Chunk, IndexManifest
from app.core.index.vector_store import INDEX_FORMAT_VERSION, VectorStore


class FakeEmbeddingModel:
    """Deterministic stand-in for the real model: no download, no PyTorch.

    Each word is hashed to one coordinate of the vector, so two texts that share
    words get close vectors. That is enough to test ordering and plumbing.
    """

    def __init__(
        self,
        model_name: str = "fake-embedding-model",
        dimension: int = 256,
        max_tokens: int = 128,
        query_prefix: str = "",
        passage_prefix: str = "",
    ) -> None:
        self.model_name = model_name
        self.dimension = dimension
        self.max_tokens = max_tokens
        self.query_prefix = query_prefix
        self.passage_prefix = passage_prefix

    def embed_passages(self, texts: Sequence[str]) -> np.ndarray:
        """Return one unit vector per text, shape `(len(texts), dimension)`."""
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)
        return np.stack([self._embed(text) for text in texts])

    def embed_query(self, text: str) -> np.ndarray:
        """Return one unit vector, shape `(dimension,)`."""
        return self._embed(text)

    def count_tokens(self, text: str) -> int:
        """Count whitespace-separated words."""
        return len(text.split())

    def _embed(self, text: str) -> np.ndarray:
        vector = np.zeros(self.dimension, dtype=np.float32)
        for word in re.findall(r"\w+", text.lower()):
            # crc32 is stable across runs, unlike the built-in hash().
            vector[zlib.crc32(word.encode("utf-8")) % self.dimension] += 1.0
        norm = np.linalg.norm(vector)
        return vector / norm if norm else vector


@pytest.fixture
def make_fake_embedding_model() -> type[FakeEmbeddingModel]:
    """Factory for fake models with custom name, dimension or prefixes."""
    return FakeEmbeddingModel


@pytest.fixture
def fake_embedding_model() -> FakeEmbeddingModel:
    """Fake embedding model with default settings."""
    return FakeEmbeddingModel()


@pytest.fixture
def sample_chunks() -> list[Chunk]:
    """Four French passages from two documents, in index order."""
    return [
        Chunk(
            document_name="budget.pdf",
            page_number=1,
            chunk_index=0,
            text="Le budget de la commune augmente de trois pour cent en 2024.",
        ),
        Chunk(
            document_name="budget.pdf",
            page_number=2,
            chunk_index=1,
            text="La taxe foncière reste stable pour les habitants.",
        ),
        Chunk(
            document_name="transport.pdf",
            page_number=1,
            chunk_index=0,
            text="Le réseau de bus sera étendu vers les quartiers nord.",
        ),
        Chunk(
            document_name="transport.pdf",
            page_number=3,
            chunk_index=1,
            text="Une nouvelle piste cyclable relie la gare au centre-ville.",
        ),
    ]


@pytest.fixture
def sample_manifest(
    sample_chunks: list[Chunk], fake_embedding_model: FakeEmbeddingModel
) -> IndexManifest:
    """Manifest describing `sample_chunks` embedded with the fake model."""
    return IndexManifest(
        format_version=INDEX_FORMAT_VERSION,
        model_name=fake_embedding_model.model_name,
        embedding_dimension=fake_embedding_model.dimension,
        query_prefix=fake_embedding_model.query_prefix,
        passage_prefix=fake_embedding_model.passage_prefix,
        chunk_size_tokens=64,
        chunk_overlap_tokens=8,
        created_at=datetime(2026, 1, 15, 12, 0, tzinfo=UTC),
        document_count=2,
        chunk_count=len(sample_chunks),
    )


@pytest.fixture
def vector_store(
    sample_chunks: list[Chunk],
    sample_manifest: IndexManifest,
    fake_embedding_model: FakeEmbeddingModel,
) -> VectorStore:
    """Small in-memory index over `sample_chunks`, built with the fake model."""
    embeddings = fake_embedding_model.embed_passages(
        [chunk.text for chunk in sample_chunks]
    )
    return VectorStore.build(sample_chunks, embeddings, sample_manifest)


@pytest.fixture
def sample_pdf(tmp_path: Path) -> Path:
    """Two text pages in a nested PDF, with a filename shared by no other fixture."""
    pdf_path = tmp_path / "pdfs" / "municipal" / "transport.PDF"
    pdf_path.parent.mkdir(parents=True)
    writer = PdfWriter()
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    for text in (
        "La commune finance les travaux de la gare.",
        "Une piste cyclable relie la gare au centre-ville.",
    ):
        page = writer.add_blank_page(width=200, height=200)
        page[NameObject("/Resources")] = DictionaryObject(
            {
                NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
            }
        )
        contents = DecodedStreamObject()
        contents.set_data(f"BT /F1 12 Tf 10 100 Td ({text}) Tj ET".encode("ascii"))
        page.replace_contents(contents)
    writer.write(pdf_path)
    return pdf_path
