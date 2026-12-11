"""Tests for saving, loading and querying the vector store."""

from pathlib import Path

import numpy as np
import pytest

from app.core.domain.exceptions import IndexCorruptedError, IndexNotFoundError
from app.core.domain.models import Chunk, IndexManifest
from app.core.index.vector_store import (
    INDEX_FILE_NAME,
    MANIFEST_FILE_NAME,
    METADATA_FILE_NAME,
    VectorStore,
)
from app.core.retrieval.embeddings import EmbeddingModel


def test_len_returns_number_of_chunks(
    vector_store: VectorStore, sample_chunks: list[Chunk]
) -> None:
    assert len(vector_store) == len(sample_chunks)


def test_search_returns_identical_chunk_first_with_score_one(
    vector_store: VectorStore,
    sample_chunks: list[Chunk],
    fake_embedding_model: EmbeddingModel,
) -> None:
    bus_chunk = sample_chunks[2]
    query_embedding = fake_embedding_model.embed_query(bus_chunk.text)

    results = vector_store.search(query_embedding, top_k=1)

    assert results[0].chunk == bus_chunk
    assert results[0].score == pytest.approx(1.0)


def test_search_orders_results_by_decreasing_score(
    vector_store: VectorStore,
    sample_chunks: list[Chunk],
    fake_embedding_model: EmbeddingModel,
) -> None:
    bus_chunk = sample_chunks[2]
    query_embedding = fake_embedding_model.embed_query("extension du réseau de bus")

    results = vector_store.search(query_embedding, top_k=4)

    scores = [result.score for result in results]
    assert scores == sorted(scores, reverse=True)
    assert results[0].chunk == bus_chunk


def test_search_limits_results_to_top_k(
    vector_store: VectorStore, fake_embedding_model: EmbeddingModel
) -> None:
    query_embedding = fake_embedding_model.embed_query("budget de la commune")

    results = vector_store.search(query_embedding, top_k=2)

    assert len(results) == 2


def test_search_returns_every_chunk_when_top_k_exceeds_index_size(
    vector_store: VectorStore,
    sample_chunks: list[Chunk],
    fake_embedding_model: EmbeddingModel,
) -> None:
    query_embedding = fake_embedding_model.embed_query("budget de la commune")

    results = vector_store.search(query_embedding, top_k=100)

    assert len(results) == len(sample_chunks)
    assert {result.chunk for result in results} == set(sample_chunks)


def test_search_returns_nothing_when_store_is_empty(
    sample_manifest: IndexManifest, fake_embedding_model: EmbeddingModel
) -> None:
    empty_manifest = sample_manifest.model_copy(update={"chunk_count": 0})
    empty_store = VectorStore.build(
        [], fake_embedding_model.embed_passages([]), empty_manifest
    )

    results = empty_store.search(fake_embedding_model.embed_query("budget"), top_k=5)

    assert results == []


@pytest.mark.parametrize("top_k", [0, -1])
def test_search_rejects_top_k_below_one(
    vector_store: VectorStore, fake_embedding_model: EmbeddingModel, top_k: int
) -> None:
    query_embedding = fake_embedding_model.embed_query("budget")

    with pytest.raises(ValueError, match="top_k"):
        vector_store.search(query_embedding, top_k=top_k)


def test_search_rejects_query_with_wrong_dimension(vector_store: VectorStore) -> None:
    wrong_size_embedding = np.ones(3, dtype=np.float32)

    with pytest.raises(ValueError, match="query embedding"):
        vector_store.search(wrong_size_embedding, top_k=1)


def test_build_rejects_more_chunks_than_embeddings(
    sample_chunks: list[Chunk],
    sample_manifest: IndexManifest,
    fake_embedding_model: EmbeddingModel,
) -> None:
    too_few_embeddings = fake_embedding_model.embed_passages(["one text only"])

    with pytest.raises(ValueError, match="chunks"):
        VectorStore.build(sample_chunks, too_few_embeddings, sample_manifest)


def test_build_rejects_dimension_different_from_manifest(
    sample_chunks: list[Chunk], sample_manifest: IndexManifest
) -> None:
    wrong_dimension_embeddings = np.ones((len(sample_chunks), 3), dtype=np.float32)

    with pytest.raises(ValueError, match="dimension"):
        VectorStore.build(sample_chunks, wrong_dimension_embeddings, sample_manifest)


def test_save_writes_only_the_three_index_files(
    vector_store: VectorStore, tmp_path: Path
) -> None:
    vector_store.save(tmp_path)

    written_files = sorted(path.name for path in tmp_path.iterdir())
    assert written_files == sorted(
        [INDEX_FILE_NAME, METADATA_FILE_NAME, MANIFEST_FILE_NAME]
    )


def test_save_creates_missing_storage_directory(
    vector_store: VectorStore, tmp_path: Path
) -> None:
    storage_dir = tmp_path / "nested" / "storage"

    vector_store.save(storage_dir)

    assert (storage_dir / MANIFEST_FILE_NAME).is_file()


def test_load_restores_chunks_manifest_and_scores(
    vector_store: VectorStore, tmp_path: Path, fake_embedding_model: EmbeddingModel
) -> None:
    query_embedding = fake_embedding_model.embed_query("extension du réseau de bus")
    vector_store.save(tmp_path)

    loaded_store = VectorStore.load(tmp_path)

    assert loaded_store.manifest == vector_store.manifest
    assert len(loaded_store) == len(vector_store)
    assert loaded_store.search(query_embedding, top_k=4) == vector_store.search(
        query_embedding, top_k=4
    )


