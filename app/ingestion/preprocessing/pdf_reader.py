"""Extract text from PDFs page by page."""

from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.core.domain.exceptions import PdfReadError


@dataclass(frozen=True)
class PageText:
    """The text of one page of one document."""

    document_name: str
    page_number: int
    text: str


def read_pdf_pages(pdf_path: Path, document_name: str) -> list[PageText]:
    """Extract the text of every page of a PDF. Page numbers start at 1."""
    try:
        with pdf_path.open("rb") as source:
            reader = PdfReader(source)
            if reader.is_encrypted and not reader.decrypt(""):
                raise PdfReadError("The PDF requires a password.")
            return [
                PageText(document_name, page_number, page.extract_text())
                for page_number, page in enumerate(reader.pages, start=1)
            ]
    except (OSError, PyPdfError, ValueError) as error:
        raise PdfReadError(str(error)) from error
