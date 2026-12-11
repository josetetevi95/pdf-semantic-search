"""FAISS index and chunk metadata: build, save, load and query."""

import hashlib
import json
import os
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Self

import numpy as np
from pydantic import TypeAdapter, ValidationError

from app.core.domain.exceptions import IndexCorruptedError, IndexNotFoundError
from app.core.domain.models import Chunk, IndexManifest, SearchResult
from app.core.index.faiss_compat import faiss

INDEX_FILE_NAME = "index.faiss"
METADATA_FILE_NAME = "metadata.json"
MANIFEST_FILE_NAME = "manifest.json"

# Bump when the layout of the files in the storage directory changes.
INDEX_FORMAT_VERSION = 2

_CHUNK_LIST_ADAPTER = TypeAdapter(list[Chunk])


class VectorStore:
    """Exact cosine search over the chunk embeddings.

    Row `i` of the FAISS index is the embedding of `chunks[i]`. Embeddings must be
    L2-normalized: the index computes an inner product, which is the cosine
    similarity only for unit vectors.
    """

    manifest: IndexManifest

    def __init__(
        self, index: faiss.Index, chunks: Sequence[Chunk], manifest: IndexManifest
    ) -> None:
        """Wrap an existing index. Prefer `build` or `load`."""
        self._index = index
        self._chunks = list(chunks)
        self.manifest = manifest

    @classmethod
    def build(
        cls,
        chunks: Sequence[Chunk],
        embeddings: np.ndarray,
        manifest: IndexManifest,
    ) -> Self:
        """Create a store from chunks and their embeddings, in the same order.

        Raises:
            ValueError: The chunks, the embeddings and the manifest disagree on
                the number of chunks or on the embedding dimension.
        """
        _require_matching_build_inputs(chunks, embeddings, manifest)

        index = faiss.IndexFlatIP(manifest.embedding_dimension)
        index.add(np.ascontiguousarray(embeddings, dtype=np.float32))
        return cls(index, chunks, manifest)

    @classmethod
    def load(cls, storage_dir: Path) -> Self:
        """Load a store from disk.

        Raises:
            IndexNotFoundError: A file is missing.
            IndexCorruptedError: A file is unreadable, or the files do not agree
                with each other.
        """
        _require_index_files(storage_dir)

        manifest = _read_manifest(storage_dir / MANIFEST_FILE_NAME)
        chunks = _read_chunks(storage_dir / METADATA_FILE_NAME)
        index = _read_faiss_index(storage_dir / INDEX_FILE_NAME)
        _require_consistent_files(storage_dir, index, chunks, manifest)
        # Checked after the files are read: a file replaced by a running ingestion
        # between the two steps then fails the check instead of slipping through.
        _require_matching_checksums(storage_dir, manifest)

        return cls(index, chunks, manifest)

    def save(self, storage_dir: Path) -> None:
        """Write the index, the metadata and the manifest atomically.

        Each file is written under a temporary name, then renamed. The manifest
        goes last, so a reader never finds a manifest describing files that are
        not fully written yet. It records the SHA-256 of the two other files,
        which is how `load` detects files left over from another save; `manifest`
        is updated with these checksums.
        """
        storage_dir.mkdir(parents=True, exist_ok=True)
        metadata_json = json.dumps(
            [chunk.model_dump() for chunk in self._chunks],
            ensure_ascii=False,
            indent=2,
        )

        _write_atomically(
            storage_dir / INDEX_FILE_NAME,
            lambda path: faiss.write_index(self._index, str(path)),
        )
        _write_atomically(
            storage_dir / METADATA_FILE_NAME,
            lambda path: path.write_text(metadata_json, encoding="utf-8"),
        )
        self.manifest = self.manifest.model_copy(
            update={
                "index_sha256": _hash_file(storage_dir / INDEX_FILE_NAME),
                "metadata_sha256": _hash_file(storage_dir / METADATA_FILE_NAME),
            }
        )
        manifest_json = self.manifest.model_dump_json(indent=2)
        _write_atomically(
            storage_dir / MANIFEST_FILE_NAME,
            lambda path: path.write_text(manifest_json, encoding="utf-8"),
        )

    def search(self, query_embedding: np.ndarray, top_k: int) -> list[SearchResult]:
        """Return the `top_k` closest chunks, best score first.

        The score is the cosine similarity, between -1 and 1. Fewer than `top_k`
        results come back when the store holds fewer chunks.

        Raises:
            ValueError: `top_k` is below 1, or the query has the wrong dimension.
        """
        if top_k < 1:
            raise ValueError(f"top_k must be at least 1, got {top_k}")
        if query_embedding.size != self._index.d:
            raise ValueError(
                f"query embedding has {query_embedding.size} values, "
                f"the index expects {self._index.d}"
            )

        # FAISS pads missing results with the row id -1, so never ask for more
        # results than there are vectors.
        result_count = min(top_k, len(self))
        if result_count == 0:
            return []

        queries = np.ascontiguousarray(query_embedding, dtype=np.float32).reshape(1, -1)
        scores, row_ids = self._index.search(queries, result_count)
        return [
            SearchResult(chunk=self._chunks[row_id], score=float(score))
            for score, row_id in zip(scores[0], row_ids[0], strict=True)
            if row_id != -1
        ]

    def __len__(self) -> int:
        """Return the number of indexed chunks."""
        return self._index.ntotal

    def count_documents(self) -> dict[str, int]:
        """Return indexed passage counts grouped by document name."""
        return dict(Counter(chunk.document_name for chunk in self._chunks))


