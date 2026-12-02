# EvalGuard Frontend

EvalGuard is a multi-model LLM evaluation and regression-testing platform. This repository contains the **presentation layer only**, running entirely against a deterministic mock API. The FastAPI backend is a separate, future project.

> **All evaluation results are simulated.** No real LLM calls are made, no API keys are required, and simulated data is labelled "Simulated" in the UI.

## Stack
React 19, TypeScript (strict), Vite, Tailwind CSS 3, Radix primitives (shadcn-style components, hand-written), Lucide, React Router 6, TanStack Query 5 and Table 8, Recharts 2, React Hook Form + Zod, Zustand, PapaParse, Vitest + Testing Library.

## Getting started
```bash
npm install
cp .env.example .env     # defaults to mock mode
npm run dev              # http://localhost:5173
```

| Command | Purpose |
|---|---|
| `npm run dev` | Dev server |
| `npm run build` | Type-check and production build |
| `npm run typecheck` | `tsc -b --noEmit` |
| `npm run lint` | ESLint |
| `npm test` | Vitest (logic, mock API, file parsing, route smoke tests) |

## Environment variables
```
VITE_API_BASE_URL=http://localhost:8000/api/v1
VITE_USE_MOCK_API=true
```
Set `VITE_USE_MOCK_API=false` to use the HTTP implementation (`src/services/api/httpApi.ts`).

## Architecture
```
src/
  app/            router (lazy routes) + providers (query client, theme)
  components/     ui (primitives), layout (shell/sidebar/header), common, charts, tables
  features/       overview, projects, datasets, models, experiments, evaluation (live), comparison, regressions, quality-gates, activity, settings
  services/api/   Api interface (types.ts), HTTP client, httpApi.ts, index.ts (mock/real switch)
  services/mock/  localStorage-backed mock API + db
  mocks/          seeded data, deterministic RNG, simulated result generator
  lib/            pure logic: regression math, quality gates, dataset validation, stats
  schemas/        Zod schemas   stores/ Zustand (ui, toast, settings)   types/ domain types
```
Deviations from the suggested structure: a single typed `Api` interface in `services/api/types.ts` replaces per-resource service files, and `lib/` holds testable domain logic.

## Mock data behaviour
- Seeded on first load: 3 projects, 5 datasets (multiple versions), 5 model configs, 14 experiments (completed, running, queued, partial, failed, cancelled), baselines, 6 quality gates, activity events.
- Results, scores, logs and summaries are **pure functions of seeds** (`src/mocks/results.ts`), so they never change on refresh.
- User-created entities persist in `localStorage` (`evalguard.mock.db.v1`). Settings > Reset restores the seed. Uploaded datasets keep at most 500 cases per version in the browser; the true count is recorded.
- Credentials are never stored: model configs hold only a reference such as `secret://my-key`, and the form rejects values that look like raw API keys.
- The live monitor simulates execution with timers that are cleared on unmount.

## Backend integration
Implement the routes mapped in `src/services/api/httpApi.ts` (`/projects`, `/datasets`, `/datasets/upload`, `/datasets/{id}/versions`, `/models`, `/experiments`, `/experiments/{id}/{results,cancel,retry,logs}`, `/regressions`, `/quality-gates`, `/activity`). These are **provisional contracts**, not an existing backend. Aggregation currently done in the mock (experiment `summary`, regression comparison) should be returned by the backend with the same shapes in `src/types`.

## Known limitations
- Not verified in a real browser here; visual design, light theme and responsive layouts have not been visually inspected. Route smoke tests run in jsdom only.
- The experiment wizard validates with Zod via `safeParse` and local state rather than React Hook Form.
- Tables paginate client-side; no virtualization. The wizard previews the first 100 cases.
- Pass/fail uses the correctness score against a threshold; embeddings, JSON schema checks and LLM judging are simulated.
- No authentication, CI/CD execution, or real provider connectivity. The GitHub Actions snippet is illustrative.
- Fonts load from Google Fonts with system fallbacks.
