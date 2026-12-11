---
name: tune-ingestion
description: Changes how PDFs are read, cleaned or split into passages - a badly extracted PDF, a cleaning rule (headers, hyphens, noise), chunk size or overlap - and proves the effect by building a candidate index next to the current one and comparing corpus statistics and search relevance before and after. Use it whenever the user wants to fix a document that indexes badly, improve passage quality, change chunking settings, add or adjust a cleaning step in app/ingestion/, or rebuild the index after such a change ("ce PDF est mal découpé", "augmente la taille des passages", "améliore l'ingestion").
---

# Tune ingestion

`app/ingestion/pipeline.py` coordinates ingestion and builds the manifest. The modules in
`app/ingestion/preprocessing/` extract page text (`pdf_reader.py`), clean it
(`text_cleaning.py`), and split it into passages within the token budget (`chunking.py`).
Settings come from `app.core.config.Settings` (`PDF_SEARCH_CHUNK_SIZE_TOKENS`,
`PDF_SEARCH_CHUNK_OVERLAP_TOKENS`, …).

The rule of this skill: **measure before, change one thing, measure after, keep it only if it
helps.** Ingestion changes are easy to make and hard to judge by eye; a cleaner text that
loses answers is a regression.

## Identify the case

| Change | Where | Extra steps |
|---|---|---|
| A cleaning or extraction rule | `preprocessing/text_cleaning.py`, `preprocessing/pdf_reader.py` | Test first (`write-tests` skill) and add a row in `docs/ingestion/pdf-failure-modes.md` |
| Chunk size or overlap | Try with environment variables; then the default in `config.py` | `docs/core/model-and-retrieval-choices.md` (Chunking) and `docs/engineering-decisions/configuration.md` |
| The layout of the files in `storage/` | `vector_store.py`, `pipeline.py` | Bump `INDEX_FORMAT_VERSION`; old indexes are then refused with a rebuild message |
| The embedding model or its prefixes | Not this skill | A model decision belongs in `docs/core/model-and-retrieval-choices.md`: ask the user first |

## Checklist

Copy it and tick each step:

```
- [ ] 1. Baseline saved: analysis JSON + relevance run on the current index
- [ ] 2. Hypothesis written: the change, the metric it should move, the risk
- [ ] 3. One change made (code with a test first, or settings via environment variables)
- [ ] 4. Candidate index built in storage/candidate (current index untouched)
- [ ] 5. Candidate measured: --compare report + relevance run with the same references and top_k
- [ ] 6. Decision: keep (better or equal relevance, target metric improved) or revert
- [ ] 7. Kept: made permanent, docs updated, user asked before rebuilding storage/
- [ ] 8. verify-changes skill passes (when code or tests changed)
```

## Steps

1. **Baseline.** Measure the index in service before touching any code: once the cleaning
   or reading code changes, `analyze_corpus.py` reports the old index as stale (its passages
   no longer match the new cleaning), which is expected but useless as a baseline.
   ```bash
   uv run python .agents/skills/analyze-corpus/scripts/analyze_corpus.py --tokens --json storage/analysis-before.json
   .agents/skills/evaluate-search/scripts/evaluate_index.sh data/eval/references.json storage 5 > storage/eval-before.txt
   ```
   Redirect to a file instead of piping into `tee`: a pipe hides the exit code, and zsh has
   no `PIPESTATUS`.
   Without a reference file:
   - for chunk settings or any change that touches every document, write one first with the
     `evaluate-search` skill (about 20 to 30 cases). It is most of the work: say so;
   - for a fix limited to a few pages (noise, one badly read document), write 3 to 5 questions
     about those pages and run `explain_query.py` on them before and after, in a loop that
     saves each output under `storage/` (for example `storage/explain-before-1.txt`). Judge
     by rank: a score gap that narrows without a rank change is a weak signal, say so.
   Files written under `storage/` stay out of git; `data/eval/references.json` does not.
2. **Hypothesis.** Write it down before coding, in one sentence: "Removing the `Page X sur Y`
   footer from the convention should remove its 7 short passages and keep Hit@5." A change
   without an expected effect cannot be judged.
3. **One change.**
   - Code: write the failing test first in `tests/ingestion/test_<module>.py` (`write-tests`
     skill), with a short text that reproduces the case, then change the code. Keep rules
     general: a rule written for one file name is a hack.
   - Settings: do not edit `config.py` yet; set the variables for the candidate build only
     (step 4). Overlap must stay below the size. The size is also capped by the model's input
     limit (`pipeline.py` uses the smaller of the two, and the manifest records the size
     actually used): read `chunk_size_tokens` in the candidate's manifest and report it when
     it differs from what was asked.
