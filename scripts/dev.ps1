# ProductForge AI — start backend + frontend in development mode (PowerShell)
# Run from the project root:  .\scripts\dev.ps1
$ErrorActionPreference = "Stop"

Write-Host "== Starting ProductForge AI ==" -ForegroundColor Cyan

# Backend (http://127.0.0.1:8000 — API docs at /api/docs)
Write-Host "Starting backend on http://127.0.0.1:8000 ..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", `
    "cd '$PWD\backend'; python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

# Frontend (http://localhost:5173 — proxies /api and /media to the backend)
Write-Host "Starting frontend on http://localhost:5173 ..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", `
    "cd '$PWD\frontend'; npm run dev"

Start-Sleep -Seconds 4
Start-Process "http://localhost:5173"

Write-Host ""
Write-Host "Backend : http://127.0.0.1:8000  (docs: /api/docs)" -ForegroundColor Green
Write-Host "Frontend: http://localhost:5173" -ForegroundColor Green
Write-Host "Close the two spawned windows to stop the app."
