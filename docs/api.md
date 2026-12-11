# API contract

## `POST /search`

Send a JSON body containing a non-blank `query`. The API trims surrounding whitespace.
`top_k` is an optional positive integer. Its default is 5, and its maximum is 50. Use
`PDF_SEARCH_DEFAULT_TOP_K` to change the default and `PDF_SEARCH_MAX_TOP_K` to change the maximum.
When `top_k` is omitted, the configured default is capped at the configured maximum.

```json
{"query": "piste cyclable", "top_k": 1}
```

The response echoes the trimmed query and returns up to `top_k` results in descending
similarity order. `document_name` is the path relative to the PDF input directory.
`page_number` starts at 1 and `chunk_index` starts at 0 within a document. `score` is the
cosine similarity used for ranking. `source_url` is a same-origin path to the indexed
PDF with a `#page=` fragment, or `null` when the original cannot be matched to a local
source. The fragment is interpreted by the browser's PDF viewer.

```json
{
  "query": "piste cyclable",
  "results": [
    {
      "document_name": "municipal/transport.pdf",
      "page_number": 2,
      "chunk_index": 1,
      "score": 0.88,
      "text": "Une piste cyclable relie la gare au centre-ville.",
      "source_url": "/documents/pdf?document_name=municipal%2Ftransport.pdf#page=2"
    }
  ]
}
```

Invalid request fields return HTTP `422` in FastAPI's validation format: a blank `query`,
a `top_k` that is not an integer, is `null`, is below 1 or is above the maximum.

```json
{
  "detail": [
    {
      "type": "value_error",
      "loc": ["body", "top_k"],
      "msg": "Value error, top_k must be at most 50",
      "input": 51,
      "ctx": {"error": {}}
    }
  ]
}
```

A missing, unreadable or incompatible index, or an unavailable embedding model, returns
HTTP `503`. `error_code` names the cause (see [Error codes](#error-codes)). `detail` is a fixed
English sentence for developers; the precise cause is written to the API logs, not to the response.

```json
{"detail": "Search is temporarily unavailable.", "error_code": "index_not_found"}
```

## `GET /health`

Returns HTTP `200` when the index and its embedding model are loaded.

```json
{"status": "ok", "index_loaded": true, "chunk_count": 240, "error_code": null}
```

Returns HTTP `503` when search could not initialize. The API still starts: the frontend and the
OpenAPI docs remain available. `error_code` names the cause (see [Error codes](#error-codes));
the API logs hold the full message. Correct the cause, then restart the API: the index is read
once, at startup.

```json
{"status": "unavailable", "index_loaded": false, "chunk_count": 0, "error_code": "index_not_found"}
```

## `GET /documents`

Lists the documents represented in the loaded index, ordered by `document_name` without
regard to case. Each item
contains its `document_name`, its indexed `chunk_count`, and a `source_url` when the
original PDF is still available. Unavailable sources have a `null` link. An unavailable
index returns the same HTTP `503` format as search.

```json
{
  "documents": [
    {
      "document_name": "municipal/transport.pdf",
      "chunk_count": 12,
      "source_url": "/documents/pdf?document_name=municipal%2Ftransport.pdf"
    }
  ]
}
```

## `GET /documents/pdf`

Pass the exact indexed `document_name` as a query parameter. For example,
`/documents/pdf?document_name=municipal%2Ftransport.pdf`. A successful response serves
the PDF inline and supports byte ranges (`206`) for browser viewers. The index is the
list of documents eligible for serving, and sources are matched inside
`PDF_SEARCH_PDFS_DIR` at startup. The default source directory is `data/pdfs`. A file
added or renamed after startup is found only after the API restarts. A source that
resolves outside that directory, for example through a symbolic link, is not served.

A missing or empty `document_name` returns `422`. A missing, ambiguous or unknown source
returns `404`, and an unavailable index returns `503`. A source is ambiguous when two
files map to the same indexed name, for example after Unicode normalization.

```json
{"detail": "The indexed source PDF is unavailable.", "error_code": "document_not_found"}
```

## Error codes

Domain error codes are declared in `ErrorCode` in `app/core/domain/exceptions.py`.
The API also returns `internal_error` for unexpected failures. Clients can branch on these
stable values and translate them. The English `detail` is intended for developers.

| `error_code` | Cause | What to do |
|---|---|---|
| `index_not_found` | A file of the index is missing from the storage directory. | Run the ingestion, then restart the API. |
| `index_corrupted` | A file of the index is unreadable, or the files do not agree with each other. | Run the ingestion again, then restart the API. |
| `model_mismatch` | The index was built with another model, dimension or prefixes than the ones configured. | Restore the settings used at ingestion, or run the ingestion again. |
| `embedding_model_error` | The embedding model could not be loaded, or failed to encode the query. | Check the model name and the model cache; retry the request. |
| `search_unavailable` | Search could not start for another reason, such as an operating-system error. | Read the API logs. |
| `document_not_found` | The source PDF is unavailable or is absent from the index. | Check the read-only PDF mount, then restart the API if the sources changed. |
| `internal_error` | An unexpected failure prevented the API from completing the request. | Retry the request. If the error persists, inspect the server logs. |

Unexpected API failures return HTTP `500` with
`{"detail":"The server could not complete the request.","error_code":"internal_error"}`.
The server logs hold diagnostics. Validation errors use the standard FastAPI `422` body.

With the built frontend available, HTML navigation to a missing page uses the branded
`404` page. Navigation to `/documents/pdf` can surface a dedicated error page for
`404`, `422` or `503`. Unexpected navigation failures use the server error page.
These pages keep the original status code. Requests that expect JSON keep their API
response format.

The ingestion command reports two more codes on its error output, never over HTTP:
`ingestion_failed` (no PDF found, or no usable text in any of them) and `pdf_unreadable`
(one PDF could not be read; it is skipped and the run continues).

An invalid setting (for example `PDF_SEARCH_MAX_TOP_K=0`, or a chunk overlap that is not smaller
than the chunk size) is rejected when the settings are read: the API refuses to start and the
ingestion command exits with code 1, both naming the field.