def _require_matching_build_inputs(
    chunks: Sequence[Chunk], embeddings: np.ndarray, manifest: IndexManifest
) -> None:
    """Raise `ValueError` unless chunks, embeddings and manifest agree."""
    if embeddings.ndim != 2:
        raise ValueError(
            f"embeddings must be a 2D array, got {embeddings.ndim} dimension(s)"
        )
    embedding_count, dimension = embeddings.shape
    if embedding_count != len(chunks):
        raise ValueError(f"got {len(chunks)} chunks but {embedding_count} embeddings")
    if embedding_count != manifest.chunk_count:
        raise ValueError(
            f"manifest declares {manifest.chunk_count} chunks, got {embedding_count}"
        )
    if dimension != manifest.embedding_dimension:
        raise ValueError(
            f"manifest declares dimension {manifest.embedding_dimension}, "
            f"got {dimension}"
        )


def _require_index_files(storage_dir: Path) -> None:
    """Raise `IndexNotFoundError` unless the three index files exist."""
    file_names = (INDEX_FILE_NAME, METADATA_FILE_NAME, MANIFEST_FILE_NAME)
    missing = [name for name in file_names if not (storage_dir / name).is_file()]
    if missing:
        raise IndexNotFoundError(
            f"no usable index in '{storage_dir}': missing {', '.join(missing)}. "
            "Run the ingestion first."
        )


def _read_manifest(path: Path) -> IndexManifest:
    """Read the manifest and check that its format is the one this code writes."""
    try:
        manifest = IndexManifest.model_validate_json(path.read_text(encoding="utf-8"))
    except (ValidationError, UnicodeDecodeError, OSError) as error:
        raise IndexCorruptedError(f"invalid manifest '{path}': {error}") from error

    if manifest.format_version != INDEX_FORMAT_VERSION:
        raise IndexCorruptedError(
            f"unsupported index format {manifest.format_version} in '{path}', "
            f"expected {INDEX_FORMAT_VERSION}. Run the ingestion again."
        )
    return manifest


def _read_chunks(path: Path) -> list[Chunk]:
    """Read the chunk metadata, in index order."""
    try:
        return _CHUNK_LIST_ADAPTER.validate_json(path.read_text(encoding="utf-8"))
    except (ValidationError, UnicodeDecodeError, OSError) as error:
        raise IndexCorruptedError(f"invalid metadata '{path}': {error}") from error


def _read_faiss_index(path: Path) -> faiss.Index:
    """Read the FAISS index file."""
    try:
        return faiss.read_index(str(path))
    except RuntimeError as error:
        raise IndexCorruptedError(
            f"unreadable FAISS index '{path}': {error}"
        ) from error


def _require_consistent_files(
    storage_dir: Path,
    index: faiss.Index,
    chunks: Sequence[Chunk],
    manifest: IndexManifest,
) -> None:
    """Raise `IndexCorruptedError` unless the three files describe the same index."""
    if not index.ntotal == len(chunks) == manifest.chunk_count:
        raise IndexCorruptedError(
            f"index files in '{storage_dir}' disagree: {index.ntotal} vectors, "
            f"{len(chunks)} chunks, manifest declares {manifest.chunk_count}"
        )
    if index.d != manifest.embedding_dimension:
        raise IndexCorruptedError(
            f"index files in '{storage_dir}' disagree: vectors have dimension "
            f"{index.d}, manifest declares {manifest.embedding_dimension}"
        )


def _require_matching_checksums(storage_dir: Path, manifest: IndexManifest) -> None:
    """Raise `IndexCorruptedError` unless both files are the ones the manifest names.

    Two ingestion runs can produce the same number of chunks. Without this check,
    the vectors of one run would be paired with the texts of the other, and a
    search would return the wrong passages without any error.
    """
    expected_checksums = {
        INDEX_FILE_NAME: manifest.index_sha256,
        METADATA_FILE_NAME: manifest.metadata_sha256,
    }
    for file_name, expected_checksum in expected_checksums.items():
        if _hash_file(storage_dir / file_name) != expected_checksum:
            raise IndexCorruptedError(
                f"'{file_name}' in '{storage_dir}' does not match its checksum in "
                f"'{MANIFEST_FILE_NAME}': the index files come from different "
                "ingestion runs, or one was modified. Run the ingestion again."
            )


def _hash_file(path: Path) -> str:
    """Return the SHA-256 of a file as hexadecimal text."""
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def _write_atomically(path: Path, write: Callable[[Path], object]) -> None:
    """Write to a temporary file next to `path`, then rename it over `path`.

    The rename is atomic on the same filesystem: readers see either the old file
    or the new one, never a partial write.
    """
    temporary_path = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        write(temporary_path)
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)
