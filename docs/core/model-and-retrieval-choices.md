# Embedding model, vector store and retrieval approach: choices and alternatives

This document records why the core of the project uses `intfloat/multilingual-e5-small`, FAISS and plain dense retrieval, and which alternatives were considered.

> **Status: design research, done on 2026-12-10 before any code was written.** Model facts were read from the Hugging Face model cards and repository files. Benchmark figures were read from the cited papers. Nothing here was measured on the project's own PDFs. Where a figure is self-reported by a model author or comes from a secondary reading, the text says so.

## Decisions

| Topic | Decision | One-line reason |
|---|---|---|
| Embedding model | `intfloat/multilingual-e5-small` | Same size as the model suggested in the exercise, four times the input length, better French retrieval scores. |
| Retrieval approach | Dense vectors only | It is what the exercise asks for, and it fits a 2 to 4 hour budget. |
| Index | FAISS `IndexFlatIP` on normalised vectors | Exact search, no training, no parameter; the score is the cosine similarity. |
| Storage | Files in `storage/` (`index.faiss`, `metadata.json`, `manifest.json`) | The exercise asks to show how the index is persisted between ingestion and API. |
| Chunking | Fixed size, measured in model tokens | Simple, and the only way to guarantee that no passage is silently truncated. |

## 1. Embedding model

### Why not the model suggested in the exercise

`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` accepts **128 tokens**. Longer text is truncated without any error, so the end of a long passage never reaches the vector and cannot be found. This is stated in the model's architecture block and in its `sentence_bert_config.json`. The exercise statement lists this model as an example only and leaves the choice open.

### Candidates measured on French

Source: MTEB-French (arXiv 2405.20468v2), Table 9 (category averages) and Table 11 (per dataset). The metric is NDCG@10. The retrieval average covers three French datasets: SyntecRetrieval (a collective bargaining agreement), BSARDRetrieval (Belgian statutory articles) and AlloprofRetrieval (school help questions). Two of the three are legal text, which is close to the public documents this project targets.

| Model | Retrieval avg | Syntec | BSARD | Alloprof | Max input | Weights |
|---|---|---|---|---|---|---|
| `paraphrase-multilingual-MiniLM-L12-v2` (exercise suggestion) | 0.44 | 0.66 | 0.38 | 0.27 | 128 tokens | 0.47 GB |
| `paraphrase-multilingual-mpnet-base-v2` | 0.50 | 0.76 | 0.43 | 0.31 | 128 tokens | 1.11 GB |
| **`multilingual-e5-small`** (chosen) | **0.52** | 0.76 | 0.52 | 0.27 | 512 tokens | 0.47 GB |
| `multilingual-e5-base` | 0.56 | 0.80 | 0.53 | 0.36 | 512 tokens | 1.11 GB |
| `multilingual-e5-large` | 0.59 | 0.81 | 0.59 | 0.38 | 512 tokens | 2.24 GB |
| `BAAI/bge-m3` | 0.65 | 0.85 | 0.60 | 0.49 | 8192 tokens | 2.27 GB |

Reading the table:

- At equal size, e5-small beats the suggested model by 8 points on average, and by 14 points on statutory articles.
- e5-base adds 4 points for a file 2.4 times larger.
- bge-m3 is the best open model in this list, at about five times the size of e5-small.

### What e5-small requires

- **Prefixes.** The model card states that each input must start with `"query: "` or `"passage: "`, and that omitting them degrades results. `embeddings.py` adds them; they are never stored with the passage text.
- **Normalised vectors.** The model ships a `Normalize` module, so vectors are unit length.
- **Compressed scores.** The model card notes that cosine scores fall mostly between 0.7 and 1.0. The score ranks passages; it is not a relevance percentage, and no default threshold is applied.
- **512 token limit.** Longer text is truncated. Passages are sized in tokens to stay under it.

### Candidates set aside

