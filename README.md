# ProductForge AI — Sketch-to-Photorealistic Product Renderer

ProductForge AI turns hand-drawn product sketches into photorealistic product
renders by sending the sketch and a structured design prompt to an external
AI image-generation API. You choose the provider and model per generation;
the app handles prompt building, request/response normalization, result
storage, history, and analytics.

![Status](https://img.shields.io/badge/status-academic%20project-blue)

## Highlights

- **Multi-provider architecture** — Replicate, fal.ai, Stability AI, OpenAI,
  and Google Gemini adapters behind one internal interface. Adding another
  provider means adding one adapter module; the frontend and generation
  workflow do not change.
- **Real generation only** — every render comes from a live API call. There
  is no fake progress and no simulated output. A clearly labelled offline
  *test provider* (disabled by default in production configs) exists for
  development only and stamps its images "MOCK RENDER".
- **Design Studio** — three-column workspace: sketch on the left, result in
  the centre (with before/after comparison and output strip), design
  settings on the right. Controls adapt to what the selected model actually
  supports (seed, negative prompt, sketch influence, multi-output).
- **Sketch Lab** — real image preprocessing with OpenCV/Pillow: Canny edge
  maps, line art, denoise, background cleanup, crop/resize — with live
  before/after previews and a saveable pipeline.
- **Project library, generation history, material library, design
  variations, analytics** — all backed by a real SQLite database.
- **Secure key handling** — API keys are stored encrypted (Fernet) in the
  local database or supplied via environment variables; they are masked in
  the UI and never returned by the API.

## Tech stack

| Layer    | Technology                                                            |
|----------|-----------------------------------------------------------------------|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, Radix primitives, TanStack Query, React Router |
| Backend  | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, HTTPX        |
| Database | SQLite (WAL) — schema is PostgreSQL-migration-ready                    |
| Images   | Pillow, OpenCV (headless), NumPy                                       |

## Quick start (Windows PowerShell)

```powershell
# 1. One-time setup (Python deps, npm deps, .env, database)
.\scripts\setup.ps1

# 2. Start backend + frontend and open the app
.\scripts\dev.ps1
```

- Frontend: <http://localhost:5173>
- Backend API: <http://127.0.0.1:8000> (docs at `/api/docs`)

Manual start, if you prefer:

```powershell
# Terminal 1 — backend
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — frontend
cd frontend
npm run dev
```

## API keys

Copy `.env.example` to `.env` and fill in what you have — or enter keys on
the **AI Providers** page in the app (stored encrypted in the local
database). Environment variables take precedence:

```
REPLICATE_API_TOKEN=...    # https://replicate.com/account/api-tokens
FAL_KEY=...                # https://fal.ai/dashboard/keys
STABILITY_API_KEY=...      # https://platform.stability.ai/account/keys
OPENAI_API_KEY=...         # https://platform.openai.com/api-keys
GEMINI_API_KEY=...         # https://aistudio.google.com/apikey
```

**No paid API calls are made without your action.** Generating a render
consumes provider credits; cost estimates are shown before/after each run
based on documented per-image pricing. See [docs/api_setup.md](docs/api_setup.md)
for a provider comparison and setup details.

## Project structure

```
ProductForge AI/
  backend/
    app/
      api/            # FastAPI routers (projects, generations, providers, ...)
      core/           # config, logging, errors, utilities
      database/       # engine, session, migrations runner
      models/         # SQLAlchemy models
      schemas/        # Pydantic API schemas
      services/
        ai_providers/ # provider abstraction + adapters + registry
        generation/   # prompt builder, generation pipeline
        preprocessing/# OpenCV/Pillow image operations
        storage/      # file storage service
    alembic/          # migrations
    tests/            # pytest suite (+ optional real-API tests)
  frontend/
    src/
      components/ui/  # design-system components
      layouts/        # app shell (sidebar + top bar)
      pages/          # Overview, Design Studio, Projects, History, ...
      services/       # typed API client
      hooks/          # TanStack Query hooks, theme
  data/               # uploads/, processed/, generated/, productforge.db
  docs/               # architecture, installation, api_setup, ...
  scripts/            # setup.ps1, dev.ps1
```

## Documentation

- [docs/installation.md](docs/installation.md) — detailed setup & troubleshooting
- [docs/api_setup.md](docs/api_setup.md) — provider keys, capabilities, pricing
- [docs/architecture.md](docs/architecture.md) — system design & data flow
- [docs/database.md](docs/database.md) — schema and migration notes
- [docs/user_guide.md](docs/user_guide.md) — feature walkthrough
- [docs/testing.md](docs/testing.md) — test suite & real-API verification
- [PROJECT_STATUS.md](PROJECT_STATUS.md) — current state and known limitations
- [IMPLEMENTATION_LOG.md](IMPLEMENTATION_LOG.md) — build log

## Testing

```powershell
cd backend
python -m pytest tests\ -v          # 15 tests (mock provider, no paid calls)

# Optional real generation tests (PAID — only with credits configured):
$env:RUN_REAL_API_TESTS="1"; $env:STABILITY_API_KEY="..."; python -m pytest tests\test_real_api.py -v
```

## Notes & limitations

- Generation requires at least one configured provider API key with credits.
- Structure fidelity depends on the provider: Canny-conditioned models
  (Replicate/fal FLUX Canny, Stability sketch/structure) follow sketch edges
  closely; OpenAI/Gemini follow layout through high-fidelity editing rather
  than edge locking. Capabilities are shown per model in the app.
- SQLite is used for storage; the schema avoids SQLite-specific types so a
  PostgreSQL migration is straightforward (Alembic manages revisions).
