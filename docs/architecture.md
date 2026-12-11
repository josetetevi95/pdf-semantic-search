# Architecture

Datapolitics has three entry points. The ingestion command prepares the local index,
FastAPI serves the HTTP API, and the React frontend lets users search and browse the corpus.
The `app` Python package groups `api/`, `ingestion/` and `core/` alongside the React project.

## Repository layout

```text
pdf-semantic-search/
├── app/
│   ├── __init__.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── routers/              # search.py, health.py, documents.py
│   │   ├── schemas/              # search.py, health.py, documents.py, error.py
│   │   ├── errors/
│   │   │   ├── __init__.py
│   │   │   ├── handlers.py        # Exception registration and JSON responses
│   │   │   └── pages.py           # HTML responses for browser navigation
│   │   └── runtime/
│   │       ├── __init__.py
│   │       ├── lifespan.py        # Startup resources
│   │       └── dependencies.py    # Access to shared resources from routers
│   ├── ingestion/
│   │   ├── __init__.py
│   │   ├── __main__.py
│   │   ├── pipeline.py
│   │   └── preprocessing/
│   │       ├── __init__.py
│   │       ├── pdf_reader.py
│   │       ├── text_cleaning.py
│   │       └── chunking.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── documents/
│   │   │   ├── __init__.py
│   │   │   └── catalog.py         # PDF discovery and source lookup
│   │   ├── domain/
│   │   │   ├── __init__.py
│   │   │   ├── models.py
│   │   │   └── exceptions.py
│   │   ├── index/
│   │   │   ├── __init__.py
│   │   │   ├── faiss_compat.py
│   │   │   └── vector_store.py
│   │   └── retrieval/
│   │       ├── __init__.py
│   │       ├── embeddings.py
│   │       └── search.py
│   └── frontend/
│       ├── index.html
│       ├── package.json
│       ├── package-lock.json
│       ├── vite.config.ts
│       ├── playwright.config.ts
│       ├── e2e/                  # Browser regression tests
│       ├── public/               # Static files copied as is (logo)
│       └── src/
│           ├── main.tsx
│           ├── App.tsx
│           ├── features/
│           │   ├── search/       # pages/, components/, hooks/, services/, types/
│           │   ├── corpus/       # pages/, components/, hooks/, services/, types/
│           │   ├── index-status/ # components/, hooks/, services/, types/
│           │   └── errors/       # pages/, types/
│           ├── assets/
│           ├── layout/
│           ├── components/
│           ├── lib/
│           ├── hooks/
│           ├── lang/
│           └── store/
├── tests/                        # api/, core/, e2e/, fixtures/, frontend/, ingestion/, scripts/
├── docs/                         # Architecture, API, configuration, testing, ingestion, retrieval, design
├── scripts/                      # Retrieval evaluation
├── data/pdfs/                    # Local input, ignored by Git
├── storage/                      # Generated index, ignored by Git
├── .agents/skills/               # Agent skills; .claude/skills links here
├── pyproject.toml
├── uv.lock
├── .python-version
├── Dockerfile
├── .dockerignore
├── AGENTS.md                     # Instructions for coding agents; CLAUDE.md imports it
└── README.md
```

## Data flow and dependencies

1. The ingestion CLI runs `pipeline.py`. The pipeline uses `app/ingestion/preprocessing/` to
   extract page text, clean it and split it into overlapping passages. It then embeds the passages
   and writes the index to `storage/`.
2. FastAPI loads the model and index at startup through `runtime/lifespan.py`.
   The routers access the resulting search service and document catalog through
   `runtime/dependencies.py`. The search service embeds the question and asks FAISS for the
   closest passages. The catalog in `core/documents/catalog.py` matches indexed names to local
   PDF files so the API can include source links.
3. React calls the API through feature services and the shared HTTP client. It presents ranked
   passages, opens the selected passage in the reader, and links to the source PDF.

The ingestion pipeline and FastAPI depend on `app.core` for settings, models and document
discovery. Both use `app.core.retrieval` for embeddings and `app.core.index` for persistence
and vector lookup. The search service in `retrieval/search.py` uses the vector store in
`index/vector_store.py`. The core is independent of both entry points. Routers use Pydantic
schemas for the HTTP contract. Handlers in `app/api/errors/handlers.py` turn domain errors
into HTTP responses and call `pages.py` to render HTML for browser navigation.

## Architectural responsibilities

