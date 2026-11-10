# Installation (Windows PowerShell)

## Prerequisites

- **Python 3.12** — `python --version`
- **Node.js 20+** (tested with 24) — `node --version`
- No GPU, CUDA, or PyTorch required — generation runs via external APIs.

## 1. Automated setup

From the project root:

```powershell
.\scripts\setup.ps1
```

This installs backend Python packages, frontend npm packages, creates `.env`
from `.env.example`, and prepares the SQLite database (Alembic migration).

## 2. Manual setup (equivalent)

```powershell
# Backend
python -m pip install -r backend\requirements.txt

# Frontend
cd frontend
npm install
cd ..

# Environment
Copy-Item .env.example .env    # then edit .env

# Database (creates data\productforge.db)
cd backend
python -c "from app.database.db import run_migrations; run_migrations()"
cd ..
```

## 3. Running

```powershell
.\scripts\dev.ps1
```

or manually in two terminals:

```powershell
# Terminal 1 — backend (API + docs)
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — frontend
cd frontend
npm run dev
```

Open **http://localhost:5173**. Backend docs: http://127.0.0.1:8000/api/docs

## 4. First-run checklist

1. Open **AI Providers** in the sidebar.
2. Expand a provider, paste your API key, **Save**, then **Test connection**.
3. (Optional) **Make default** for your preferred provider.
4. Open **Design Studio**, upload a sketch, adjust settings, **Generate**.

Without any key, the app still works for everything except generation
(uploads, Sketch Lab, materials, projects, history). The offline mock
provider (enabled by default via `PF_ENABLE_MOCK_PROVIDER=1`) lets you
exercise the full generation workflow with clearly-labelled placeholder
images — set `PF_ENABLE_MOCK_PROVIDER=0` to hide it.

## 5. Configuration reference (`.env`)

| Variable | Default | Purpose |
|---|---|---|
| `PF_DATA_DIR` | `data` | storage root for DB + images + logs |
| `PF_HOST` / `PF_PORT` | `127.0.0.1` / `8000` | backend bind |
| `PF_ENABLE_MOCK_PROVIDER` | `1` | expose the offline test provider |
| `PF_MAX_UPLOAD_MB` (via settings class) | `20` | upload size limit |
| `REPLICATE_API_TOKEN` | — | Replicate key |
| `FAL_KEY` | — | fal.ai key |
| `STABILITY_API_KEY` | — | Stability AI key |
| `OPENAI_API_KEY` | — | OpenAI key |
| `GEMINI_API_KEY` | — | Google Gemini key |

## 6. Resetting data

```powershell
# Stop the backend first, then:
Remove-Item -Recurse -Force data\productforge.db, data\productforge.db-wal, data\productforge.db-shm
Remove-Item -Recurse -Force data\uploads\*, data\processed\*, data\generated\*
cd backend; python -c "from app.database.db import run_migrations; run_migrations()"; cd ..
```

## 7. Troubleshooting

| Symptom | Fix |
|---|---|
| `Cannot reach the ProductForge server` banner | backend not running — start it, check `http://127.0.0.1:8000/api/health` |
| Port 8000 already in use | `netstat -ano | findstr :8000`, kill the PID, or set `PF_PORT` and update `frontend/vite.config.ts` proxy target |
| `No API key configured` on generate | add a key on the AI Providers page or in `.env`, then retry |
| `provider_auth_error` on generate | key invalid/expired — re-test on the AI Providers page |
| `provider_rate_limit` | wait and retry; check the provider's rate-limit docs |
| Generation stuck then `interrupted` | the backend restarted mid-job; simply regenerate |
| Upload rejected | file must be a real JPG/PNG/WebP (checked by magic bytes) ≤ 20 MB, longest side ≤ 8192 px |
| npm install fails behind a proxy | configure npm proxy settings, then retry |

## 8. Building for production

```powershell
cd frontend
npm run build          # outputs frontend/dist
npm run preview        # serve the build locally (still proxies /api)
```

For a single-origin deployment, serve `frontend/dist` behind the same
reverse proxy as the backend (forwarding `/api` and `/media`).
