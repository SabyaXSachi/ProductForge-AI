"""Settings + diagnostics + health API."""
from __future__ import annotations

import platform
import sys
from pathlib import Path

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.db import get_db
from app.models import ActivityLog, Generation, Image, Material, Project
from app.schemas.providers import AppSettingsOut, DiagnosticsOut
from app.services import secrets
from app.services.ai_providers.registry import list_providers
from app.services.settings_service import get_all_settings, set_setting

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
def read_settings(db: Session = Depends(get_db)) -> AppSettingsOut:
    data = get_all_settings(db)
    settings = get_settings()
    return AppSettingsOut(
        default_provider=data["default_provider"].get("value"),
        default_model=data["default_model"].get("value"),
        default_settings=data["default_settings"].get("value") or {},
        storage={
            "data_dir": str(settings.data_path),
            "max_upload_mb": settings.max_upload_mb,
        },
        mock_provider_enabled=settings.enable_mock_provider,
    )


@router.put("")
def update_settings(payload: dict, db: Session = Depends(get_db)) -> AppSettingsOut:
    if "default_provider" in payload:
        set_setting(db, "default_provider", {"value": payload["default_provider"]})
    if "default_model" in payload:
        set_setting(db, "default_model", {"value": payload["default_model"]})
    if "default_settings" in payload and isinstance(payload["default_settings"], dict):
        current = get_all_settings(db)["default_settings"].get("value") or {}
        merged = {**current, **payload["default_settings"]}
        set_setting(db, "default_settings", {"value": merged})
    return read_settings(db)


@router.get("/diagnostics")
def diagnostics(db: Session = Depends(get_db)) -> DiagnosticsOut:
    settings = get_settings()
    db_file = settings.data_path / "productforge.db"
    providers_configured = 0
    for provider in list_providers(settings):
        if secrets.get_api_key(db, provider.id):
            providers_configured += 1
    errors = db.scalars(
        select(ActivityLog).where(ActivityLog.type.in_(["generation_failed"]))
        .order_by(ActivityLog.created_at.desc()).limit(5)
    ).all()
    return DiagnosticsOut(
        version=settings.version,
        python_version=sys.version.split()[0],
        database_path=str(db_file),
        database_size_bytes=db_file.stat().st_size if db_file.exists() else 0,
        data_dir=str(settings.data_path),
        counts={
            "projects": int(db.scalar(select(func.count(Project.id))) or 0),
            "generations": int(db.scalar(select(func.count(Generation.id))) or 0),
            "images": int(db.scalar(select(func.count(Image.id))) or 0),
            "materials": int(db.scalar(select(func.count(Material.id))) or 0),
        },
        providers_configured=providers_configured,
        recent_errors=[
            {"message": e.message, "created_at": e.created_at.isoformat(), "meta": e.meta}
            for e in errors
        ],
    )


@router.get("/logs")
def read_logs(tail: int = Query(default=100, le=500)) -> dict:
    settings = get_settings()
    log_file: Path = settings.logs_dir / "app.log"
    lines: list[str] = []
    if log_file.exists():
        with open(log_file, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()[-tail:]
    return {"lines": [line.rstrip("\n") for line in lines]}


@router.get("/storage")
def storage_info(db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    counts: dict[str, int] = {}
    sizes: dict[str, int] = {}
    for name, directory in {
        "uploads": settings.uploads_dir,
        "processed": settings.processed_dir,
        "generated": settings.generated_dir,
    }.items():
        files = list(directory.glob("*")) if directory.exists() else []
        files = [f for f in files if f.is_file()]
        counts[name] = len(files)
        sizes[name] = sum(f.stat().st_size for f in files if f.exists())
    return {"counts": counts, "sizes_bytes": sizes, "data_dir": str(settings.data_path)}


@router.get("/defaults")
def default_generation_settings(db: Session = Depends(get_db)) -> dict:
    from app.services.settings_service import get_setting

    return {
        "default_provider": get_setting(db, "default_provider").get("value"),
        "default_model": get_setting(db, "default_model").get("value"),
        "default_settings": get_setting(db, "default_settings").get("value") or {},
    }


@router.put("/defaults")
def update_default_generation_settings(payload: dict, db: Session = Depends(get_db)) -> dict:
    if not isinstance(payload, dict):
        return default_generation_settings(db)
    current = get_all_settings(db)["default_settings"].get("value") or {}
    allowed = {"aspect_ratio", "num_outputs", "quality", "lighting", "background",
               "camera_angle", "style"}
    merged = {**current, **{k: v for k, v in payload.items() if k in allowed}}
    set_setting(db, "default_settings", {"value": merged})
    return default_generation_settings(db)