The project is organized into modules by responsibility. The `domain/` name draws on
domain-driven design vocabulary. It groups common concepts such as a passage and a search
result. The module also contains the index manifest and stable failure codes, which serve
as shared contracts between ingestion, retrieval, storage and the API.

`ingestion/pipeline.py` and `core/retrieval/search.py` coordinate the indexing and search use
cases. `core/index/` implements FAISS persistence and lookup, and
`core/retrieval/embeddings.py` integrates the embedding model. `api/` and `frontend/` expose
those use cases to HTTP clients and users.
DDD also covers how domain experts and developers build a shared language around a model.
[Domain-Driven Design Reference, Eric Evans](https://www.domainlanguage.com/ddd/reference/)

## Routes and interface

| Route | Responsibility |
|---|---|
| `GET /` | Search screen and passage reader |
| `GET /corpus` | Browse indexed documents |
| `POST /search` | Rank passages for a question |
| `GET /health` | Report index readiness and passage count |
| `GET /documents` | List indexed documents and available source links |
| `GET /documents/pdf` | Open an available original PDF |

`App.tsx` selects the page for the current route. Pages live under each feature's `pages/`
folder and shared feature types live under `types/`. The `index-status` feature is shown
inside the search page. The error page handles unknown routes, PDF errors and unexpected
rendering failures.

On the first visit, the interface uses the first browser preference it supports, French or
English. It falls back to French if neither is listed. The header language selector applies
and saves a manual choice in browser storage.

Vite proxies API requests to FastAPI during development. A production build is written to
`app/frontend/dist/`. FastAPI serves that build and gives API routes priority over static files.
The Docker image contains the installed Python package and built frontend at runtime.
Python distributions package the backend only. Vite builds the React project separately.

## Index format

| File in `storage/` | Contents |
|---|---|
| `index.faiss` | FAISS inner-product index over normalized passage embeddings |
| `metadata.json` | Ordered passage text, document names, page numbers and chunk indices |
| `manifest.json` | Format version, model name, dimension and prefixes, chunking settings, build time, document and passage counts, skipped documents and checksums |

The ingestion command writes each file under a temporary name and renames it, the
manifest last. The API validates the format version, the agreement between the three
files and their checksums when loading the index, then refuses an index built with another
model or other prefixes.

See the [API contract](api.md), [configuration](engineering-decisions/configuration.md),
[PDF failure modes](ingestion/pdf-failure-modes.md), [search design](design/search/README.md)
and [retrieval choices](core/model-and-retrieval-choices.md) for details.

## Import conventions

- Python imports use absolute paths rooted at `app`. Ruff sorts imports and rejects
  relative imports. The package's root `__init__.py` stays import-free so a package import
  avoids loading the embedding model or FAISS.
- `api/schemas/__init__.py` and `ingestion/__init__.py` re-export their public names.
- In the frontend, `@/` points to `app/frontend/src/`. Vite reads the alias from
  `tsconfig.app.json`. Feature files are imported by their concrete paths.

## Naming conventions

Code and project documentation use English. The French and English interface catalogs live
in `app/frontend/src/lang/`.

| Scope | Rule | Example |
|---|---|---|
| Python package, module or value | `snake_case` | `app.core`, `vector_store.py` |
| Python class or error | `CapWords`, with the `Error` suffix for errors | `VectorStore`, `IndexNotFoundError` |
| Python constant | `UPPER_SNAKE_CASE` | `INDEX_FILE_NAME` |
| Pytest file or function | Prefix with `test_` | `test_chunking.py` |
| Frontend folder | Lowercase, with hyphens between words | `features/index-status/` |
| React component and file | `PascalCase` | `SearchForm.tsx` |
| React hook and file | `camelCase` with the `use` prefix | `useSearch.ts` |
| Other TypeScript file or value | `camelCase` | `searchService.ts`, `searchPassages` |
| TypeScript type or interface | `PascalCase`, with the `Props` suffix for props | `SearchResponse`, `SearchFormProps` |
| API path | Lowercase | `/search`, `/health` |
| JSON field | `snake_case` in Python and TypeScript | `top_k`, `page_number` |
| Environment variable | `UPPER_SNAKE_CASE` with the `PDF_SEARCH_` prefix | `PDF_SEARCH_STORAGE_DIR` |
| Documentation file | Lowercase `kebab-case`, with `README.md` and `AGENTS.md` as exceptions | `docs/architecture.md` |
