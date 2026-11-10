# Architecture

## 1. Overview

ProductForge AI is a two-process application:

- **FastAPI backend** (`backend/app`) — owns the database, image files,
  provider adapters, and the generation pipeline. Serves the REST API under
  `/api/*` and stored images under `/media/*`.
- **React frontend** (`frontend/`) — a single-page app that talks to the
  backend over HTTP. In development, Vite proxies `/api` and `/media` to the
  backend; in production the built `dist/` can be served by any static file
  server (with the same proxy or by hosting both under one origin).

```
┌──────────────┐  HTTP/JSON   ┌──────────────────────────────────────┐
│  React SPA   │─────────────▶│ FastAPI                              │
│  (Vite dev   │              │  ├─ api/ routers                     │
│   or dist/)  │   /media     │  ├─ services/                        │
└──────────────┘─────────────▶│  │   ├─ ai_providers/ (adapters)     │
                              │  │   ├─ generation/ (pipeline)       │
                              │  │   ├─ preprocessing/ (OpenCV/PIL)  │
                              │  │   └─ storage/ (file service)      │
                              │  ├─ models/ (SQLAlchemy)             │
                              │  └─ core/ (config, errors, secrets)  │
                              └───────┬──────────────────┬───────────┘
                                      │                  │
                              ┌───────▼──────┐   ┌───────▼─────────┐
                              │ SQLite (WAL) │   │ External AI APIs│
                              │ + image files│   │ (HTTPS, HTTPX)  │
                              └──────────────┘   └─────────────────┘
```

## 2. Provider abstraction

`services/ai_providers/base.py` defines the contract every provider
implements:

| Method / field        | Purpose                                                    |
|-----------------------|------------------------------------------------------------|
| `id`, `name`, `docs_url`, `capabilities` | identity + provider-level capability summary (drives UI controls) |
| `models()`            | concrete model list with per-model capabilities and pricing notes |
| `validate_request()`  | rejects settings the model does not support (e.g. seed on OpenAI) |
| `test_connection()`   | zero-cost or low-cost credential check                     |
| `generate()`          | performs the actual generation; handles polling/timeouts internally |
| `estimate_cost()`     | documented per-image price estimate                        |

`registry.py` is the single registration point. Adding a provider = one new
adapter module + one line in `ALL_PROVIDERS`. The pipeline, API, and
frontend pick it up automatically (the frontend renders whatever the
`/api/providers` endpoint reports).

### Verified provider behaviours (2026-11, from official docs)

| Provider | Endpoint used | Pattern | Sketch conditioning | Notes |
|---|---|---|---|---|
| Replicate | `POST /v1/predictions` (+poll) | async | FLUX Canny models (edge maps) | `metrics.predict_time`; data URIs ≤256 KB, larger via `/v1/files` |
| fal.ai | `POST queue.fal.run/{model}` (+status/result URLs) | async | `fal-ai/flux-canny[/pro]` | use returned status/response URLs; data URIs accepted |
| Stability AI | `POST /v2beta/stable-image/control/{sketch,structure}` | sync | dedicated sketch endpoint; output matches input size | 5 credits ($0.05)/success; failures not charged |
| OpenAI | `POST /v1/images/edits` | sync | high input fidelity edits (up to 16 ref images) | no seed/negative/strength; `input_fidelity` only on gpt-image-1.5 |
| Google Gemini | `POST /v1beta/interactions` | sync | image+text editing | response image parts parsed defensively |
| Mock (offline) | — | sync | composition overlay | clearly labelled "NOT AI", dev-only |

## 3. Generation pipeline

1. `POST /api/generations` validates the sketch, provider, model, and
   request settings (fail-fast on unsupported options), composes the prompt
   (`services/generation/prompt_builder.py`), inserts a `Generation` row
   (`status=pending`), and schedules the pipeline task.
2. `run_generation()` (asyncio task; the main event loop is captured at
   startup so sync endpoints can schedule safely) marks the row
   `processing`, loads the sketch from disk, resolves the API key
   (env var → encrypted DB value), builds a `GenerationRequest`, and calls
   the adapter.
3. The adapter normalizes the provider response into `GenerationResult`
   (image bytes, job id, cost, raw metadata). Errors are mapped to typed
   exceptions (auth / rate limit / timeout / unavailable / provider error).
4. Output bytes are validated and written to `data/generated/`, `Image`
   rows are created (one per output), and the `Generation` row is finalized
   (`succeeded`/`failed`, duration, cost estimate).
5. The frontend polls `GET /api/generations/{id}` (and `/status` for the
   progress note) until a terminal state.
6. On startup, any generation left `pending`/`processing` by a crash is
   marked `failed` with code `interrupted` — no phantom "running" jobs.

## 4. Secrets handling

- Environment variables take precedence (`REPLICATE_API_TOKEN`, `FAL_KEY`,
  `STABILITY_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`).
- Keys entered in the UI are encrypted with Fernet; the key file lives at
  `data/secret.key` (gitignored). Ciphertext is stored in
  `provider_configs.api_key_encrypted`.
- API responses only ever include a masked form (prefix + last 4 chars).
- Test details are sanitized before being returned.

## 5. Data storage

- Images live on disk (`data/uploads|processed|generated`); the database
  stores relative paths, dimensions, size, and kind. Binaries are never in
  SQLite.
- `/media` is a read-only StaticFiles mount over the data directory.
- File type validation is content-based (magic bytes), not client-declared.

## 6. Database

SQLAlchemy 2.0 typed models; Alembic manages the schema (initial revision
`0001`). Types are deliberately portable (String/Text/JSON/DateTime) so the
same models run on PostgreSQL. `render_as_batch=True` in the Alembic env
keeps future SQLite ALTERs possible. Startup runs `alembic upgrade head`
before seeding defaults (materials, settings).

## 7. Frontend architecture

- `services/api.ts` — single typed fetch client; errors normalized to
  `ApiError { code, status, details }`.
- `hooks/useApi.ts` — TanStack Query wrappers; generation pages poll via
  `refetchInterval`/manual loops while jobs are active.
- `components/ui/` — small shadcn-style kit (Radix primitives + CVA).
- Design tokens are CSS variables (`src/index.css`), consumed by Tailwind
  theme aliases — one source of truth for both themes.
- The Design Studio renders provider/model controls from the capabilities
  reported by the backend, so unsupported controls simply do not appear.

## 8. Error model

All errors return `{"error": {"code", "message", "details"}}` with an
appropriate HTTP status. Provider faults are classified
(`provider_auth_error`, `provider_rate_limit`, `provider_timeout`,
`provider_unavailable`, `provider_error`) and persisted on the generation
row for the history view.
