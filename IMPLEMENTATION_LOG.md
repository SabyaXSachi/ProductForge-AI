# IMPLEMENTATION_LOG.md

Concise log of the rebuild from the (empty) workspace to the delivered
API-powered application. Environment: Windows 11, Python 3.12.10, Node 24,
git bash + PowerShell.

## Phase 0 — Inspection
- Workspace directory was **empty**; no legacy code to migrate. Toolchain
  verified (Python 3.12, Node 24, npm 11, git 2.56). Git repo initialized
  (`main`).

## Phase 1 — Provider research (before writing adapters)
- Verified each provider's current API against official docs:
  - Replicate: predictions API (Bearer auth, `Prefer: wait`, poll states,
    `metrics.predict_time`), exact input schemas for `flux-canny-pro` and
    `flux-canny-dev` (extracted from the models' published OpenAPI blobs),
    256 KB data-URI limit + files API.
  - fal.ai: queue API (`Authorization: Key`, status_url/response_url,
    IN_QUEUE/IN_PROGRESS/COMPLETED, data URIs accepted, cancel flow).
  - Stability AI: `/v2beta/stable-image/control/sketch` full form schema,
    Accept-header behaviour, 5-credit fixed cost, error shapes, balance
    endpoint; pricing table (1 credit = $0.01).
  - OpenAI: gpt-image-1 retired 2026-10-23; current edits endpoint with
    `input_fidelity` rules (1.5 supports `high`; 2.x must omit), sizes,
    usage tokens, error/rate-limit docs.
  - Google Gemini: new Interactions API (`x-goog-api-key`,
    `Api-Revision: 2026-05-20`, input parts, response_format image config,
    output image parsing; model roster incl. legacy 2.5-flash-image).

## Phase 2 — Backend foundation
- FastAPI app, pydantic-settings config, rotating file logging, AppError
  hierarchy + handlers, prefixed IDs, SQLite engine (WAL, FKs) with
  Alembic (`0001_initial` handwritten; migrations run at startup before
  seeding).
- Models: projects, generations, images, materials, provider_configs,
  saved_prompts, activity_logs, app_settings.

## Phase 3 — Services & API
- Storage service (magic-byte sniffing, dimension probing, per-kind dirs).
- Preprocessing registry (11 ops) with metadata-driven validation.
- Prompt builder (deterministic composition + negatives).
- Encrypted secrets service (Fernet, env-var precedence, masking).
- Routers: health, projects, images, preprocessing, materials,
  generations (+variations/regenerate/status), providers (config/test/
  defaults), settings (+diagnostics/logs/storage/defaults), analytics.

## Phase 4 — Provider layer
- Adapter contract (base.py): capabilities, models, validate_request,
  test_connection, generate, estimate_cost; shared HTTP helpers with
  error mapping to typed provider errors.
- Adapters: replicate.py, falai.py, stability.py, openai_adapter.py,
  gemini.py, mock_provider.py (clearly labelled, dev-gated) + registry.
- Generation pipeline: asyncio task with captured main loop (safe
  scheduling from sync endpoints), progress notes, cost capture,
  interrupted-run reconciliation.

## Phase 5 — Frontend
- Design system: CSS-variable tokens (off-white/graphite + copper accent),
  Tailwind theme aliases, Inter + JetBrains Mono, compact radii/borders.
- shadcn-style UI kit on Radix primitives (button, input/select/slider/
  switch/dialog/badge/tooltip/spinner/empty-state…).
- App shell with sectioned sidebar (Workspace / Design Tools / System) and
  health indicator; TanStack Query hooks; typed API client.
- Pages: Overview, Design Studio (3-column, capability-driven), Projects +
  detail, History (+detail dialog), Sketch Lab (rail + pipeline + live
  preview), Materials (+detail panel), Variations (builder + polled
  comparison), AI Providers (capability chips, key mgmt, tests), Analytics
  (real data), Settings (defaults, diagnostics, logs).
- Build issues fixed (TS strict unused imports, path alias, Variations
  polling bug found in browser test).

## Phase 8 — Tests & fixes
- Pytest suite (15 passing): API surface, mock end-to-end pipeline,
  variations/regenerate/history/analytics, provider registry, key
  management + masking, secrets roundtrip, prompt builder. Optional real
  API tests gated + skipped.
- Bugs found & fixed by tests: provider-config double INSERT (UNIQUE
  violation), missing `attempt` in API schema, seed validation not
  fail-fast at create time (moved into endpoint), settings wrapper
  double-unwrapping, event-loop scheduling from worker threads, spaces in
  stored filenames breaking media URLs.

## Phase 9 — Integration
- Full stack run: backend :8000 + Vite :5173 (proxied); browser smoke
  test across all pages incl. an in-UI variation generation; verified
  light theme rendering, live data, and error states.

## Phase 10 — Documentation & delivery
- README, AGENTS.md, PROJECT_STATUS.md, this log, and docs/ (architecture,
  installation, api_setup, database, user_guide, testing); PowerShell
  setup/dev scripts; .env.example with placeholders only.

## Git checkpoints
- `e9c57fe` Backend: multi-provider AI layer, DB, preprocessing, pipeline
- `44d8c52` Frontend: design system, layout, all 10 pages
- `test-suite` commit: backend pytest suite + fixes
- final docs commit at delivery.
