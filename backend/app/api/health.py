"""Health check API."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.db import get_db
from app.services import secrets
from app.services.ai_providers.registry import list_providers

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("")
def health(db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_ok = False
    configured = sum(
        1 for p in list_providers(settings) if secrets.get_api_key(db, p.id)
    )
    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.app_name,
        "version": settings.version,
        "environment": settings.env,
        "database": "ok" if db_ok else "error",
        "providers_configured": configured,
    }
