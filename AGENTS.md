# AGENTS.md — working conventions for this repository

## What this project is
ProductForge AI: a sketch-to-photorealistic product renderer built on
external AI image-generation APIs (no local model training, no PyTorch, no
simulated outputs). Backend: FastAPI + SQLAlchemy/Alembic + SQLite.
Frontend: React 19 + TypeScript + Vite + Tailwind.

## Ground rules
1. **Real generation only.** Never fabricate generation results, progress,
   or test outcomes. The offline mock provider must stay clearly labelled
   ("NOT AI") and images it produces must keep the MOCK RENDER stamp.
2. **No paid API calls** without explicit user approval. Real-API tests are
   gated behind `RUN_REAL_API_TESTS=1` and skipped otherwise.
3. **Secrets**: never hardcode or log API keys; never return full keys from
   any endpoint (masked forms only); never commit `.env`, `data/secret.key`,
   or databases (gitignored).
4. **Provider independence**: provider specifics live only in
   `backend/app/services/ai_providers/<provider>.py`. The pipeline, API
   schemas, and frontend must remain provider-agnostic. New providers are
   registered solely in `registry.py`.
5. **Capabilities drive the UI**: never hard-code provider behaviour in the
   frontend; render controls from the capability dictionaries reported by
   `/api/providers`.

## Layout
- Backend app package: `backend/app` (api/, core/, database/, models/,
  schemas/, services/). Migrations: `backend/alembic`. Tests: `backend/tests`.
- Frontend: `frontend/src` (components/ui, layouts, pages, services, hooks,
  types, lib). Design tokens: `frontend/src/index.css` + `tailwind.config.js`.
- Data (gitignored except .gitkeep): `data/` — uploads/processed/generated,
  `productforge.db`, `logs/`, `secret.key`.

## Commands (Windows PowerShell)
```powershell
# Backend (from backend\)
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
python -m pytest tests\ -v
alembic revision --autogenerate -m "..."   # after model changes

# Frontend (from frontend\)
npm run dev        # http://localhost:5173 (proxies /api and /media)
npm run build      # strict typecheck + build — must pass before commits
npm run lint
```

## Code style
- Backend: type hints everywhere; Pydantic v2 (`model_config =
  ConfigDict`); SQL via SQLAlchemy 2.0 typed mappings; errors via the
  AppError hierarchy (never bare HTTPException in services).
- Frontend: TypeScript strict; function components; TanStack Query for
  server state; classes via `cn()` (clsx + tailwind-merge).
- UI: follow the design system in `src/index.css` — off-white/graphite
  surfaces, one copper accent, 3–8px radii, thin borders, minimal shadows,
  no gradients/glassmorphism/neon. Keep pages visually consistent.

## Commits & docs
- Commit after meaningful milestones (git is initialized; use `main`).
- Keep `PROJECT_STATUS.md` (state, limitations) and
  `IMPLEMENTATION_LOG.md` (concise build log) current.
- Update `docs/` when architecture, providers, or setup change.
