# Frontend

Datapolitics uses React, TypeScript, Vite and Tailwind CSS. The quick search and document reader are available at `/`, and the list of indexed documents at `/corpus`.

## Commands

```bash
npm install
npm run dev       # Vite proxies /search, /health, /documents and /assets/ to FastAPI on port 8000
npm run lint
npm run build     # Type-checks the app and outputs to dist/
npm run preview   # Serves dist/ locally, proxies only /search, /health and /documents
npm run test:e2e  # Playwright browser tests, see docs/testing.md
```

For HTML error pages on direct PDF navigation, build the frontend and start FastAPI from
the repository root. Vite forwards requests for the built assets referenced by those pages.

## Source layout

| Path | Responsibility |
| --- | --- |
| `src/main.tsx` | Mounts the app inside the error boundary and registers the optional trial fonts |
| `src/App.tsx` | Selects the page for the current route and sets the document language and title |
| `src/layout/` | Site header, language menu and the error boundary for rendering failures |
| `src/components/` | Shared spinner and status message |
| `src/features/search/pages/SearchPage.tsx` | Query draft and switch between quick search and the reader |
| `src/features/search/components/` | Search form, feedback, result lists, passage reader and PDF link |
| `src/features/search/hooks/` | API request state and mobile reader history |
| `src/features/search/services/` | Search API operations through the shared HTTP client |
| `src/features/corpus/` | `/corpus` page: indexed documents, passage counts and links to available PDFs |
| `src/features/index-status/` | Index readiness status embedded in the search page, read from `GET /health` |
| `src/features/errors/` | Full-page recovery for unknown pages, PDF errors and rendering errors |
| `src/features/<name>/types/` | Types shared across a feature, including API contracts and state |
| `src/lang/`, `src/hooks/useLanguage.ts`, `src/store/languageStore.ts` | Typed French and English catalogs and the persisted language preference |
| `src/index.css`, `src/assets/css/` | Global Tailwind theme, header and search layout |
| `src/assets/` | Welcome illustration and the optional, git-ignored TT Fors Trial fonts |
| `src/lib/` | Shared HTTP client: timeout, error codes and response validation |
| `public/` | Logo served as is |
| `e2e/` | Playwright browser tests |

Use the `@/` alias for TypeScript imports. UI copy, including accessible names, belongs in both catalogs. The interface uses the first browser preference it supports and falls back to French. The language selector saves the user's choice and preserves the search query and document content. Keep search state in the feature and use the shared store for the language preference.

See the [search design](../../docs/design/search/README.md) for the mockups and interaction details.