| Model | Reason |
|---|---|
| `google/embeddinggemma-300m` | The repository is gated: downloading requires an account and accepting a licence. The exercise forbids manual setup. |
| `jinaai/jina-embeddings-v3` | Non-commercial licence (CC BY-NC 4.0). |
| `sentence-transformers/static-similarity-mrl-multilingual-v1` | About 125 times faster on CPU than e5-small according to its card, but the card states it is not intended for retrieval. |
| `Alibaba-NLP/gte-multilingual-base` | Promising (8192 tokens, Apache 2.0, no prefix, 0.61 GB), but absent from MTEB-French. Its French score (AlloprofRetrieval 53.64) is self-reported. |
| `BAAI/bge-m3` | Best quality, but a much heavier Docker image and slower CPU ingestion. Listed as a production upgrade. |

## 2. Vector store

The choice here rests on engineering judgement, not on a benchmark.

| Option | Strength | Why not for this exercise |
|---|---|---|
| **FAISS + JSON files** (chosen) | Named in the exercise, no infrastructure, every step of a passage's path is visible. | No metadata filter, no per-passage update. |
| NumPy matrix product | Same exact result at this scale, one dependency fewer. | FAISS is named in the exercise and scales further. |
| Chroma or LanceDB (embedded) | Vectors and metadata in one place, built-in filters. | Hides the mechanics the review interview asks about. |
| Qdrant | Filters, updates, an easy path to production. | One more container. |
| PostgreSQL + pgvector | SQL, transactions, one database for everything. | A server to run and configure. |

Known limits of the chosen option: everything is loaded in memory at API start-up; a changed PDF means a full rebuild; there is no filter by document; two ingestions must not run at once. Qdrant or pgvector would address all four, and only `vector_store.py` would need rewriting.

## 3. Retrieval approaches

| Approach | What the literature says | Consequence here |
|---|---|---|
| Keyword search (BM25) | BEIR (arXiv 2104.08663) concludes that BM25 "remains a strong baseline" for zero-shot retrieval. In its Table 2, the dense retrievers of the time averaged below BM25 (TAS-B: −2.8 %, ANCE: −7.4 %). | First improvement to mention. |
| Hybrid (BM25 + vectors) | Mixed. A 2026 study on the BRIGHT benchmark (arXiv 2604.03676) reports that fusion helps weaker dense retrievers and can hurt strong ones. This finding is taken from a search summary; the paper was not read in full. | Present as a lead, not as a guaranteed gain. |
| Cross-encoder reranking | In BEIR, BM25 followed by a cross-encoder averages +11 % over BM25 alone and wins on 16 of 18 datasets. The cost is high: about 6 seconds per query on CPU in the paper's Table 3. | Effective but too slow here; a production upgrade. |
| Late interaction (ColBERT) | One vector per token: finer matching, a much larger index. | Not considered. |
| Page-image retrieval (ColPali) | Helps with tables and scans; heavy on CPU. | Not considered. |
| RAG with an LLM | Writes an answer from the retrieved passages. | The exercise explicitly does not ask for it. |

## 4. Chunking

| Question | What the literature says | Consequence here |
|---|---|---|
| Semantic or fixed-size chunks? | "Is Semantic Chunking Worth the Computational Cost?" (arXiv 2410.13070) concludes that fixed-size chunking "remains a more efficient and reliable choice". | Fixed-size chunking is enough. |
| Which size? | "Rethinking Chunk Size for Long-Document Retrieval" (arXiv 2505.21700) finds 64 to 128 tokens best for short factual answers and 512 to 1024 tokens best when broader context is needed. The effect also depends on the embedding model. | No universal size. 256 tokens with 40 of overlap is a defensible starting point, to be confirmed on the corpus. |

## 5. Simpler or faster options

- **Faster CPU encoding.** `sentence-transformers` offers ONNX and OpenVINO backends. Its efficiency guide recommends OpenVINO on Intel CPUs and ONNX otherwise, and advises testing on the target hardware. The page gives no CPU figure in text. Listed as an improvement.
- **No FAISS.** See the vector store table above.

## Limits of this evidence

- MTEB-French dates from 2024 and its retrieval average rests on three datasets. Newer models are not in it.
- BEIR and the two chunking studies are on English data and on other embedding models. They indicate a direction, not a result for this corpus.
- Use a small set of real questions with expected passages to evaluate the model and chunk size on your corpus.

## Evaluating the indexed corpus

