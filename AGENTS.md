# AGENTS.md

Guidance for AI coding agents (and humans) working in this repository.
Read it before changing anything.

## 1. Language rule: everything is written in English

Everything an agent produces in this repository is written in **English**:

- Names of folders, files, modules, packages, classes, functions, methods, variables, constants, types, tests.
- Code comments, docstrings, log messages, exception messages.
- Documentation: `README.md`, `docs/**`, `AGENTS.md`, design notes.
- Commit messages, pull request titles and descriptions, TODOs.
- API contract: URL paths, JSON fields, environment variables.

**Single exception:** user-facing interface text. French is the default language and
English is also supported. Store UI strings and accessible labels in
`app/frontend/src/lang/fr.ts` and `app/frontend/src/lang/en.ts`. Read the active catalog
through `useLanguage`.

The indexed PDFs and search queries are data. Sample queries and passages may appear
in tests and fixtures as string values, with English identifiers and comments.

Existing French text in `README.md` and `docs/` predates this rule: translate it to English
when you touch it.

## 2. Project overview

`pdf-semantic-search` indexes public French PDFs locally and lets a user search them
semantically through a FastAPI API and a React frontend.

1. **Ingestion** (`app/ingestion/`): read PDFs page by page, clean
   the text, split it into overlapping chunks, embed them, write the index to `storage/`.
2. **Core** (`app/core/`): embedding model
   (`intfloat/multilingual-e5-small` by default), vector index, query → ranked passages.
3. **API** (`app/api/`): search, index health, corpus and PDF routes. It also
   serves the built frontend (`app/frontend/dist`).
4. **Frontend** (`app/frontend/`): React + TypeScript + Vite + Tailwind.

The project is a recruitment exercise: code structure, readability and documentation
are evaluated as much as results.

## 3. Repository layout

```
app/                       Python package and frontend workspace
  api/                     FastAPI app: routers/, schemas/, errors/, runtime/
  ingestion/               Pipeline and preprocessing/, run with `python -m app.ingestion`
  core/                    Shared configuration, with documents/, domain/, index/ and retrieval/
app/frontend/src/         React application
  features/search/         pages/, components/, hooks/, services/, types/
  features/corpus/         pages/, components/, hooks/, services/, types/
  features/index-status/   components/, hooks/, services/, types/
  features/errors/         pages/, types/
  layout/                  Site-wide page structure
  components/              Shared UI components
  lib/                     Shared helpers (httpClient.ts)
  lang/                    French and English interface catalogs
  hooks/                   Hooks shared across the app
  store/                   Persisted language preference
tests/                     Mirrors the source: ingestion/, core/, api/, frontend/, scripts/, e2e/
scripts/                   One-off tools (relevance evaluation)
docs/                      Architecture, API contract, configuration, testing, ingestion, retrieval, design
data/pdfs/                 Input PDFs (git-ignored)
storage/                   Generated index (git-ignored)
```

## 4. Naming conventions

