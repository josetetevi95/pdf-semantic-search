---
name: verify-changes
description: Runs every quality check of the project (ruff lint and format, pytest, ESLint, TypeScript build) with one script, fixes what fails, and reports each result honestly. Use it after any code change, before saying a task is done, before a commit or pull request, and whenever the user asks to verify, check, test, validate or "make sure it works" (in French too - "vérifie", "teste", "est-ce que ça passe ?").
---

# Verify changes

One script runs the checks and prints one line per check: `PASS`, `FAIL`, `SKIP` or `NOTE`.

```bash
.agents/skills/verify-changes/scripts/run_checks.sh             # all checks
.agents/skills/verify-changes/scripts/run_checks.sh backend     # ruff lint + ruff format check + pytest
.agents/skills/verify-changes/scripts/run_checks.sh frontend    # ESLint + TypeScript build
.agents/skills/verify-changes/scripts/run_checks.sh all --slow  # also tests that load the real model
```

Run the script instead of typing the commands yourself: it copes with missing tools
(it runs pytest in a temporary environment when pytest is not a dev dependency), it prints
the end of each failing log, and it gives the same report whichever agent runs it.
Exit code `0` means nothing failed; `1` means at least one check failed.

## Identify the case: choose the scope

| You changed | Scope |
|---|---|
| `app/api/`, `app/core/`, `app/ingestion/`, `tests/`, `scripts/`, `pyproject.toml` | `backend` |
| `app/frontend/` | `frontend` |
| Both, or you are not sure | `all` (about 10 seconds) |
| Only Markdown in `docs/` or data files (`data/eval/`) | Nothing to run: say so in the report |

Add `--slow` only when the change touches `app/core/retrieval/`, `app/core/index/`
or `ingestion/`: those tests download and load the real embedding model.

## Fix loop

Copy this checklist and tick it as you go:

```
- [ ] Before editing (when you can): run the script once and note what already fails
- [ ] After editing: run the script with the right scope
- [ ] For each FAIL: read the error, find the cause, fix it
- [ ] Run the script again
- [ ] Repeat until no FAIL remains, or stop after 3 rounds on the same error
- [ ] Write the report
```

How to fix, and why it matters:

- **Fix the code, not the check.** Adding `# noqa`, `# type: ignore`, `@ts-ignore`,
  `eslint-disable`, `pytest.mark.skip`, weakening an assertion or editing the lint config
  hides the problem from whoever reviews this project. If a rule looks wrong for one case,
  stop and ask the user.
- **Decide which side is wrong.** When a test fails, compare the code and the test with the
  intended behaviour (the user's request, `docs/`), not with whichever is easier to change.
- **Safe automatic fixes, on your files only.** For unused imports, import order and formatting,
  run `uv run ruff check --fix <files you changed>` and `uv run ruff format <files you changed>`,
  then re-read the diff. Running them on `.` would also rewrite files you did not touch.
- **Leave other people's failures alone.** A failure in a file you did not touch may be someone
  else's work in progress: report it, do not fix it silently. The run before your edits tells you
  which failures were already there. If the fix is trivial (one formatting line), offer it as a
  question in your report instead of applying it. The check stays `FAIL` in the report;
  add that your own files pass (for example `uv run ruff check <your files>`), so the reader knows
  the failure is not yours. Files under `.agents/skills/*/evals/` are deliberately broken test
  material for the skills: never "fix" them.
- **Three rounds on the same error means the approach is wrong.** Stop, explain what you tried
  and what you think the cause is.

## Report

Write the report in the user's language, with this structure:

```
Checks (scope: all)
- ruff: PASS
- ruff-format: PASS
- pytest: SKIP - no tests collected
- eslint: PASS
- build: FAIL - app/frontend/src/features/search/types/searchTypes.ts:12 Type 'string' is not assignable to type 'number'
Your files: app/core/retrieval/search.py - ruff PASS, ruff-format PASS
Already failing before your changes: none
Fixed during verification: removed an unused import in search.py
Not run: none (in scope); out of scope: none
```

"Not run" lists checks of the chosen scope that could not run, with the reason. Checks outside
the scope (e.g. ESLint after a backend-only change) go under "out of scope".

`SKIP` and `NOTE` are not `PASS`: repeat them as they are. Never report a check as passed
when it did not run.
