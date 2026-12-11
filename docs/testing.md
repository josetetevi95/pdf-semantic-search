# Testing strategy

## Backend and build checks

Run the shared check script from the repository root. It runs Ruff (lint and format
check), pytest, ESLint and the TypeScript/Vite build, and prints one status line per check.
Pass `backend` or `frontend` to limit the scope. Add `--slow` to exercise the real
embedding model.

```sh
bash .agents/skills/verify-changes/scripts/run_checks.sh all --slow
```

To run the fast Python tests alone:

```sh
uv run pytest -m "not slow"
```

## Python test layout

`tests/` mirrors the source tree. Shared fixtures live in `tests/conftest.py`: a fake
embedding model, sample passages and manifest, a small vector store and a generated
sample PDF. The normal suite uses temporary input and index directories and never loads
the real model.

| Folder | What it covers |
|---|---|
| `tests/ingestion/` | PDF reading, text cleaning, chunking and the ingestion pipeline |
| `tests/core/` | Settings, embeddings, domain errors, vector store and search service |
| `tests/api/` | Routers, error mapping and startup without a usable index |
| `tests/frontend/` | How FastAPI serves the built frontend and its HTML error pages |
| `tests/scripts/` | The relevance evaluator |
| `tests/e2e/` | Ingestion of a PDF followed by a search through FastAPI, with the real model |

Tests that load the real model are marked `@pytest.mark.slow`. Small test PDFs belong in
`tests/fixtures/`, never in `data/pdfs/`.

## Browser checks

Install the frontend dependencies and Chromium, then run Playwright from `app/frontend/`.

```sh
cd app/frontend
npm ci
npx playwright install chromium
npm run test:e2e
```

By default, Playwright builds the frontend and starts the Vite preview. The tests in
`app/frontend/e2e/` control the API responses to check the language choice, index
readiness, the corpus, source links, reader selection across viewport sizes, enlarged
text, error pages, timeouts and retries without depending on the local PDF collection.
Use `PDF_SEARCH_TEST_URL=http://127.0.0.1:8000` to run the same browser tests against the
Docker application. Set `PDF_SEARCH_TEST_BROWSER_CHANNEL=chrome` to use an installed
Chrome browser.

## Retrieval relevance

Evaluate the index against representative questions and their expected documents. See the
[reference format and evaluator](core/model-and-retrieval-choices.md#evaluating-the-indexed-corpus).
