"""Domain errors raised by the core and translated to HTTP by the API."""

from enum import StrEnum


class ErrorCode(StrEnum):
    """Every failure this package reports, as a stable machine-readable code.

    The API returns the code in `error_code` and the ingestion command prints it.
    A client branches on the code, never on the English message: the message may
    be reworded, the code may not. Renaming a value breaks the API contract.
    """

    INDEX_NOT_FOUND = "index_not_found"
    INDEX_CORRUPTED = "index_corrupted"
    MODEL_MISMATCH = "model_mismatch"
    EMBEDDING_MODEL_ERROR = "embedding_model_error"
    SEARCH_UNAVAILABLE = "search_unavailable"
    DOCUMENT_NOT_FOUND = "document_not_found"
    INGESTION_FAILED = "ingestion_failed"
    PDF_UNREADABLE = "pdf_unreadable"


class PdfSemanticSearchError(Exception):
    """Base class for every error raised by this package.

    Each subclass sets `error_code`.
    """

    error_code: ErrorCode


class IndexNotFoundError(PdfSemanticSearchError):
    """An index file is missing from the storage directory."""

    error_code = ErrorCode.INDEX_NOT_FOUND


class IndexCorruptedError(PdfSemanticSearchError):
    """An index file is unreadable, or the files do not agree with each other."""

    error_code = ErrorCode.INDEX_CORRUPTED


class ModelMismatchError(PdfSemanticSearchError):
    """The index was built with a different model, dimension or prefixes."""

    error_code = ErrorCode.MODEL_MISMATCH


class EmbeddingModelError(PdfSemanticSearchError):
    """The embedding model could not be loaded or used."""

    error_code = ErrorCode.EMBEDDING_MODEL_ERROR


class SearchUnavailableError(PdfSemanticSearchError):
    """The API could not initialize the search service.

    It carries the code of the startup failure, so the client learns the cause.
    """

    error_code = ErrorCode.SEARCH_UNAVAILABLE

    def __init__(
        self, message: str, error_code: ErrorCode = ErrorCode.SEARCH_UNAVAILABLE
    ) -> None:
        """Keep the code of the failure that made search unavailable."""
        super().__init__(message)
        self.error_code = error_code


class IngestionError(PdfSemanticSearchError):
    """The input or settings could not produce an index."""

    error_code = ErrorCode.INGESTION_FAILED


class DocumentNotFoundError(PdfSemanticSearchError):
    """The requested source PDF is absent from the accessible indexed corpus."""

    error_code = ErrorCode.DOCUMENT_NOT_FOUND


class PdfReadError(IngestionError):
    """An individual PDF could not be read."""

    error_code = ErrorCode.PDF_UNREADABLE
