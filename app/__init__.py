"""Semantic search over French public PDFs: local indexing and a FastAPI search API.

This file stays free of imports on purpose: re-exporting `embeddings` or
`vector_store` here would load the model libraries on every import of the package.
"""
