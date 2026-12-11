"""Identify local PDFs and match indexed documents with their source files."""

import logging
import unicodedata
from pathlib import Path

from app.core.domain.exceptions import IngestionError

logger = logging.getLogger(__name__)


def list_pdf_files(pdf_dir: Path) -> list[Path]:
    """Return the PDF files found under `pdf_dir`, in a stable order."""
    if not pdf_dir.is_dir():
        raise IngestionError(f"PDF directory does not exist: {pdf_dir}")
    return sorted(
        path
        for path in pdf_dir.rglob("*")
        if path.suffix.casefold() == ".pdf"
        and not any(
            part.startswith((".", "~$")) for part in path.relative_to(pdf_dir).parts
        )
        and path.is_file()
    )


def get_document_name(pdf_path: Path, pdf_dir: Path) -> str:
    """Use the same relative name for indexing and resolving the source later."""
    return unicodedata.normalize("NFC", pdf_path.relative_to(pdf_dir).as_posix())


class DocumentCatalog:
    """Passage counts and locally available PDF sources for one loaded index."""

    def __init__(self, counts: dict[str, int], pdfs_dir: Path) -> None:
        """Match indexed names to files at startup, retaining counts without sources."""
        self.chunk_counts = dict(
            sorted(counts.items(), key=lambda item: item[0].casefold())
        )
        self._pdfs_dir = pdfs_dir.absolute()
        self._sources: dict[str, Path] = {}
        try:
            if self._pdfs_dir.is_dir():
                self._pdfs_dir = self._pdfs_dir.resolve(strict=True)
                self._match_sources()
        except (IngestionError, OSError, RuntimeError) as error:
            logger.warning("Could not scan PDF sources in %s: %s", pdfs_dir, error)

    def _match_sources(self) -> None:
        ambiguous_names: set[str] = set()
        for path in list_pdf_files(self._pdfs_dir):
            name = get_document_name(path, self._pdfs_dir)
            if name not in self.chunk_counts:
                continue
            if name in self._sources:
                ambiguous_names.add(name)
            self._sources[name] = path
        for name in ambiguous_names:
            del self._sources[name]

    def find_source(self, document_name: str) -> Path | None:
        """Return an available PDF inside the corpus directory for the indexed name."""
        candidate = self._sources.get(document_name)
        if candidate is None:
            return None
        try:
            path = candidate.resolve(strict=True)
            if path.is_relative_to(self._pdfs_dir) and path.is_file():
                return path
        except (OSError, RuntimeError):
            return None
        return None