Follow each language's official convention. The full tables live in
[`docs/architecture.md`](docs/architecture.md#naming-conventions).

| Scope | Rule | Example |
|---|---|---|
| Python module, package, function, variable | `snake_case` (PEP 8) | `vector_store.py`, `read_pdf_pages` |
| Python class | `CapWords`; errors end with `Error` | `VectorStore`, `IndexNotFoundError` |
| Python constant | `UPPER_SNAKE_CASE` | `INDEX_FILE_NAME` |
| React component and its file | `PascalCase` | `SearchForm.tsx` |
| React hook and its file | `camelCase`, `use` prefix | `useSearch.ts` |
| Other TS file, function, variable | `camelCase` | `searchService.ts` |
| TS type / interface | `PascalCase`; props end with `Props` | `SearchFormProps` |
| JSON field | `snake_case`, identical in Python and TS | `top_k`, `page_number` |
| Env variable | `UPPER_SNAKE_CASE`, prefix `PDF_SEARCH_` | `PDF_SEARCH_STORAGE_DIR` |
| Docs file | lowercase `kebab-case`, except `README.md` / `AGENTS.md` | `docs/api.md` |

Functions are named with a verb (`embed_query`, `searchPassages`).

## 5. Code rules

### Python

- Python 3.12, managed with `uv`. Add dependencies with `uv add`, never by editing `uv.lock`.
- **Absolute imports only**, from `app` (ruff `TID252` rejects relative imports).
- API and ingestion may depend on `app.core`. Keep the core independent of the entry points.
- The root `__init__.py` stays import-free so importing the package never loads the model or the index.
- Only `api/schemas/__init__.py` and `ingestion/__init__.py` re-export public names.
- Type-hint every function signature. Every public module, class and function has a docstring.
- Configuration goes through `app.core.config.Settings`. Read environment variables through settings.
- Raise domain exceptions from `app/core/domain/exceptions.py`. The API maps them in `app/api/errors/handlers.py` and renders browser error pages in `app/api/errors/pages.py`.

### Frontend

- Import with the `@/` alias (points to `app/frontend/src/`).
- No `index.ts` barrel files: import each file by its path.
- Put feature pages in `features/<name>/pages/` and keep their components, hooks and services in the corresponding sibling folders. Keep site-wide page structure in `layout/`, shared UI in `components/` and technical helpers in `lib/`.
- Put types shared across a feature in `features/<name>/types/`. Keep component props and other types used by one module next to that module.
- HTTP calls go through `lib/httpClient.ts`, wrapped by a feature service.
- Follow the design spec in [`docs/design/search/README.md`](docs/design/search/README.md).

## 6. Commands

```bash
uv sync                                   # install Python dependencies
uv run ruff check .                       # lint Python
uv run pytest -m "not slow"               # fast tests (slow = real embedding model)
uv run python -m app.ingestion data/pdfs   # build the index
```

```bash
cd app/frontend && npm install
npm run dev                               # Vite dev server, proxies the API paths to :8000
npm run lint
npm run build                             # type-check + build into app/frontend/dist
npm run test:e2e                          # Playwright browser tests
```

```bash
bash .agents/skills/verify-changes/scripts/run_checks.sh   # every check above, one line each
```

Report any command that fails or cannot run, along with the reason.

## 7. Tests

- `tests/` mirrors the source tree; files are `test_*.py`, functions `test_*`.
- Shared fixtures (fake embedding model, small index, API client) go in `tests/conftest.py`.
- Mark tests that load the real model with `@pytest.mark.slow`.
- Put small test PDFs in `tests/fixtures/`, never in `data/pdfs/`.
- See [`docs/testing.md`](docs/testing.md).

## 8. Workflow for agents

- **Discuss before creating.** Propose a structure or plan first; create or rewrite files only
  after the user confirms. Once the user has asked for a task, the files a skill names for it
  (for example the test file of the module being fixed) need no separate confirmation.
- Keep changes small and scoped to the request. Do not reformat unrelated code.
- Update the matching doc in `docs/` when behaviour, the API contract or a convention changes.
- Never commit `data/pdfs/`, `storage/`, `.env`, or `app/frontend/dist/`.
- Run the linter and the relevant tests before declaring a task done, and report failures as they are
  (skill `verify-changes`).

## 9. AI tooling layout (works with any agent)

This file is the **single source of truth**. Each tool reads it directly or through a thin
adapter; never copy its content into a tool-specific file.

| Path | Purpose | Read by |
|---|---|---|
| `AGENTS.md` | Project instructions (this file) | Codex, GitHub Copilot, Cursor, Gemini CLI, Claude Code, and others |
| `CLAUDE.md` | One line, `@AGENTS.md`: imports this file | Claude Code |
| `.agents/skills/<name>/SKILL.md` | Reusable procedures ([Agent Skills](https://agentskills.io/specification) standard) | Codex, GitHub Copilot, Cursor, Gemini CLI |
| `.claude/skills` | Symlink to `.agents/skills` | Claude Code |

Rules:

- A repeatable procedure (verify, add an endpoint, write a test…) is a **skill**, not a prompt file.
  See "Writing a skill" below.
- Standing rules go in this file. If one area needs its own rules, add a nested `AGENTS.md`
  in that folder (for example `frontend/AGENTS.md`); the closest one to the edited file wins.
- Do not add `.github/copilot-instructions.md`, `.cursor/rules/` or `GEMINI.md` copies:
  they would drift from this file.

### Writing a skill

Follow the [Agent Skills specification](https://agentskills.io/specification) and Anthropic's
[skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices).
The existing skills in `.agents/skills/` are the model to copy.

```
.agents/skills/<name>/
  SKILL.md        required: frontmatter + instructions, under 500 lines
  references/     optional: long material read on demand, one level deep from SKILL.md
  scripts/        optional: deterministic steps (checks, generators), runnable as is
  evals/          at least three test cases (prompt.md, case.yaml, graders/)
```

- **Frontmatter.** `name`: lowercase `kebab-case`, max 64 characters, identical to the folder
  name, in the verb form used by the other skills (`add-…`, `write-…`, `verify-…`).
  `description`: third person, says what the skill does **and** when to use it, with the words
  a user would type (French included); max 1,024 characters.
- **Body.** Only what an agent cannot guess from the code: project conventions, order of steps,
  pitfalls. Explain why a rule exists rather than writing it in capitals.
- **Required sections.** "Identify the case" (which steps apply to new work, a change or a fix);
  a checklist to copy; the steps; a fix loop ending with the `verify-changes` skill;
  "Common mistakes in this project"; "Done when".
- **No time-sensitive facts** ("pytest is not installed yet"): write a check the agent can run instead.
- **Test it.** Run each case in `evals/` on a copy of the project, read what the agent did,
  and fix the skill where it hesitated or went wrong.
