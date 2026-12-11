---
name: add-frontend-feature
description: Builds or changes UI in the React + TypeScript + Vite frontend - a feature folder, component, hook, service call, interface text in both language catalogs, loading/empty/error states and accessibility. Use it whenever the user wants to display something new, change how the search page looks or behaves, add a button, screen, filter or message, translate interface text, or show new API data, even if they only describe the visible result ("je veux voir le score", "ajoute un bouton…").
---

# Add or change a frontend feature

The frontend is in `app/frontend/src/`. `features/search/` is the reference: read the file you are
about to imitate before writing a new one, because the patterns evolve.

## Identify the case

- **New feature** (new data or new screen) → every step.
- **Change to an existing component** → steps 1, 4, 5, 7, plus 6 if the change loads data or adds
  a screen; keep the file's current structure.
- **Text only** (wording, translation) → step 5, then step 7.
- **Needs an endpoint that does not exist** → run the `add-api-endpoint` skill first.

## Checklist

Copy it and tick each step:

```
- [ ] 1. Behaviour checked against the design spec, or agreed with the user
- [ ] 2. Files follow the feature layout in `AGENTS.md`
- [ ] 3. API calls in a service using lib/httpClient.ts; types mirror the JSON exactly
- [ ] 4. Components and hooks follow the naming and import rules below
- [ ] 5. Every visible text and accessible label in lang/fr.ts AND lang/en.ts
- [ ] 6. Loading, empty, error and success states handled and announced (if data or screen)
- [ ] 7. verify-changes skill (frontend scope) passes; design spec updated if behaviour is new
```

## Steps

1. **Design first.** The design spec and mockups in `docs/design/search/` fix layout, states and
   accessibility. If the request is not covered there, describe the intended behaviour to the user
   and wait for their answer before coding (AGENTS.md, "Discuss before creating"): UI changes are
   cheap to discuss and costly to redo. If nobody can answer (unattended run), choose the option
   closest to the spec and list your assumptions at the top of your answer.
   Before displaying an API field, read what it means in `docs/api.md` and `docs/core/`
   (for example, `score` is a similarity used for ranking, not a percentage). When the user's
   wording disagrees with the docs ("pourcentage de pertinence" for a similarity), follow the docs
   and explain the difference in your answer.
2. **Placement.** Follow the frontend layout in [AGENTS.md](../../../AGENTS.md). For example:
   ```
   features/<feature>/
     pages/                screens selected by a route (like pages/SearchPage.tsx)
     types/<feature>Types.ts  shared feature types and API contracts
     services/<feature>Service.ts
     hooks/use<Thing>.ts
     components/<Thing>.tsx
   ```
   Code used by several features goes in `components/`, `hooks/` or `lib/` at the root of `src/`.
3. **API calls.** A service function (verb name: `searchPassages`, `listDocuments`) calls a helper of
   `lib/httpClient.ts`. If the helper for your HTTP verb is missing, add it there rather than calling
   `fetch` in the feature, so error handling stays in one place.
4. **Code rules.**
   - Component: `PascalCase` file and name, named export, exported `<Component>Props` interface.
     Only `App` has a default export.
   - Hook: `use<Thing>` file and name; model its state as a discriminated union on `status`,
     like `SearchState` in `features/search/types/searchState.ts`, so impossible states cannot be represented.
   - Imports always use the `@/` alias, never `./` or `../`; no `index.ts` barrel files.
   - No `any`. Use the feature's API contract interfaces from `types/` for responses.
5. **Interface text.** Add each string to `lang/fr.ts` (the source of truth, French) and the same key
   to `lang/en.ts`. `en.ts` ends with `satisfies typeof fr`, so a key missing in English breaks the
   build. Read text with `const { messages } = useLanguage()` and `messages.<feature>.<key>`;
   use a function for text with a value: `count: (count: number) => ...`. Format numbers and dates
   inside that function with the catalog's locale (`toLocaleString('fr-FR', …)` in `fr.ts`,
   `'en-US'` in `en.ts`), so components never format text themselves.
6. **States and accessibility.** Show loading, empty, error (with a retry when it makes sense) and
   success. Announce updates with `role="status"` and errors with `role="alert"`, keep focus
   predictable after an action, and give controls at least 44 px of height.
7. **Checks and docs.** Run the `verify-changes` skill with the `frontend` scope and fix until it
   passes. If `app/frontend/package.json` has no `test` script, say that no component test exists
   rather than implying one ran. If `curl -sf http://localhost:8000/health` answers, also try the
   states in `npm run dev`; otherwise report the visual check as not run.
   When you added behaviour the design spec did not describe, add it to
   `docs/design/search/README.md` (in English) so the spec stays the reference.

Before editing one component, find every component that renders the same data
(`grep -rn "<field_name>" frontend/src`): the search feature, for instance, renders results in
more than one list, and updating only one leaves the interface inconsistent.

## Common mistakes in this project

| Symptom | Cause |
|---|---|
| Build error in `lang/en.ts` | Key added to `fr.ts` only |
| Text stays French after switching language | String written in the component instead of the catalogs |
| ESLint or review flags an import | `./Thing` instead of `@/features/<feature>/components/Thing` |
| Request fails only in `npm run dev` | Path missing from `server.proxy` in `app/frontend/vite.config.ts` |
| Screen reader says nothing after a search | Result count not in a `role="status"` element |

## Done when

The checklist is fully ticked, the frontend checks report no `FAIL` caused by your changes (report earlier failures as `verify-changes` says), and your answer gives, in
this order: the assumptions or questions for the user (if any), the files changed, the strings
added to both catalogs, then the verification report.