4. **Candidate index**, next to the current one, so the API and the baseline stay valid:
   ```bash
   uv run python -m app.ingestion data/pdfs --storage-dir storage/candidate
   # settings trial: PDF_SEARCH_CHUNK_SIZE_TOKENS=384 PDF_SEARCH_CHUNK_OVERLAP_TOKENS=64 uv run python -m ...
   ```
   Read the ingestion summary: skipped documents or a lower passage count than expected stop
   here. The tokenizer warning "Token indices sequence length is longer than the specified
   maximum" comes from counting tokens on whole pages before splitting them: it is harmless. Embedding is the slow step on CPU; the pipeline logs its progress every 256 passages.
5. **Measure the candidate** with the same references and `top_k` as the baseline:
   ```bash
   uv run python .agents/skills/analyze-corpus/scripts/analyze_corpus.py --tokens --storage-dir storage/candidate --json storage/candidate/analysis.json
   uv run python .agents/skills/analyze-corpus/scripts/analyze_corpus.py --compare storage/analysis-before.json storage/candidate/analysis.json
   .agents/skills/evaluate-search/scripts/evaluate_index.sh data/eval/references.json storage/candidate 5 > storage/candidate/eval.txt
   ```
   Below the metrics table, `--compare` counts the passages that differ and lists their
   pages: a targeted fix can change a few passages and no statistic, and the list shows
   whether it touched only the pages it aimed at.
6. **Decide** question by question, not on the totals alone: list the questions gained and
   lost, and run `explain_query.py` on each against both indexes.
   - Keep when more questions are gained than lost, or when nothing is lost and the problem
     of the hypothesis is gone (the noise lines removed, the lost page now indexed).
   - Equal totals with questions swapped is not an improvement: keep the current settings and
     report the trade-off; a fewer-passages count alone is not a gain.
   - Otherwise revert and say what you learned: a measured "no" is a useful result. Record
     it in one sentence with the numbers in the doc section that discusses the setting or
     failure mode, so nobody runs the same trial again.
   - A question only counts as lost when the passage found before held the answer: check it
     with `explain_query.py` (a hit is counted on the page, not on the passage).
   Leave `storage/candidate` in place (git-ignored) and name it in your answer, so the user
   can rebuild from it or delete it.
   With fewer than about 20 questions, call a gain of one or two questions a weak signal.
7. **Make it permanent.**
   - Settings: change the default in `config.py` to the value actually used (the manifest's,
     never one above the model limit) and update the docs listed in "Identify the case"; add
     the variable's row there if it is missing.
   - Docs: give the measured before/after numbers, in English. In
     `docs/ingestion/pdf-failure-modes.md`, update the row of the failure mode (its handling
     and its level: Handled, Detected or Documented) or add one, and say it was observed in
     the corpus.
   - Index: replacing `storage/` changes what the user's API serves. Ask first, unless the
     request already says to rebuild it; then rebuild with
     `uv run python -m app.ingestion data/pdfs` and remind the user to restart
     the API: it reads the index once, at startup. If nobody can answer, leave `storage/` as
     it is and give the rebuild command in your answer.
8. **Checks.** When code or tests changed, run the `verify-changes` skill (backend scope)
   and fix until it passes. A trial that only added Markdown or `data/eval/` needs none.

## Common mistakes in this project

| Mistake | Consequence |
|---|---|
| Building the candidate into `storage/` | The baseline and the user's index are lost; always use `--storage-dir storage/candidate` |
| Changing two things at once | No way to tell which one helped or hurt |
| Different references or `top_k` between runs | The comparison is meaningless |
| Changing chunk settings and only restarting the API | Search does not check chunk settings, only the model: the old passages are served until a rebuild |
| Judging a cleaning rule on one document | The 60 % header rule and the hyphen rule apply to every document: check the `--compare` report for all of them |
| Changing the storage layout without bumping `INDEX_FORMAT_VERSION` | Old indexes load and fail later in confusing ways |

## Done when

Your answer shows the hypothesis, the before/after table (`--compare`) and both relevance
results with counts, the decision and its reason, the files changed, and whether `storage/`
was rebuilt (or that the user must approve it). `verify-changes` reports no `FAIL` caused by
your changes.
