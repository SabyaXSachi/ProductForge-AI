"""AI provider management API: list, configure keys, test connection."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import NotFoundError, ValidationError
from app.database.db import get_db
from app.models import AppSetting, ProviderConfig
from app.schemas.providers import (
    AppSettingsOut,
    AppSettingsUpdate,
    ModelInfo as ModelInfoSchema,
    ProviderConfigUpdate,
    ProviderInfo,
    ProviderTestResult,
)
from app.services import secrets
from app.services.ai_providers.registry import get_provider, list_providers
from app.services.settings_service import get_setting, set_setting

router = APIRouter(prefix="/api/providers", tags=["providers"])


def _provider_info(db: Session, provider) -> ProviderInfo:
    cfg = db.get(ProviderConfig, provider.id)
    has_env = secrets.has_env_key(provider.id)
    key_present = has_env or bool(cfg and cfg.api_key_encrypted)
    return ProviderInfo(
        id=provider.id,
        name=provider.name,
        description=provider.description,
        docs_url=provider.docs_url,
        capabilities=provider.capabilities,
        models=[
            ModelInfoSchema(
                id=m.id,
                label=m.label,
                description=m.description,
                capabilities=m.capabilities,
                pricing_note=m.pricing_note,
                is_default=m.is_default,
            )
            for m in provider.models()
        ],
        configured=key_present,
        has_env_key=has_env,
        key_masked=secrets.masked_key(db, provider.id),
        enabled=bool(cfg.enabled) if cfg else key_present,
        default_model=(cfg.default_model if cfg and cfg.default_model else None),
        last_test_ok=cfg.last_test_ok if cfg else None,
        last_test_at=cfg.last_test_at.isoformat() if cfg and cfg.last_test_at else None,
        last_test_message=cfg.last_test_message if cfg else None,
    )


@router.get("")
def get_providers(db: Session = Depends(get_db)) -> list[ProviderInfo]:
    settings = get_settings()
    default_provider = get_setting(db, "default_provider").get("value")
    infos = []
    for provider in list_providers(settings):
        info = _provider_info(db, provider)
        info.is_default = (default_provider == provider.id)
        infos.append(info)
    return infos


@router.get("/{provider_id}")
def get_provider_detail(provider_id: str, db: Session = Depends(get_db)) -> ProviderInfo:
    provider = get_provider(provider_id, get_settings())
    return _provider_info(db, provider)


@router.put("/{provider_id}/config")
def update_provider_config(provider_id: str, payload: ProviderConfigUpdate,
                           db: Session = Depends(get_db)) -> ProviderInfo:
    get_provider(provider_id, get_settings())  # validates id

    if payload.clear_api_key:
        if secrets.has_env_key(provider_id):
            raise ValidationError(
                "This key comes from an environment variable and cannot be cleared here. "
                "Remove it from your .env file."
            )
        secrets.clear_api_key(db, provider_id)
    elif payload.api_key is not None:
        key = payload.api_key.strip()
        if not key:
            raise ValidationError("API key cannot be empty.")
        secrets.store_api_key(db, provider_id, key)

    cfg = db.get(ProviderConfig, provider_id)
    if cfg is None:
        cfg = ProviderConfig(provider_id=provider_id)
        db.add(cfg)

    if payload.api_key is not None and not payload.clear_api_key:
        # Reset test state after a key change
        cfg.last_test_ok = None
        cfg.last_test_message = None

    if payload.enabled is not None:
        cfg.enabled = payload.enabled
    if payload.default_model is not None:
        cfg.default_model = payload.default_model or None
    if payload.extra is not None:
        cfg.extra = payload.extra
    db.commit()
    db.refresh(cfg)
    return _provider_info(db, get_provider(provider_id, get_settings()))


@router.post("/{provider_id}/test")
async def test_provider(provider_id: str, db: Session = Depends(get_db)) -> ProviderTestResult:
    settings = get_settings()
    provider = get_provider(provider_id, settings)
    api_key = secrets.get_api_key(db, provider_id)
    if api_key is None and provider.requires_api_key:
        return ProviderTestResult(
            ok=False,
            message=f"No API key configured for {provider.name}. "
                    f"Set the {secrets.env_var_name(provider_id)} environment variable "
                    f"or add a key below.",
        )
    result = await provider.test_connection(api_key)

    cfg = db.get(ProviderConfig, provider_id)
    if cfg is None:
        cfg = ProviderConfig(provider_id=provider_id)
        db.add(cfg)
    from app.core.utils import utcnow

    cfg.last_test_at = utcnow()
    cfg.last_test_ok = result.ok
    cfg.last_test_message = result.message
    db.commit()
    return ProviderTestResult(
        ok=result.ok, latency_ms=result.latency_ms, message=result.message,
        details=_sanitize(result.details),
    )


def _sanitize(details: dict) -> dict:
    """Strip anything that could contain credentials from test details."""
    cleaned: dict = {}
    for key, value in details.items():
        if key in {"account"} and isinstance(value, dict):
            cleaned[key] = {k: v for k, v in value.items()
                            if k in {"username", "type", "name"}}
        else:
            cleaned[key] = value
    return cleaned


# --- default provider/model (app settings) ------------------------------------


@router.get("/defaults/current")
def get_defaults(db: Session = Depends(get_db)) -> dict:
    return {
        "default_provider": get_setting(db, "default_provider").get("value"),
        "default_model": get_setting(db, "default_model").get("value"),
    }


@router.put("/defaults/current")
def set_defaults(payload: AppSettingsUpdate, db: Session = Depends(get_db)) -> dict:
    if payload.default_provider is not None:
        if payload.default_provider:
            get_provider(payload.default_provider, get_settings())
        set_setting(db, "default_provider", {"value": payload.default_provider})
    if payload.default_model is not None:
        set_setting(db, "default_model", {"value": payload.default_model})
    return get_defaults(db)
