---
name: evaluate-search
description: Measures and explains the quality of the semantic search - writes reference questions with their expected document and page, runs the project's relevance evaluator (Hit@k, MRR@k) on a private API, compares two indexes, and diagnoses why a given query misses its passage with a bundled explain script. Use it whenever the user asks whether search results are good, wants a relevance score or benchmark, reports that a question does not find the right PDF or page ("la recherche ne trouve pas…", "les résultats sont mauvais"), or needs to prove that a change to ingestion, chunking or the model improved search.
---

# Evaluate search relevance

Two bundled scripts, run from the repository root:

```bash
# Score an index on reference questions (starts and stops its own API on a free port)
.agents/skills/evaluate-search/scripts/evaluate_index.sh data/eval/references.json [storage_dir] [top_k]

# Explain the ranking of one query, without the API
uv run python .agents/skills/evaluate-search/scripts/explain_query.py "question" \
  --document "exact document_name.pdf" [--page N] [--top-k 5] [--storage-dir storage]
```

`evaluate_index.sh` wraps the project's evaluator `scripts/evaluate_relevance.py`; its reference
format is documented in `docs/core/model-and-retrieval-choices.md` ("Evaluating the indexed
corpus"). The default reference file is `data/eval/references.json`; ask the user before
committing it, since it describes their local PDFs.

## Identify the case

| The user wants | Steps |
|---|---|
| A relevance score and no reference file exists | 1, 2, 3, 4 |
| A relevance score with an existing reference file | 2, 3, 4, 5 |
| To know why one query misses | 5 only (find the expected page first, see step 5) |
| To compare two indexes or settings | 3 on each index with the same file and `top_k`, then 4 |

## Checklist

Copy it and tick each step:

```
- [ ] 1. Reference cases written from the PDFs themselves (see references/reference-cases.md)
- [ ] 2. Reference file validated: every document_name exists in the index
- [ ] 3. evaluate_index.sh run; exit code 0
- [ ] 4. Results interpreted: Hit@k and MRR@k with counts, document-level hits for page misses
- [ ] 5. Misses diagnosed with a verdict and a next step
```

## Steps

1. **Write reference cases** by reading the documents, not the search results: a question
   written after seeing what search returns only measures that search agrees with itself.
   Follow [references/reference-cases.md](references/reference-cases.md) (how many, which
   kinds of question, how to avoid copying the passage wording). Show the cases to the user
   before the first run: they know which questions matter. If nobody can answer (an
   unattended run), go ahead and list the cases in your final answer so they can be reviewed
   (a compact table; beyond about 20, give the file path and list the misses in full).
   `data/eval/` is not git-ignored: a `git add -A` stages the file, so ask before committing it.
2. **Validate the file**, including a file the user already has. Every `document_name` must
   be exact, including any sub-folder (`evaluate_index.sh` also warns about unknown names):
   ```bash
   uv run python -c "import json; names = {c['document_name'] for c in json.load(open('storage/metadata.json'))}; refs = json.load(open('data/eval/references.json')); print([r['document_name'] for r in refs if r['document_name'] not in names] or 'all names found')"
   ```
   When a name is wrong and the document proves the right one (an indexed file whose text
   answers the question), propose the fix to the user. Without an answer, leave their file
   untouched: evaluate it as it is and a corrected copy outside the repository, give both
   scores, and call the corrected one the search score, since the other counts a typo as a miss.
3. **Run the evaluation.** `evaluate_index.sh` starts a private API on the index you name,
   waits for `GET /health` to answer `ok`, runs the evaluator and stops the API, so it never
   disturbs an API the user is running. Exit `2` means the API did not become ready: the
   script prints `/health` and the log; fix that first (usually a missing or mismatched index).
   When comparing indexes, keep the same reference file and the same `top_k`: otherwise the
   numbers are not comparable.
4. **Interpret.** Hit@k is the share of questions with an expected passage in the top k;
   MRR@k rewards finding it early (rank 1 = 1, rank 2 = 0.5, a miss = 0). With fewer than
   about 20 cases, one question moves Hit@k by 5 points or more: report the counts
   ("17/20"), not only percentages, and do not call a 1-case difference an improvement.
   For a case with a `page_number`, a miss can still return the right document on another
   page: say how many misses are right document, wrong page, since that is a different
   problem (one document dominating its own results). To show what a larger cutoff would
   recover, run the evaluation again with `top_k` 10 rather than guessing from ranks.
   A hit is counted on the page, not on the passage: when a page holds several topics, check
   with `explain_query.py` that the passage found is the one with the answer.
5. **Diagnose each miss** with `explain_query.py` and act on its verdict. When the user names
   no expected page, find it in the document text (`analyze_corpus.py --document NAME`, NAME being the `document_name`), not in
   the search results. The script lists every passage of the target with its rank, which shows
   where an answer is split. Run it without a pipe so its exit code is not lost (zsh has no
   `PIPESTATUS`): `0` means an explanation was printed, whatever the verdict; `2` means bad
   arguments or an unusable index.

   | Verdict | Meaning | Next step |
   |---|---|---|
   | `NOT_INDEXED` | The document is not in the index | Check the name; else ingestion report or `analyze-corpus` |
   | `PAGE_WITHOUT_PASSAGE` | The page produced no passage | Extraction or cleaning lost it: `analyze-corpus`, then `tune-ingestion` |
   | `NEAR_MISS` | At most 0.02 below rank k and at rank 2k or better | Phrasing or a passage cut decides it; check where the answer is split |
   | `FAR_MISS` | Beyond rank 2k, or more than 0.02 below rank k | Read the passage: garbled text, answer split across passages, or vocabulary the document never uses (e5 scores are close together, so the rank matters more than the gap) |
   | `HIT` | The page is found in the explain run | First read the target passages by rank: if the top one does not hold the answer, say where it is (split across passages; a tune-ingestion matter). Otherwise the user saw another index: compare the manifest's `created_at` and `chunk_count` in their API's `GET /health` (the API reads the index once, at startup); when the time of their search is unknown, state it as an assumption. Last, align `top_k` with what they used |

   Also check the reference itself: an ambiguous question, or an answer that sits on a
   different page than labelled, is a wrong reference, not a search failure. Fix the
   reference only when the document proves it wrong, and say so.

## Common mistakes in this project

| Mistake | Consequence |
|---|---|
| Writing questions from the search results | The score measures nothing; write them from the PDFs |
| Copying a sentence of the passage as the question | Lexical overlap inflates the score; real users paraphrase |
| Changing the references between two compared runs | The comparison is invalid |
| Running the evaluator against the user's running API on a rebuilt index | The API reads the index once at startup: it still serves the old one |
| Reporting "MRR 0.85 = 85 % good" | MRR is a rank-weighted mean, not a share of good answers |
| Treating the `score` as a probability | It is a cosine similarity used for ranking; e5 scores cluster between 0.75 and 0.90 |

## Done when

The evaluation ran with exit code 0, and your answer gives Hit@k and MRR@k with counts, the
`top_k` and index used, one line per miss with its verdict and next step, and, for a
comparison, both runs side by side. Changes to code or docs made on the way go through the
`verify-changes` skill.
