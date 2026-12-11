# Configuration defaults and overrides

The project starts with a working configuration from the repository root. An evaluator
can follow the setup instructions without creating a `.env` file, then override the few
settings that vary between environments. Keeping the defaults in one typed settings
class gives the API and ingestion command the same values and validation rules. Search
becomes available after ingestion writes the index and the API loads it.

## Backend configuration

[`Settings`](../../app/core/config.py) reads environment variables with the
`PDF_SEARCH_` prefix when the process starts. Missing variables use the defaults below.
Invalid values fail during settings validation. Restart the API after changing a value.

| Environment variable | Local default | Read by | Purpose |
|---|---|---|---|
| `PDF_SEARCH_PDFS_DIR` | `data/pdfs` | API | Location of the source PDFs served by `GET /documents/pdf` |
| `PDF_SEARCH_STORAGE_DIR` | `storage` | API, ingestion | Location of the generated index |
| `PDF_SEARCH_EMBEDDING_MODEL_NAME` | `intfloat/multilingual-e5-small` | API, ingestion | Model used for passages and queries |
| `PDF_SEARCH_QUERY_PREFIX` | `query: ` | API, ingestion | Text added before each query, as the e5 model card requires |
| `PDF_SEARCH_PASSAGE_PREFIX` | `passage: ` | API, ingestion | Text added before each passage, never stored with it |
| `PDF_SEARCH_EMBEDDING_BATCH_SIZE` | `32` | API, ingestion | Texts encoded per model call |
| `PDF_SEARCH_CHUNK_SIZE_TOKENS` | `256` | Ingestion | Maximum passage length, in model tokens; capped at 507 with the default model |
| `PDF_SEARCH_CHUNK_OVERLAP_TOKENS` | `40` | Ingestion | Tokens shared by two consecutive passages of a page |
| `PDF_SEARCH_DEFAULT_TOP_K` | `5` | API | Number of results requested when `top_k` is omitted |
| `PDF_SEARCH_MAX_TOP_K` | `50` | API | Maximum number of results a request may ask for |

The ingestion command reads the PDF folder from its argument, not from
`PDF_SEARCH_PDFS_DIR`, and `--storage-dir` overrides `PDF_SEARCH_STORAGE_DIR` for one run.
The chunk size is capped at the model's input limit, minus its special tokens and the longer
prefix: the manifest records the size actually used. With the default model,
`intfloat/multilingual-e5-small`, the cap is 507 tokens: 512, minus 2 special tokens, minus 3
for the `query: ` prefix. A larger value, such as 600, is silently built as 507. Changing the
chunk settings takes a new ingestion: the API checks the model, not the chunk settings, so it
keeps serving the old passages until the index is rebuilt. The overlap must stay smaller than the
chunk size. The model name, its dimension and both prefixes are recorded in the manifest. The
API refuses an index built with different values (`model_mismatch`), because vectors from two
setups cannot be compared.

For example, set the default result count for a local API process from the repository root.

```sh
PDF_SEARCH_DEFAULT_TOP_K=8 uv run --locked uvicorn app.api.main:app
```

The [Dockerfile](../../Dockerfile) sets `/app/data/pdfs` and `/app/storage` to match the
volume mounts in the [setup instructions](../../README.md#3-start-the-api-and-frontend).
To override a setting with Docker, add `-e PDF_SEARCH_DEFAULT_TOP_K=8` or
`--env-file .env` to the `docker run` options. Docker must be told to read the file.
The image runs offline (`HF_HUB_OFFLINE=1`) with one bundled model, so change the model
with the `EMBEDDING_MODEL_NAME` build argument rather than with `-e`. After changing the
model or the prefixes, rebuild the index with the same values before starting the API.

## Frontend connection

React requests relative paths such as `/search` and `/documents`. In the packaged app,
FastAPI serves the interface and the API from the same origin. During development,
[Vite](../../app/frontend/vite.config.ts) proxies `/search`, `/health`, `/documents` and
`/assets/` to `http://localhost:8000`, the
documented local API port. The preview server used by the Playwright tests serves `dist/`
itself, so it proxies only the API paths and keeps `/assets/` local. A configurable proxy target would be useful if developers
regularly needed to run the API on different ports or hosts.

## When to add an environment file

For the current setup, the defaults and documented overrides cover local runs and Docker.
An `.env.example` would become useful if several settings needed to be supplied together
for routine deployments. At that point, the example could list those settings with safe
placeholders, while actual values would come from the deployment environment.