def test_save_replaces_a_previous_index(
    vector_store: VectorStore,
    sample_chunks: list[Chunk],
    sample_manifest: IndexManifest,
    tmp_path: Path,
    fake_embedding_model: EmbeddingModel,
) -> None:
    vector_store.save(tmp_path)
    fewer_chunks = sample_chunks[:2]
    smaller_store = VectorStore.build(
        fewer_chunks,
        fake_embedding_model.embed_passages([chunk.text for chunk in fewer_chunks]),
        sample_manifest.model_copy(update={"chunk_count": 2}),
    )

    smaller_store.save(tmp_path)

    assert len(VectorStore.load(tmp_path)) == 2


def test_load_raises_index_not_found_when_directory_is_missing(
    tmp_path: Path,
) -> None:
    with pytest.raises(IndexNotFoundError):
        VectorStore.load(tmp_path / "does-not-exist")


@pytest.mark.parametrize(
    "missing_file_name", [INDEX_FILE_NAME, METADATA_FILE_NAME, MANIFEST_FILE_NAME]
)
def test_load_raises_index_not_found_when_a_file_is_missing(
    vector_store: VectorStore, tmp_path: Path, missing_file_name: str
) -> None:
    vector_store.save(tmp_path)
    (tmp_path / missing_file_name).unlink()

    with pytest.raises(IndexNotFoundError, match=missing_file_name):
        VectorStore.load(tmp_path)


@pytest.mark.parametrize("file_name", [METADATA_FILE_NAME, MANIFEST_FILE_NAME])
def test_load_raises_index_corrupted_when_json_is_invalid(
    vector_store: VectorStore, tmp_path: Path, file_name: str
) -> None:
    vector_store.save(tmp_path)
    (tmp_path / file_name).write_text("{ not valid json", encoding="utf-8")

    with pytest.raises(IndexCorruptedError):
        VectorStore.load(tmp_path)


def test_load_raises_index_corrupted_when_faiss_file_is_unreadable(
    vector_store: VectorStore, tmp_path: Path
) -> None:
    vector_store.save(tmp_path)
    (tmp_path / INDEX_FILE_NAME).write_bytes(b"not a faiss index")

    with pytest.raises(IndexCorruptedError):
        VectorStore.load(tmp_path)


def test_load_raises_index_corrupted_when_chunk_counts_disagree(
    vector_store: VectorStore, tmp_path: Path
) -> None:
    vector_store.save(tmp_path)
    (tmp_path / METADATA_FILE_NAME).write_text("[]", encoding="utf-8")

    with pytest.raises(IndexCorruptedError, match="disagree"):
        VectorStore.load(tmp_path)


def test_load_raises_index_corrupted_when_format_version_is_unknown(
    vector_store: VectorStore, sample_manifest: IndexManifest, tmp_path: Path
) -> None:
    vector_store.save(tmp_path)
    future_manifest = sample_manifest.model_copy(update={"format_version": 999})
    (tmp_path / MANIFEST_FILE_NAME).write_text(
        future_manifest.model_dump_json(), encoding="utf-8"
    )

    with pytest.raises(IndexCorruptedError, match="format"):
        VectorStore.load(tmp_path)


def test_load_raises_index_corrupted_when_a_file_cannot_be_opened(
    vector_store: VectorStore, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    vector_store.save(tmp_path)

    def refuse_to_read(self: Path, *args: object, **kwargs: object) -> str:
        raise PermissionError(f"permission denied: '{self}'")

    monkeypatch.setattr(Path, "read_text", refuse_to_read)

    with pytest.raises(IndexCorruptedError, match="permission denied"):
        VectorStore.load(tmp_path)


@pytest.mark.parametrize("replaced_file_name", [INDEX_FILE_NAME, METADATA_FILE_NAME])
def test_load_raises_index_corrupted_when_files_come_from_different_saves(
    vector_store: VectorStore,
    sample_chunks: list[Chunk],
    sample_manifest: IndexManifest,
    tmp_path: Path,
    fake_embedding_model: EmbeddingModel,
    replaced_file_name: str,
) -> None:
    # Same number of chunks and same dimension as `vector_store`, other content:
    # only the checksums can tell the two saves apart.
    other_chunks = [
        chunk.model_copy(update={"text": f"Autre passage numéro {position}."})
        for position, chunk in enumerate(sample_chunks)
    ]
    other_store = VectorStore.build(
        other_chunks,
        fake_embedding_model.embed_passages([chunk.text for chunk in other_chunks]),
        sample_manifest,
    )
    storage_dir = tmp_path / "storage"
    other_dir = tmp_path / "other"
    vector_store.save(storage_dir)
    other_store.save(other_dir)
    (storage_dir / replaced_file_name).write_bytes(
        (other_dir / replaced_file_name).read_bytes()
    )

    with pytest.raises(IndexCorruptedError, match="checksum"):
        VectorStore.load(storage_dir)


def test_load_raises_index_corrupted_when_manifest_has_no_checksum(
    vector_store: VectorStore, sample_manifest: IndexManifest, tmp_path: Path
) -> None:
    vector_store.save(tmp_path)
    (tmp_path / MANIFEST_FILE_NAME).write_text(
        sample_manifest.model_dump_json(), encoding="utf-8"
    )

    with pytest.raises(IndexCorruptedError, match="checksum"):
        VectorStore.load(tmp_path)
