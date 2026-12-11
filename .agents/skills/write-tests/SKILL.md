---
name: write-tests
description: Writes or updates pytest tests for the Python backend - ingestion (PDF reading, cleaning, chunking), core search (embeddings, vector store, search service, models, config), API routers and the end-to-end ingest-then-search flow - with the shared fixtures and the fast/slow split. Use it whenever Python code is added or changed, when fixing a bug (reproduce it in a test first), when the user asks for tests, coverage or a regression test, or when a test fails and needs to be understood.
---

# Write tests

Tests use pytest, configured in `pyproject.toml` (`testpaths = ["tests"]`, the `slow` marker,
`--import-mode=importlib`). French text is fine as test data (questions, passages);
test names, docstrings and comments are in English.

## Identify the case

- **New code** → write tests for its public behaviour: normal case, edge cases, each error raised.
- **Bug fix** → first a test that reproduces the bug and fails, then the fix, then the test passes.
  The failing run proves the test really catches the bug, so it must fail on an assertion about
  behaviour, not on an `ImportError`: add the function signature first if it does not exist yet.
  Update `docs/` only if the documented behaviour was wrong too. If the fix changes what ingestion
  writes to the index (chunk ids, cleaning, chunking), tell the user to rebuild the index.
  To quote the failure in your answer, keep the assertion lines:
  `uv run pytest <test file> -q 2>&1 | grep -E "^E |failed|passed"`.
- **Refactor** → do not change the tests; they must pass before and after. A test that needs
  changing means behaviour changed: tell the user.

## Checklist

Copy it and tick each step:

```
- [ ] 1. Test file chosen from the table below
- [ ] 2. Behaviours listed: normal case, edge cases, each error
- [ ] 3. One test per behaviour, named test_<behaviour>_<condition>
- [ ] 4. Fixtures from tests/conftest.py; new shared fixtures added there
- [ ] 5. Fast by default: fake model, tmp_path, no network
- [ ] 6. Bug fix only: test seen failing before the fix
- [ ] 7. verify-changes skill (backend scope) passes
```

## 1. Where the test goes

`tests/` mirrors the source tree. Add to the existing file when there is one; creating the test
file named in this table is part of the task and needs no separate approval.

| Code under test | Test file |
|---|---|
| Ingestion pipeline or a module in `app/ingestion/preprocessing/` | `tests/ingestion/test_<module>.py` |
| A module in `app/core/` (`search.py`, `models.py`, `config.py`…) | `tests/core/test_<module>.py` |
| `api/routers/<name>.py` | `tests/api/test_<name>_router.py` |
| App startup, lifespan, exception handlers | `tests/api/test_startup.py` |
| Serving `app/frontend/dist` | `tests/frontend/test_static_files.py` |
| Ingest PDFs, then search through the API | `tests/e2e/test_ingest_then_search.py` |

## 2. How to write a test

```python
"""Tests for `Chunk`."""

import pytest
from pydantic import ValidationError

from app.core.domain.models import Chunk


def test_chunk_is_immutable():
    chunk = Chunk(document_name="report.pdf", page_number=1, chunk_index=0, text="...")

    with pytest.raises(ValidationError):
        chunk.text = "changed"


@pytest.mark.parametrize("page_number", [0, -1])
def test_chunk_rejects_page_number_below_one(page_number):
    with pytest.raises(ValidationError):
        Chunk(
            document_name="report.pdf",
            page_number=page_number,
            chunk_index=0,
            text="...",
        )
```

- Arrange, act, assert, separated by blank lines; no loops or `if` in a test.
- `parametrize` for several inputs of one behaviour, instead of copy-pasted tests.
- Test public functions and their documented errors (`pytest.raises(<DomainError>)`), not private
  helpers: tests that follow the implementation break on every refactor.
- Absolute imports from `app`; a module docstring at the top of each file.

## 3. Fixtures and data

- Shared fixtures live in `tests/conftest.py` (fake embedding model, small index, API client).
  If the one you need is missing, add it there with a docstring so other tests reuse it.
- Default to the fake embedding model: the suite must run in seconds, offline. A test that needs
  the real model carries `@pytest.mark.slow`.
- Write files to `tmp_path`, never to `storage/` or `data/pdfs/`.
- Tiny test PDFs go in `tests/fixtures/`; prefer generating text-only PDFs in a fixture over
  committing binaries when a PDF library is available.
- API tests: create the app, override dependencies with `app.dependency_overrides`, and use
  `TestClient(app)` without `with` so the lifespan (which loads the real model) does not run.
  Startup tests are the exception: see the startup template of the `add-api-endpoint` skill.
- Settings come from `get_settings()`, cached with `lru_cache`: after `monkeypatch.setenv`, call
  `get_settings.cache_clear()` before and after the test, or the value leaks into other tests.

## 4. Run and fix

Run the file you changed first, then the suite:

```bash
uv run pytest tests/<area>/test_<module>.py -q
.agents/skills/verify-changes/scripts/run_checks.sh backend
```

If pytest or a package the tests import is missing, the script prints a `NOTE` or the run fails on
an `ImportError`: suggest `uv add --dev <package>` to the user rather than adding it yourself.
When a test fails, follow the fix loop of the `verify-changes` skill: never skip or weaken a test
to make it pass.

## Common mistakes in this project

| Symptom | Cause |
|---|---|
| A test passes alone but fails in the suite | `get_settings()` cache not cleared after `monkeypatch.setenv` |
| Suite takes minutes or needs the network | Real embedding model used without `@pytest.mark.slow`, or `TestClient` in a `with` block |
| Files appear in `storage/` after a run | Test wrote to the real storage instead of `tmp_path` |
| "Failing" bug test only fails on `ImportError` | The test never exercised the behaviour; add the signature first |
| A test breaks on every refactor | It tests private helpers or internal calls instead of public behaviour |

## Done when

The checklist is fully ticked, the backend checks report no `FAIL` caused by your changes (report earlier failures as `verify-changes` says), and your answer lists the
behaviours now covered (and, for a bug fix, the failing output seen before the fix).
