# Code templates for an API endpoint

Replace `documents` / `Document` with the resource. Each template follows the
conventions of the existing code (`routers/search.py`, `schemas/search.py`).

## Contents

1. Schema
2. Router
3. Dependency alias
4. Domain error and its HTTP mapping
5. Router test
6. Startup test
7. Frontend types and service

## 1. Schema: `api/schemas/documents.py`

```python
"""Schemas for `GET /documents`."""

from pydantic import BaseModel, Field


class DocumentItem(BaseModel):
    """One indexed PDF and how many passages it produced."""

    document_name: str
    chunk_count: int = Field(ge=0)


class DocumentListResponse(BaseModel):
    """Every indexed PDF, sorted by name."""

    documents: list[DocumentItem]
```

Then in `api/schemas/__init__.py`:

```python
from app.api.schemas.documents import (
    DocumentItem,
    DocumentListResponse,
)
# ...and add "DocumentItem", "DocumentListResponse" to __all__ (kept sorted).
```

## 2. Router: `api/routers/documents.py`

```python
"""`GET /documents`: lists the indexed PDFs."""

from fastapi import APIRouter

from app.api.runtime.dependencies import VectorStoreDep
from app.api.schemas import DocumentListResponse

router = APIRouter(tags=["documents"])


@router.get("/documents")
def list_documents(vector_store: VectorStoreDep) -> DocumentListResponse:
    """List the indexed PDFs."""
    return DocumentListResponse(documents=...)  # call the core, convert its result
```

In `create_app` (`api/main.py`):

```python
from app.api.routers import documents

app.include_router(documents.router)
```

## 3. Dependency alias

`app/api/runtime/lifespan.py` builds the expensive objects once and stores them on `app.state`.
In `app/api/runtime/dependencies.py`, read the shared resources from the request's app state.
Suggested lifespan order: load the index first, then the model. A missing index is then
detected before the slow model load, which keeps startup tests fast. Store the result under
a name that matches the dependency (`app.state.search_service`, `app.state.vector_store`),
and `None` when the startup choice is "start and answer 503".

```python
def get_vector_store(request: Request) -> VectorStore:
    """Return the vector store loaded at startup."""
    return request.app.state.vector_store


VectorStoreDep = Annotated[VectorStore, Depends(get_vector_store)]
```

## 4. Domain error and its HTTP mapping

`exceptions.py`:

```python
class DocumentNotFoundError(PdfSemanticSearchError):
    """The requested document is not in the index."""
```

`app/api/errors/handlers.py`, keeping FastAPI's `{"detail": ...}` body so every error
response has the same shape as the 422 validation errors:

```python
async def handle_document_not_found(request: Request, error: Exception) -> JSONResponse:
    """Answer 404 when a document is not indexed."""
    return JSONResponse(status_code=404, content={"detail": str(error)})


def register_exception_handlers(app: FastAPI) -> None:
    """Attach one handler per domain error to the application."""
    app.add_exception_handler(DocumentNotFoundError, handle_document_not_found)
```

## 5. Router test: `tests/api/test_documents_router.py`

`TestClient(app)` without `with` does not run the lifespan, so the real model is never
loaded; the dependency override supplies a fake instead.

```python
"""Tests for `GET /documents`."""

from fastapi.testclient import TestClient

from app.api.main import create_app
from app.api.runtime.dependencies import get_vector_store


def test_list_documents_returns_indexed_documents(fake_vector_store):
    app = create_app()
    app.dependency_overrides[get_vector_store] = lambda: fake_vector_store
    client = TestClient(app)

    response = client.get("/documents")

    assert response.status_code == 200
    assert response.json() == {
        "documents": [{"document_name": "report.pdf", "chunk_count": 3}]
    }
```

`fake_vector_store` is a fixture from `tests/conftest.py`; add it there if it is missing.

## 6. Startup test: `tests/api/test_startup.py`

Only startup tests run the lifespan (`with TestClient(app)`). The lifespan reads
`get_settings()` directly, which `dependency_overrides` does not reach: point the settings
at `tmp_path` through the environment and clear the settings cache.

```python
"""Startup behaviour of the API."""

from fastapi.testclient import TestClient

from app.api.main import create_app
from app.core.config import get_settings


def test_search_answers_503_when_storage_is_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("PDF_SEARCH_STORAGE_DIR", str(tmp_path))
    get_settings.cache_clear()

    with TestClient(create_app()) as client:
        response = client.post("/search", json={"query": "budget", "top_k": 3})

    assert response.status_code == 503
    get_settings.cache_clear()
```

This example assumes the "start and answer 503" choice for a missing index (step 5).

## 7. Frontend types and service

`app/frontend/src/features/documents/types/documentsTypes.ts`:

```ts
// Types of the `GET /documents` contract. Field names mirror the JSON of the API.

export interface DocumentItem {
  document_name: string
  chunk_count: number
}

export interface DocumentListResponse {
  documents: DocumentItem[]
}
```

`app/frontend/vite.config.ts`: add `'/documents': API_URL` to `server.proxy`.
