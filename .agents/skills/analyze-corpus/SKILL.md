---
name: analyze-corpus
description: Analyzes the PDF corpus and the built index with a bundled script - pages without text, characters per page, removed headers and footers, language, file names, passages per document, passage length, duplicates, token budget use, stale or partial index - and turns the figures into findings and recommendations. Use it whenever the user asks what is in the corpus or the index, why a document gives few or bad passages, whether ingestion worked, how to choose chunk size or cleaning rules, or wants statistics, a data analysis or a before/after comparison of two indexes ("analyse les données", "qu'est-ce qu'il y a dans l'index ?", "pourquoi ce PDF donne peu de passages ?").
---

# Analyze the corpus and the index

The script reads the PDFs with the project's own reader and cleaner, so it sees exactly what
ingestion sees, and reads the index files without loading FAISS. It changes nothing.

```bash
uv run python .agents/skills/analyze-corpus/scripts/analyze_corpus.py                 # data/pdfs + storage
uv run python .agents/skills/analyze-corpus/scripts/analyze_corpus.py --tokens        # + tokens per passage (loads the model, ~10 s)
uv run python .agents/skills/analyze-corpus/scripts/analyze_corpus.py --json storage/analysis.json
uv run python .agents/skills/analyze-corpus/scripts/analyze_corpus.py --compare BEFORE.json AFTER.json
uv run python .agents/skills/analyze-corpus/scripts/analyze_corpus.py --document NAME.pdf   # one document as ingestion sees it
```

`--pdf-dir` and `--storage-dir` override the folders from the settings
(`PDF_SEARCH_PDFS_DIR`, `PDF_SEARCH_STORAGE_DIR`). Exit code `2` means unreadable input.

## Identify the case

| The user wants | Do |
|---|---|
| An overview of the corpus or the index, or what to improve | Steps 1 to 5 |
| Whether the index is up to date and complete | Step 1, then the index section and the "Matches index" column |
| To know why one document gives few or bad passages | Steps 1, 2, then step 4 (`--document`) on it |
| To choose or check chunking or cleaning settings | Steps 1 to 3 with `--tokens`, then the `tune-ingestion` skill |
| To compare two indexes (before/after a change) | `--json` on each, then `--compare` |

## Checklist

Copy it and tick each step:

```
- [ ] 1. Script run (with --tokens if chunking is in question); exit code 0
- [ ] 2. Each figure read against the interpretation table below
- [ ] 3. Findings written: fact -> consequence for search -> recommendation
- [ ] 4. Suspicious documents or passages inspected in their actual text
- [ ] 5. Overview requests only: "Observed on the exercise corpus" in docs/ingestion/pdf-failure-modes.md updated
```

## Steps

1. **Run the script** from the repository root. The model loading lines printed by `--tokens`
   (Hugging Face warning, weight loading bar) are noise, not errors. If the report says
   "No index found", analyze the PDFs alone and say the index part needs an ingestion first.
2. **Read the figures** with this table. The thresholds are starting points for this corpus of
   administrative French PDFs, not laws: say so when a figure sits near one.

   | Figure | Healthy | Warning sign and what it means |
   |---|---|---|
   | Unreadable documents | none | Encrypted or damaged PDF: it is skipped, its content is unsearchable |
   | Pages without text | 0 | Scanned pages: no OCR in this project (documented out of scope) |
   | Sparse pages (< 200 letters) | a few covers | Many: slides, forms or partial scans; few useful passages |
   | Pages with images and < 1,000 letters | logos, signatures | Tables, charts or annexes stored as images: their content is not indexed (no OCR) |
   | Chars per page, p10 | > 500 | Low: short pages; passages will often stop at the page end |
   | Removed header/footer lines | page numbers, letterheads | Real content in the examples: the 60 % rule removed text |
   | Not mainly French | none | Another language: e5 is multilingual but the reference questions are French |
   | Case-insensitive collisions | none | Two files would be confused on case-insensitive systems |
   | Same text under another name | none | The same PDF twice: duplicate results. Ask the user which file to keep before indexing |
   | Skipped documents (manifest) | none | Partial index: those files return nothing |
   | Passages per document | grows with pages | A document with many pages and few passages lost text |
   | Short passages (< 100 chars) | a few page ends | Many: noise passages that can outrank real answers |
   | Exact duplicates | 0 | Repeated boilerplate or the same PDF twice: wasted results |
   | Passages filling the token budget | most, for dense text | The budget, not the text, decides the cut: answers may be split |
   | "Stale index" line, "Matches index" = no | absent | The text of a PDF no longer matches its passages, or a PDF is missing or gone: recommend running the ingestion (this skill does not run it) |
   | "modification date after the build" note | absent | Only a date changed (a copy, `touch`): the text is unchanged, no rebuild needed |

3. **Write findings**, not a copy of the report. For each finding: the fact with its number, the
   consequence for search, and one recommendation. Order them by impact on search. Example:
   "135 of 190 passages fill the 256-token budget: answers longer than about 1,000 characters
   are split across two passages. If questions miss half of an answer, try a larger budget
   (tune-ingestion skill)."
4. **Check suspicious items in the text.** Figures point; the text decides. The report lists
   the pages to inspect and the shortest passages with their page. Read a document with
   `--document NAME.pdf`: it prints each page cleaned exactly as ingestion cleans it, with
   its letter and image counts, followed by the passages indexed from that page.
   Cleaning joins each paragraph into one line, so a page can be a single line of several
   thousand characters that a tool output cuts: redirect to a file and read it, or pipe
   through `fold -w 100`.
   - A page with images and little text: say its content is probably in the images and is
     not searchable; open the PDF page to confirm when it matters.
   - Multi-column layout and tables are not measured by the script. Read the cleaned pages
     of the largest documents: interleaved half-sentences mean columns; runs of numbers with
     no labels mean a flattened table.
5. **Close the loop in the docs** when the request was an overview or an analysis of the
   corpus. Update the table "Observed on the exercise corpus" in
   `docs/ingestion/pdf-failure-modes.md` with the new figures and the measurement date (in
   English), so the decisions in the docs rest on measurements. This edit is part of the task
   and needs no separate confirmation. For a row the script cannot answer, say what was
   checked instead of guessing. For a narrow question (one document, is the index up to
   date), do not edit the docs: mention in your answer which rows of that table the figures
   change. Ask the user before changing anything else.

## Common mistakes in this project

| Mistake | Why it matters |
|---|---|
| Analyzing a different folder than the index was built from | Passage counts no longer match the documents: pass the same `--pdf-dir` as the ingestion |
| Reading `metadata.json` or the PDFs with an ad-hoc script | `--document` already shows both, cleaned as ingestion cleans them; raw `read_pdf_pages` text is not what gets indexed |
| Calling the index stale from file dates | Dates change on every copy; the script compares the text, so quote its "Matches index" result |
| Concluding from statistics alone | A "sparse" page may be a meaningful signature page: read it (step 4) |
| Editing ingestion code from this skill | This skill only analyzes; changes go through the `tune-ingestion` skill |

## Done when

The script ran without error, every warning sign in the report is either explained or flagged,
and your answer gives the findings in order of impact, each with a number and a recommendation,
plus the commands you ran. An edit limited to Markdown in `docs/` needs no checks (see the
`verify-changes` scope table).
