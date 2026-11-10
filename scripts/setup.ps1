# ProductForge AI — one-time setup (PowerShell)
# Run from the project root:  .\scripts\setup.ps1
$ErrorActionPreference = "Stop"

Write-Host "== ProductForge AI setup ==" -ForegroundColor Cyan

# 1. Backend dependencies
Write-Host "`n[1/4] Installing Python dependencies..." -ForegroundColor Yellow
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt

# 2. Frontend dependencies
Write-Host "`n[2/4] Installing frontend dependencies..." -ForegroundColor Yellow
Push-Location frontend
npm install
Pop-Location

# 3. Environment file
if (-not (Test-Path ".env")) {
    Write-Host "`n[3/4] Creating .env from .env.example..." -ForegroundColor Yellow
    Copy-Item ".env.example" ".env"
    Write-Host "      -> Edit .env to add your API keys (or use the AI Providers page later)."
} else {
    Write-Host "`n[3/4] .env already exists — skipped."
}

# 4. Data directories + database
Write-Host "`n[4/4] Preparing data directory and database..." -ForegroundColor Yellow
New-Item -ItemType Directory -Force -Path data\uploads, data\processed, data\generated, data\exports | Out-Null
Push-Location backend
python -c "from app.database.db import run_migrations; run_migrations(); print('database ready')"
Pop-Location

Write-Host "`nSetup complete. Start the app with:  .\scripts\dev.ps1" -ForegroundColor Green
