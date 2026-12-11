# PDF failure modes and how ingestion handles them

This document lists what can go wrong when real-world PDFs are ingested, and what the ingestion program does in each case.

> **Scope.** These cases describe the ingestion path and known limits. Most were listed before the corpus was available. The cases actually observed on the exercise corpus are in [Observed on the exercise corpus](#observed-on-the-exercise-corpus).

## Principles

1. **One bad PDF never stops the others.** A file that cannot be read is skipped and the run continues.
2. **Nothing is lost silently.** Every skipped file and every degraded page is counted and reported.
3. **Build before publishing.** The previous index stays in place while the inputs are read and embedded. Write the new files only after the new index has been built in memory.
4. **Good enough beats perfect.** The exercise statement warns that extracted text will contain artefacts and asks not to over-invest in cleaning. Most quality issues are therefore detected or documented, not fixed.

## Handling levels

| Level | Meaning |
|---|---|
| **Handled** | The code deals with the case and produces a correct result. |
| **Detected** | The code notices the case, reports it, and carries on. The result is degraded but known. |
| **Documented** | The code does nothing special. The limitation is stated in this document. |

## 1. File level

| Case | What goes wrong | Handling | Level |
|---|---|---|---|
| Empty (0 byte) or truncated file | The PDF reader raises an error. | Skip the file, record the reason. | Handled |
| Not a PDF (an image or Word file renamed to `.pdf`) | The PDF reader raises an error. | Skip the file, record the reason. | Handled |
| Corrupted PDF (broken internal structure) | Error, or only some pages are readable. | Skip the file if the reader raises an extraction error. | Handled |
| Password-protected PDF | Text cannot be read. | Try the empty password, otherwise skip and record. | Handled |
| Stray files (`.DS_Store`, `~$report.pdf`, other extensions) | Noise in the input folder. | Only read `*.pdf`, ignore hidden files. | Handled |
| Upper-case extension (`.PDF`) | The file is missed. | Match the extension case-insensitively. | Handled |
| Same file name in two sub-folders | Passages from two documents are mixed up. | `document_name` is the path relative to the input folder. | Handled |
| Accented file names (macOS and Linux encode them differently) | The same name no longer compares equal across systems. | Normalise file names to Unicode NFC. | Handled |
| Same PDF stored under two names | Duplicate results. | None. A content hash per file would detect it. | Documented |
| Very large PDF (thousands of pages) | Slow ingestion, high memory use. | Extract page by page. Text and embeddings are kept in memory during the build. Progress is logged every 256 embedded passages; an interrupted run starts again from the beginning. | Documented |

## 2. Text extraction

| Case | What goes wrong | Handling | Level |
|---|---|---|---|
| Scanned PDF with no text layer | No text is extracted. | Report the document as having no extractable text. OCR is out of scope. | Detected |
| Mixed PDF (some scanned pages) | Those pages are missing from the index. | Count pages without text per document. | Detected |
| Poor OCR layer already embedded | Misspelt words (`rnaire` for `maire`). | None. | Documented |
| Font without a character map | Extracted text is gibberish. | Skip passages with no letters and count pages that yield no passages. | Detected |
| Multi-column layout | Sentences from different columns are interleaved. | None. A layout-aware extractor would fix it. | Documented |
| Tables | Numbers are flattened into a line with no structure. | None. | Documented |
| Repeated headers and footers | The same line appears in every passage. | Compare the first and last lines of pages with at least three lines. Remove an edge line present in the same position on at least 60% of eligible pages, with at least three eligible pages. Numbers are ignored in the comparison, so `Page 3 / 12` matches `Page 4 / 12`. Limits: only one line is removed at each edge, and a real sentence that ends most pages (`Fait à Lyon.`) or starts them (`Article 3`) is removed too. | Handled |
| Footnotes | A footnote lands in the middle of a sentence. | None. | Documented |
| End-of-line hyphenation (`budg-` / `et`) | Words are split in two. | Rejoin them during text cleaning. The hyphen is kept when the line break goes from a lowercase to an uppercase letter (`Saint-` / `Denis`). Limit: a lowercase compound cut at its hyphen (`peut-` / `être`) loses it. | Handled |
| Ligatures and special spaces (`ﬁ`, non-breaking space) | Words are not recognised. | Normalise text to Unicode NFKC. | Handled |
| Words glued together, or letter-spaced titles (`R A P P O R T`) | Words cannot be found. | None. | Documented |
| Table of contents with dot leaders | Passages with little real content. | Passages with letters may still be indexed. | Documented |
| Blank pages, watermarks (`DRAFT`) | Empty or noisy passages. | Skip empty pages. Watermarks are not removed. | Handled / Documented |

## 3. Content and languages

| Case | What goes wrong | Handling | Level |
|---|---|---|---|
| Document in another language | Nothing: the embedding model is multilingual. | None needed. | Handled |
| Passage mixing two languages | The vector is less sharp. | None. | Documented |
| French question, English passage | Expected to work, but less reliably than within one language. | None. | Documented |
| Debates: speaker name separated from the speech | The passage no longer says who is speaking. | None. Chunking by speaker turn would fix it. | Documented |
| Acronyms, article numbers, rare proper nouns | Poorly matched by meaning alone. | None. Hybrid search (keywords + vectors) would help. | Documented |
| Same text reused in several reports | Near-identical results. | None. Near-duplicate removal would help. | Documented |
| Legal notices and boilerplate | Uninformative passages can rank well. | None. | Documented |
| Numeric tables and annexes | Vectors carry little meaning. | None. | Documented |

## 4. Chunking and the embedding model

| Case | What goes wrong | Handling | Level |
|---|---|---|---|
| Passage longer than the model limit (512 tokens) | The model silently ignores the end of the text. | Chunk sizes are measured in model tokens and kept under the limit. | Handled |
| Tiny passage (a title, a page number) | Noise in the results. | Require at least one letter. Short titles may be indexed. | Handled / Documented |
| Almost empty page | Useless passage. | Count pages that yield no passage. | Detected |
| Sentence spanning two pages | The sentence is split across two passages. | Accepted: a passage never crosses a page, so the page number stays exact. | Documented |
| Text without punctuation (lists, tables) | No natural place to cut. | Cut at the maximum size. | Handled |

## 5. Runtime

| Case | What goes wrong | Handling | Level |
|---|---|---|---|
| Input folder missing, or no PDF in it | Nothing to index. | Clear error message, non-zero exit code. | Handled |
| Every PDF fails | The index would be empty. | Keep the previous index, exit with an error. | Handled |
| Some PDFs fail | The index is partial. | Continue, list the skipped files. | Detected |
| Ingestion interrupted during publication | The index files can be from different runs. | Each file is replaced atomically, the manifest last. The manifest stores the SHA-256 of the two other files; loading a mixed index fails with `index_corrupted` instead of returning wrong passages. Rerun ingestion. | Detected |
| No network and no cached model | The model cannot be downloaded. | `EmbeddingModelError` with a clear message. The Docker image includes its model. | Handled |
| Disk full or missing permissions | Files cannot be written. | Exit with an error. Free space or fix permissions and rerun ingestion. | Handled |
| Hostile PDF (endless loop, decompression bomb) | The process hangs or runs out of memory. | None. A per-file time limit belongs in production. | Documented |

## Ingestion report

The ingestion program logs one line per document and prints a final summary.

- for each indexed document: pages read, pages that yield no passage, passages produced;
- for each skipped document: the reason;
- progress every 256 embedded passages;
- in the summary: documents and passages indexed, and the number of skipped documents.

The manifest records the model, chunking settings and indexed document and passage counts.
It also lists the skipped documents by name (`skipped_documents`), so a partial index can be
recognised after the run. The console output gives the reason for each skipped file.

The manifest also stores the SHA-256 of `index.faiss` and `metadata.json`
(`index_sha256`, `metadata_sha256`). The API checks them at startup, which costs about
one extra read of both files. An index written before this check existed (format
version 1) is refused with a message asking to run the ingestion again.

## Deliberately out of scope

These would improve results but do not fit a 2 to 4 hour exercise:

- **OCR** for scanned documents.
- **Layout-aware extraction** for columns and tables.
- **Speaker-aware chunking** for debates and hearings.
- **Duplicate detection**, by file hash and by passage similarity.
- **Hybrid search** for exact terms such as acronyms and article numbers.
- **Per-file time and memory limits** against hostile or pathological PDFs.

## Observed on the exercise corpus

Measured on 2026-12-11 on the seven exercise PDFs, with the default settings, using
`.agents/skills/analyze-corpus/scripts/analyze_corpus.py --tokens`.

| Question | Observation |
|---|---|
| Documents and pages | 7 documents, 64 pages. One document has 47 pages; the six others have 2 to 7. |
| Pages without extractable text | None. 3 pages are sparse (under 200 letters) and 6 pages combine images with under 1,000 letters. |
| Scanned, encrypted or unreadable documents | None. Every document was indexed. |
| Page density | Dense: a median of about 2,300 characters per page (10th percentile 764, 90th 3,420). |
| Repeated headers and footers | One document: the page footer `N sur 7` was removed. |
| Language | Every document is mainly French. |
| File names | One name contains accents. No two names collide when case is ignored. |
| Passages | 190 passages, a median of 255 tokens and 958 characters; 135 fill the 256-token budget. One passage is under 100 characters, and none is an exact duplicate. |
| Tables | Present: the shortest passages are table rows flattened into one line (for example in `260520_TABLEAU_DELIBERATIONS_SIGNE.pdf`), as described in [Text extraction](#2-text-extraction). The script does not detect multi-column layout. |

The current defaults (256 tokens, 40 of overlap) are kept: no page is lost, header removal
fires only where a real footer repeats, and passages use the token budget. Relevance on
this corpus has not been measured yet: see the
[evaluator](../core/model-and-retrieval-choices.md#evaluating-the-indexed-corpus).