Build an index from the PDFs you want to measure and start the API with that index and its
embedding model. Check that `GET /health` reports `ok` before running the evaluation. Save a
non-empty UTF-8 JSON array of reference cases. The following entries illustrate the format.
Replace the questions and expected sources with labels you checked against your own PDFs.

```json
[
  {"query": "Comment inscrire un enfant à la cantine ?", "document_name": "school/guide.pdf", "page_number": 4},
  {"query": "Où trouver le règlement de la bibliothèque ?", "document_name": "library/rules.pdf"}
]
```

Use the exact `document_name` returned by the API, including any path relative to the PDF input
directory. A case with `page_number` requires a hit on that 1-based PDF page. If you omit the
field, a result from any page in the expected document counts.

Run the evaluator from the project root using Python's standard library.

```bash
python3 scripts/evaluate_relevance.py /path/to/references.json --top-k 5 --base-url http://127.0.0.1:8000
```

For each query, the evaluator calls `POST /search` and reports the first matching rank or a miss.
Hit@k is the fraction of cases with a match among the first `k` passages. MRR@k is the average of
`1 / rank` across cases, with misses contributing zero. Keep the same cases and `k` when comparing
indexes. The command exits with status 2 for invalid input and status 1 if a search request or
response fails. A completed evaluation exits with status 0 even if some queries miss.

## Sources

- [MTEB-French: Resources for French Sentence Embedding Evaluation and Analysis (arXiv 2405.20468v2)](https://arxiv.org/html/2405.20468v2)
- [BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models (arXiv 2104.08663)](https://arxiv.org/abs/2104.08663)
- [Rethinking Chunk Size for Long-Document Retrieval (arXiv 2505.21700)](https://arxiv.org/html/2505.21700v2)
- [Is Semantic Chunking Worth the Computational Cost? (arXiv 2410.13070)](https://arxiv.org/html/2410.13070v1)
- [Are LLM-Based Retrievers Worth Their Cost? (arXiv 2604.03676)](https://arxiv.org/pdf/2604.03676)
- [Sentence Transformers: speeding up inference](https://sbert.net/docs/sentence_transformer/usage/efficiency.html)
- [FAISS wiki: MetricType and distances](https://github.com/facebookresearch/faiss/wiki/MetricType-and-distances)
- Model cards: [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small), [paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), [multilingual-e5-base](https://huggingface.co/intfloat/multilingual-e5-base), [bge-m3](https://huggingface.co/BAAI/bge-m3), [embeddinggemma-300m](https://huggingface.co/google/embeddinggemma-300m), [gte-multilingual-base](https://huggingface.co/Alibaba-NLP/gte-multilingual-base), [static-similarity-mrl-multilingual-v1](https://huggingface.co/sentence-transformers/static-similarity-mrl-multilingual-v1), [jina-embeddings-v3](https://huggingface.co/jinaai/jina-embeddings-v3)

## Platform note: PyTorch and FAISS in one process

The API and the ingestion both load PyTorch (through sentence-transformers) and FAISS in the same process. Each wheel bundles its own copy of the OpenMP runtime.

| Platform | Measured behaviour | Handling |
|---|---|---|
| Linux (`python:3.12-slim`, aarch64, torch 2.15.0+cpu, faiss-cpu 1.16.1) | Works in every import and call order. | None needed. This is what the Docker image runs. |
| macOS arm64 (torch 2.15.0, faiss-cpu 1.16.1) | Without care, the process aborts with `OMP: Error #15` or crashes with a segmentation fault once both libraries have run. | `faiss_compat.py` applies a macOS-only workaround. |

The macOS workaround has three parts, all required: PyTorch is imported before FAISS, the duplicate OpenMP runtime is tolerated (`KMP_DUPLICATE_LIB_OK=TRUE`), and FAISS runs on one thread. PyTorch keeps all its threads. This was checked with the real model in all four import and call orders.

Two limits to state plainly:

- `KMP_DUPLICATE_LIB_OK` is described by the OpenMP runtime itself as unsafe. It is used here only on macOS, for local development, with FAISS held to one thread. The supported runtime is the Linux Docker image.
- `linux/amd64` was not tested, only `linux/arm64`.

Import FAISS through `from app.core.index.faiss_compat import faiss` so the compatibility settings in `app/core/index/faiss_compat.py` apply.
