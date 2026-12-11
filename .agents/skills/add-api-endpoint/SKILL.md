---
name: add-api-endpoint
description: Adds or changes an HTTP endpoint of the FastAPI backend end to end - contract, Pydantic schemas, router, dependency, domain-error mapping, tests, frontend types and docs/api.md. Use it whenever the user wants a new route, wants to expose data or a feature over the API, or wants to change a request, response, status code or error of an existing endpoint such as POST /search or GET /health, even if they only say "add an API for…" or "the frontend needs…".
---

# Add or change an API endpoint

The API is in `app/api/`. Copy the shape of the existing endpoints:
`routers/search.py` (`POST /search`) and `routers/health.py` (`GET /health`).
Code templates for every step are in [references/templates.md](references/templates.md).

## Identify the case

Steps 1, 7 and 8 always apply. The others apply when their condition holds:

| Step | Apply when |
|---|---|
| 2. Core logic | the work itself changes (not only its HTTP shape) |
| 3. Schemas | a field is added, renamed or removed |
| 4. Router | the route is new or its signature changes |
| 5. Errors | a failure gets a new status code, or a new failure case appears |
| 6. Frontend | a field or a path changes; a renamed or removed field breaks the UI |

A new endpoint needs every step. A new error code (e.g. 503) is a contract change: steps 1, 5, 7, 8.

## Checklist

Copy it and tick each step:

```
- [ ] 1. Contract agreed with the user (method, path, request, response, errors, limits)
- [ ] 2. Logic in the core package, no FastAPI import there
- [ ] 3. Schemas in api/schemas/<resource>.py, re-exported in api/schemas/__init__.py
- [ ] 4. Router in api/routers/<resource>.py, included in create_app (api/main.py)
- [ ] 5. Each new failure case has a domain error in app/core/domain/exceptions.py and a mapping in app/api/errors/handlers.py
- [ ] 6. Frontend: feature types mirror the schemas and vite.config.ts proxies the path
- [ ] 7. Tests in tests/api/test_<resource>_router.py (write-tests skill)
- [ ] 8. docs/api.md updated, then verify-changes skill passes
```

## Steps

1. **Contract first.** State the method, the lowercase path, the request and response bodies
   (JSON fields in `snake_case`), each error with its status code, and any limit or default
   (e.g. what happens above `max_top_k`). Wait for the user's agreement unless the request already
   fixes all of it: the frontend and the docs depend on it, so changing it later costs three files
   instead of one. If you must implement a skeleton the task depends on, implement only what the
   task needs; every behaviour you had to invent is a contract decision to list for the user.
   If nobody can answer (unattended run), pick the most conservative option and list your
   assumptions at the top of your answer.
2. **Logic outside FastAPI.** Put the work in a core module (like `search.py`). The router only
   converts HTTP to a core call and back, so the logic stays testable without an HTTP client.
3. **Schemas.** One Pydantic model per request and response, named `<Action>Request`,
   `<Action>Response`, `<Thing>Item`, each with a docstring. Put validation in `Field(...)`
   so FastAPI answers 422 on its own. Add the models to `api/schemas/__init__.py` and `__all__`:
   routers import from `app.api.schemas`, never from the submodule.
4. **Router.** `router = APIRouter(tags=["<resource>"])`; the function name is a verb
   (`list_documents`), its return annotation is the response model, its docstring is one line.
   Shared objects come from `app/api/runtime/dependencies.py` as `Annotated[..., Depends(...)]` aliases ending
   in `Dep`; add a new alias there instead of writing `Depends` inline. Include the router in
   `create_app`, or the route silently does not exist.
5. **Errors.** A failure is a domain error from `exceptions.py` (subclass of
   `PdfSemanticSearchError`, suffix `Error`), raised by the core or, when the API layer detects it
   (e.g. a service that was not loaded), by a dependency in `app/api/runtime/dependencies.py`.
   `register_exception_handlers` in `app/api/errors/handlers.py` maps it to a status code. Use the code documented in
   `docs/api.md`; if none is documented, propose one. Never raise `HTTPException` from the core:
   the core must not know about HTTP.
   **Failures at startup** (missing or corrupted index, model that cannot load) need a decision:
   either the API refuses to start, or it starts and the affected routes answer 503. If the user's
   request already names the behaviour or the status code, that settles it; otherwise ask. Record
   the choice in `docs/api.md`.
6. **Frontend contract.** Mirror the schemas as TypeScript interfaces in `features/<name>/types/`
   with identical `snake_case` field names. Add the path to `server.proxy` so `npm run dev` reaches the API.
   For UI work, continue with the `add-frontend-feature` skill.
7. **Tests.** Success case, each validation error (422), each mapped domain error. Override
   dependencies with `app.dependency_overrides` so no test loads the real model, except the
   dependency under test: when the error is raised by a dependency, set `app.state` the way the
   lifespan would (e.g. `app.state.search_service = None`) so the real dependency runs. If a path
   cannot be tested yet (its code is still a skeleton), say so in your answer instead of skipping
   it silently. Follow the `write-tests` skill.
8. **Docs and checks.** Document the whole endpoint you touched in `docs/api.md` (in English),
   not only the part you changed: request, response, errors, one JSON example each. Then run the `verify-changes` skill and fix until it passes.

## Common mistakes in this project

| Symptom | Cause |
|---|---|
| 404 on the new route | Router not included in `create_app` |
| `ImportError` on a schema | Model not re-exported in `api/schemas/__init__.py` |
| Router test is slow or downloads a model | `TestClient` used in a `with` block (runs the lifespan) or dependency not overridden; keep `with` for startup tests only |
| ruff `TID252` | Relative import: use `from app...` |
| Works in tests, fails in the browser | Path missing from `server.proxy` in `app/frontend/vite.config.ts` |

## Done when

The checklist is fully ticked, `verify-changes` reports no `FAIL` caused by your changes, and your answer lists the
files changed and the final contract (method, path, status codes).
