"""Entry point: `python -m app.ingestion <pdf_dir>`."""

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from app.core.config import get_settings
from app.core.domain.exceptions import PdfSemanticSearchError
from app.ingestion import run_ingestion


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse the command line: the PDF directory and optional overrides."""
    parser = argparse.ArgumentParser(
        description="Build a search index from a directory of PDFs."
    )
    parser.add_argument(
        "pdf_dir", type=Path, help="directory containing the input PDFs"
    )
    parser.add_argument(
        "--storage-dir", type=Path, help="override PDF_SEARCH_STORAGE_DIR"
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Run an ingestion and return the process exit code."""
    args = parse_args(argv)
    try:
        # Read inside the `try`: an invalid setting is reported like any failure.
        settings = get_settings()
        if args.storage_dir is not None:
            settings = settings.model_copy(update={"storage_dir": args.storage_dir})
        report = run_ingestion(args.pdf_dir, settings)
    except PdfSemanticSearchError as error:
        print(f"Ingestion failed [{error.error_code}]: {error}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as error:
        print(f"Ingestion failed: {error}", file=sys.stderr)
        return 1

    print(
        f"Indexed {report.chunk_count} passage(s) "
        f"from {report.document_count} document(s) in {settings.storage_dir}. "
        f"Skipped {len(report.skipped_documents)} document(s)."
    )
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    raise SystemExit(main())
