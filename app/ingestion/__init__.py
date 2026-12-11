"""Command-line application that builds the search index from a folder of PDFs."""

from app.ingestion.pipeline import IngestionReport, run_ingestion

__all__ = ["IngestionReport", "run_ingestion"]
