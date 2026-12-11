# pdf-semantic-search

Semantic search over public French PDFs, run locally on CPU with no paid API.

The exercise asked for two parts, and both are here:

1. **Ingestion CLI** (`python -m app.ingestion <pdf_dir>`): reads every PDF in a folder,
   extracts and cleans the text page by page, splits it into passages, embeds them and
   writes a FAISS index with its metadata to `storage/`.
2. **Search API** (FastAPI, `POST /search`): loads that index at startup and returns the
   passages closest to a query, with their source.

The API also serves a [web interface](#web-interface-extra) with a search page and a corpus
page, backed by `GET /documents`. The repository includes
a [relevance evaluator](docs/core/model-and-retrieval-choices.md#evaluating-the-indexed-corpus).
See the [source code](app/), [Dockerfile](Dockerfile),
[local setup](#run-locally-with-docker), and [design choices and trade-offs](#design-choices-and-trade-offs).
The [architecture guide](docs/architecture.md) describes how the components fit together.

## How it works

```mermaid
flowchart LR
    subgraph ingestion["Ingestion CLI: python -m app.ingestion pdf_dir"]
        direction TB
        pdfs["PDF folder"] --> read["Read each page<br/>pypdf"]
        read --> clean["Clean the text<br/>NFKC, hyphens,<br/>headers and footers"]
        clean --> split["Split into passages<br/>≤ 256 tokens, 40 overlap,<br/>never across a page"]
        split --> embed["Embed passages<br/>multilingual-e5-small, CPU"]
    end
    ingestion --> storage[("storage/<br/>index.faiss<br/>metadata.json<br/>manifest.json")]
    subgraph api["Search API: POST /search"]
        direction TB
        query["Query"] --> qembed["Embed the query<br/>same model"]
        qembed --> search["FAISS search<br/>top_k by cosine similarity"]
        search --> results["Passages with document,<br/>page, chunk index, score"]
    end
    storage -->|"loaded once at startup"| api
```

Request and response of `POST /search` (full contract in [docs/api.md](docs/api.md)):

```json
{ "query": "Quelle autorisation a été accordée à SIPARTECH pour le contrôle d’une chambre télécom ?", "top_k": 1 }
```

```json
{
  "query": "Quelle autorisation a été accordée à SIPARTECH pour le contrôle d’une chambre télécom ?",
  "results": [
    {
      "document_name": "d235546020071500_9622.pdf",
      "page_number": 1,
      "chunk_index": 1,
      "score": 0.884,
      "text": "temporaire, approuvée par l’arrêté du 6 novembre 1992 …",
      "source_url": "/documents/pdf?document_name=d235546020071500_9622.pdf#page=1"
    }
  ]
}
```

`top_k` defaults to 5. Values greater than 50 return HTTP `422` with the default
configuration. `page_number` is 1-based. `chunk_index` is the passage's position within its
document. `score` is the cosine similarity. `source_url` is `null` when the original PDF is
not available to the API.

## Run locally with Docker

Run the commands from the repository root in a POSIX shell. One image serves both steps.
Building it needs BuildKit and internet access, because it installs dependencies and
downloads the model weights. After that, ingestion and the API run offline.

### x86_64 or ARM

`docker build` targets the architecture of the machine it runs on, so the commands below
work unchanged on Intel/AMD (x86_64) and ARM (Apple Silicon, Linux arm64). To check your
architecture, or to pin it explicitly, use the line for your machine, then continue with
the other steps unchanged:

```sh
uname -m    # x86_64 → Intel/AMD; arm64 or aarch64 → ARM
```

```sh
docker build --platform linux/amd64 -t pdf-semantic-search .    # Intel/AMD (x86_64)
```

```sh
docker build --platform linux/arm64 -t pdf-semantic-search .    # ARM (Apple Silicon, Linux arm64)
```

Both images were built and run end to end: `linux/arm64` natively on an Apple Silicon Mac,
and `linux/amd64` under emulation on the same Mac, with identical search results. Building
for the other architecture works, but emulation makes it much slower (about 10 minutes).
On Linux, if Docker needs `sudo`, keep `--user "$(id -u):$(id -g)"` as written, so the
index files in `storage/` belong to you.

Follow steps 1 to 7 in order, in the same terminal, and copy one block at a time. The only
manual step is step 2. On the seven exercise PDFs, ingestion takes about 15 seconds and the
API is ready a few seconds after it starts. The first build takes longer, because it
downloads about 1 GB.

### 1. Build the image

```sh
docker build -t pdf-semantic-search .
```

### 2. Put the PDFs in a local folder

Create the folders for the PDFs and the index:

```sh
mkdir -p data/pdfs storage
```

Download the PDFs from the
[exercise Google Drive folder](https://drive.google.com/drive/folders/1Enk0gGZndFsF2jyoj7B19NZckPkBAKdX)
into `data/pdfs/`. If Drive gives you a ZIP, extract it there. Keep the original file names.

### 3. Run the ingestion with the folder path

Set the PDF folder. To use another folder, replace the value with its absolute path.

```sh
pdf_dir="$PWD/data/pdfs"
```

Run the ingestion. The last argument is the folder path inside the container.

```sh
docker run --rm --network none --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=$pdf_dir,target=/app/data/pdfs,readonly" \
  --mount "type=bind,source=$PWD/storage,target=/app/storage" \
  pdf-semantic-search python -m app.ingestion /app/data/pdfs
```

Subfolders are searched too. The command prints one line per document and a summary, which
lists any skipped PDFs. Two warnings are expected and harmless. `Could not reach the Hub`
appears because the container runs offline with the weights already in the image. `Token
indices sequence length is longer…` appears because whole pages are measured in tokens
before being split into passages of at most 256 tokens.

### 4. Check that the index and metadata exist

```sh
ls -lh storage/index.faiss storage/metadata.json storage/manifest.json
```

**How the index persists between ingestion and the API:** `storage/` on your machine is
bind-mounted into both containers at `/app/storage`. Ingestion writes the index files there,
and the API container reads them at startup, read-only. Nothing is stored in the image, so
the index survives the containers.

| File | Contents |
|---|---|
| `index.faiss` | One normalised vector per passage |
| `metadata.json` | Per passage, in index order: `document_name`, `page_number`, `chunk_index`, `text` |
| `manifest.json` | Model, chunking settings, counts, skipped documents, SHA-256 of the two other files |

### 5. Start the API

The API runs in the background. It mounts the same `pdf_dir`, so that results can link to
the original PDFs. If port 8000 is busy, replace `127.0.0.1:8000:8000` with
`127.0.0.1:8001:8000` and use port 8001 in the next steps.

```sh
docker run -d --name pdf-semantic-search --rm --user "$(id -u):$(id -g)" \
  -p 127.0.0.1:8000:8000 \
  --mount "type=bind,source=$pdf_dir,target=/app/data/pdfs,readonly" \
  --mount "type=bind,source=$PWD/storage,target=/app/storage,readonly" \
  pdf-semantic-search
```

### 6. Call `/search`

Wait until the API reports that the index is loaded. The command retries while the API
starts, so a few `curl: (52) Empty reply from server` lines before the answer are expected.

```sh
curl --retry 20 --retry-all-errors --retry-delay 1 --max-time 3 -fsS -w '\n' http://127.0.0.1:8000/health
```

The answer should contain `"index_loaded": true`. Then search:

```sh
curl -fsS http://127.0.0.1:8000/search -H 'Content-Type: application/json' \
  --data '{"query":"Quelle autorisation a été accordée à SIPARTECH pour le contrôle d’une chambre télécom ?","top_k":1}'
```

With the exercise PDFs, the search returns the passage shown in [How it works](#how-it-works).
The interactive API docs are at [http://localhost:8000/docs](http://localhost:8000/docs),
and the web interface is at [http://localhost:8000/](http://localhost:8000/). If the health
check fails, read the startup logs:

```sh
docker logs pdf-semantic-search
```

Stop the API when you are done:

```sh
docker stop pdf-semantic-search
```

### 7. Rebuild the index after the PDFs change

Run the ingestion block of step 3 again. If the API is running, restart it so that it loads
the new index:

```sh
docker restart pdf-semantic-search
```

If you already stopped it, start it again with the block of step 5 instead. Ingestion always rebuilds the whole index. The API loads the index only at startup. If every
PDF fails, the previous index is kept. Run one ingestion at a time per `storage/` folder.

## Web interface (extra)

The exercise only asked for the API. The same container also serves a small React interface
at [http://localhost:8000/](http://localhost:8000/). It calls `POST /search`, lists the
passages by relevance, shows the selected passage in full and opens the source PDF at the
right page. The Corpus page lists the indexed documents. The interface follows the browser
language, French or English, and falls back to French. A menu in the header switches it.

![Search page: ranked passages on the left, the selected passage on the right](docs/images/web-interface.png)

## Design choices and trade-offs

| Choice | Why | Cost |
|---|---|---|
| `intfloat/multilingual-e5-small` instead of the suggested MiniLM | Same size (0.47 GB) but 512 input tokens instead of 128, and a better French retrieval score on MTEB-French (0.52 vs 0.44 NDCG@10) | Needs `query: ` / `passage: ` prefixes; its scores are bunched between 0.7 and 1 |
| Fixed-size passages of 256 tokens, 40 overlap, never across a page | Measured in model tokens, so no passage is silently truncated, and every passage has one exact page number | Can cut a sentence or argument in the middle; a sentence spanning two pages is split |
| FAISS `IndexFlatIP` (exact search) | No training or tuning; exact and fast enough for thousands of passages | Linear in corpus size, all in RAM, no metadata filters |
| Index stored as plain files, with checksums | Easy to inspect and to mount as a volume; the API refuses mixed or partial files instead of returning wrong passages | No incremental update: any change means a full rebuild |
| Light cleaning (Unicode NFKC, hyphen rejoining, repeated header/footer removal) | Fixes the artefacts seen in the corpus without risky heuristics | Tables, columns and footnotes stay messy |
| Model weights baked into the image | Runs offline and gives reproducible results | Larger image (about 2.8 GB) |

Details and sources: [model and retrieval choices](docs/core/model-and-retrieval-choices.md),
[PDF failure modes](docs/ingestion/pdf-failure-modes.md).

## Solution analysis

### Main limitations

- No OCR: scanned pages without a text layer are skipped and reported.
- Text extraction ignores layout. Tables are flattened, and multi-column pages can interleave sentences.
- The index is rebuilt in full on every change, held in memory, and loaded only at API startup.
- The API cannot filter by document, date or type.
- No near-duplicate removal: a text reused in several documents comes back several times.
- Retrieval quality was checked on a handful of questions only, not on a labelled benchmark.

### When results are likely to be poor

- **Exact terms**: acronyms, article or deliberation numbers, rare proper nouns, amounts.
  Dense vectors match meaning, not exact strings.
- **Questions whose answer spans several passages or pages**, or that need reasoning
  ("compare the two decisions").
- **Very short or vague queries** ("budget"): many passages are equally close.
- **Tables, annexes and lists of numbers**, whose vectors carry little meaning.
- **Debates and hearings**, where a passage can lose the name of the speaker.
- **Boilerplate** (legal notices, signatures), which can rank well on generic queries.
- **Scores across queries**: a score of 0.85 is not "85 % relevant". It only ranks the
  passages of one query.

### Assumptions

- PDFs have a text layer and are mostly in French.
- The corpus fits in memory: up to tens of thousands of passages.
- One local user, no authentication, and an index that changes rarely.
- Users want passages with their source, not a generated answer.
- One embedding model per index: the API refuses an index built with another model.

### With more time

1. Build a labelled set of 30–50 real questions and tune chunk size and the model with the
   existing evaluator.
2. Add hybrid search (BM25 + vectors) for exact terms. This is the most likely gain on
   administrative texts.
3. Rerank the top 20–50 results with a cross-encoder.
4. Add OCR for scanned pages and layout-aware extraction for tables.
5. Chunk debates by speaker turn, and remove near-duplicate passages.
6. Ingest incrementally, by file hash, instead of rebuilding everything.

### For production

The proposed pipeline runs collection and ingestion in the background. The search API
keeps serving queries from the current index until a new version is validated.

```mermaid
flowchart LR
    sources["Public sources"] --> runner["Scheduled runner<br/>Collects documents"]
    runner --> queue["Ingestion queue"]
    queue --> workers["Ingestion workers<br/>Extract text and compute embeddings"]
    workers --> index["Validated index version"]
    index --> api["Search API<br/>Returns ranked passages"]
```

- **Collection and incremental indexing.** Schedule collection from approved public sources.
  Configure allowed URLs, collection frequency, file formats and download limits per source.
  Keep the original URL and collection date. Use a stable document ID to track changes and
  a content hash to detect exact duplicates. Replace passages when their document changes
  and remove them when it leaves the corpus.
- **Ingestion workers.** Have a scheduled runner enqueue documents for workers that extract
  text, compute embeddings and write index updates. Isolate that work from the search API,
  apply time and memory limits per document, and retry transient failures a limited number
  of times. Keep failed jobs available for inspection and replay. Scale workers with queue
  depth when ingestion falls behind.
- **Extraction and file formats.** Run OCR on pages and images without usable text. Add
  layout-aware extraction for tables, then support HTML and DOCX as source needs grow.
  Consider multimodal search if users need to retrieve photos or diagrams by visual content.
- **Storage and index publishing.** Consider Qdrant or pgvector for incremental updates,
  concurrent writes and metadata filters. Exposing those filters also requires changes to
  the search service and API contract. Validate each new index version before switching the
  API to it, and keep the previous version available for rollback.
- **Code and tests.** Keep collection, extraction, indexing and search separate so new
  sources can reuse the existing ingestion pipeline. Test duplicate deliveries, replaced
  or removed documents, and recovery after a worker stops mid-job.
- **Search quality and operations.** Use the existing evaluator with real questions to
  compare changes such as hybrid search. Use feedback to identify queries the evaluation
  set misses. Track search latency, empty results, ingestion failures and index freshness.
  Add authentication, rate limiting and structured logs. If inference becomes a bottleneck,
  consider a separate embedding service that can scale independently. Evaluate a larger
  model such as `BAAI/bge-m3` if the quality gains could justify the added cost.

## Development without Docker

Use Python 3.12, `uv` and Node.js, from the repository root. The first run downloads the
model. Install the Python dependencies:

```sh
uv sync --locked
```

Build the index. Add `--storage-dir <dir>` to write it somewhere other than `storage/`:

```sh
uv run --locked python -m app.ingestion data/pdfs
```

Install and build the web interface:

```sh
npm --prefix app/frontend ci
```

```sh
npm --prefix app/frontend run build
```

Start the API at [http://127.0.0.1:8000](http://127.0.0.1:8000):

```sh
uv run --locked uvicorn app.api.main:app
```

## Run the tests

The tests run outside Docker, from the repository root, after `uv sync --locked` and
`npm --prefix app/frontend ci` above.

Fast suite, with a fake embedding model and a temporary index:

```sh
uv run pytest -m "not slow"
```

Slow suite, with the real model: embedding checks, then ingest a sample PDF and search it:

```sh
uv run pytest -m slow
```

Every check at once (Ruff lint and format, pytest with the slow tests, ESLint, frontend
type-check and build), with one PASS or FAIL line each:

```sh
bash .agents/skills/verify-changes/scripts/run_checks.sh all --slow
```

Browser tests (Playwright) for the web interface. Install Chromium once:

```sh
npm --prefix app/frontend exec -- playwright install chromium
```

```sh
npm --prefix app/frontend run test:e2e
```

See the [testing strategy](docs/testing.md) for what each suite covers.

## Documentation

- [Architecture](docs/architecture.md) and [API contract](docs/api.md)
- [Model and retrieval choices](docs/core/model-and-retrieval-choices.md)
- [PDF failure modes](docs/ingestion/pdf-failure-modes.md)
- [Configuration](docs/engineering-decisions/configuration.md)
- [Search interface design](docs/design/search/README.md) and [frontend layout](app/frontend/README.md)
- [Instructions for coding agents](AGENTS.md): how AI tools were set up for this project
