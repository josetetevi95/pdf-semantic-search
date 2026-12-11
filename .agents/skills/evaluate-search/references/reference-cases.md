# Writing reference cases

A reference case is a question a real user could ask, with the document (and, when it
matters, the page) that answers it. The evaluator counts a hit when that document or page
appears in the top `k` results.

```json
[
  {"query": "Quelle entreprise finance le projet du théâtre ?", "document_name": "convention.pdf", "page_number": 2},
  {"query": "Quand se réunit le conseil municipal en juin ?", "document_name": "ordre-du-jour.pdf"}
]
```

## How many

- At least **20 cases** before comparing two indexes: below that, one case moves Hit@k by
  5 points or more.
- At least **two cases per document**, more for long documents, so that one document does not
  dominate the score.

## Which questions

Mix these kinds, in roughly equal parts, because each one stresses search differently:

| Kind | Example | What it tests |
|---|---|---|
| Fact lookup | "Quel est le montant du mécénat ?" | A precise passage |
| Paraphrase | "Qui paie pour le spectacle ?" (text says "mécène", "financement") | Meaning, not shared words |
| Procedure | "Comment contester une décision du conseil ?" | Answers spread over a paragraph |
| Date or number | "Quelles délibérations ont été votées le 20 mai ?" | Numbers and dates, a known weak spot of dense search |
| Proper name or acronym | "Que dit le document sur la CABM ?" | Rare terms, the other known weak spot |

Write the questions in French, as the users of this corpus would.

## How to write one

1. Read the page as it is indexed, then pick a fact a user would want:
   `uv run python .agents/skills/analyze-corpus/scripts/analyze_corpus.py --document NAME.pdf`
2. Write the question **without copying the sentence** that answers it: change the words,
   keep the meaning. Copying inflates the score through shared words.
3. Set `page_number` when the answer is on one page; omit it when the whole document answers
   (a general "what is this document about" question).
4. Use the exact `document_name` from the index, sub-folder included.
5. Check that the answer is not equally present in another document; if it is, the case is
   ambiguous: rephrase it or drop it.

## What not to do

- Do not derive questions from search results.
- Do not edit a case after seeing that search misses it, unless the document proves the label
  wrong; note every such correction in your answer.
- Do not reuse the cases of `docs/` as they are: they illustrate the format with fictional files.
