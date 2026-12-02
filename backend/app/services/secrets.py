"""Secure API-key storage.

Resolution order for a provider API key:
1. Environment variable (REPLICATE_API_TOKEN, FAL_KEY, STABILITY_API_KEY,
   OPENAI_API_KEY, GEMINI_API_KEY).
2. Encrypted value in the local database (entered via the AI Providers page).

Keys entered in the UI are encrypted with Fernet using a per-installation key
stored in ``data/secret.key`` (created with user-only permissions). Keys are
never returned in full by any API response — only masked forms.
"""
from __future__ import annotations

import os
import stat

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.utils import mask_key
from app.models import ProviderConfig

log = get_logger("secrets")

_ENV_VARS = {
    "replicate": "REPLICATE_API_TOKEN",
    "fal": "FAL_KEY",
    "stability": "STABILITY_API_KEY",
    "clipdrop": "CLIPDROP_API_KEY",
    "lightx": "LIGHTX_API_KEY",
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "mock": "MOCK_API_KEY",
}


def _fernet() -> Fernet:
    key_file = get_settings().data_path / "secret.key"
    if not key_file.exists():
        key_file.parent.mkdir(parents=True, exist_ok=True)
        key_file.write_bytes(Fernet.generate_key())
        try:
            key_file.chmod(stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass
    return Fernet(key_file.read_bytes())


def encrypt_value(value: str) -> str:
    return _fernet().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_value(value: str) -> str | None:
    try:
        return _fernet().decrypt(value.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError):
        log.error("Could not decrypt a stored secret (key file changed?)")
        return None


def env_var_name(provider_id: str) -> str:
    return _ENV_VARS.get(provider_id, f"{provider_id.upper()}_API_KEY")


def get_api_key(db: Session, provider_id: str) -> str | None:
    """Resolve a provider API key from env or the encrypted DB store."""
    env_value = os.environ.get(env_var_name(provider_id), "").strip()
    if env_value:
        return env_value

    cfg = db.get(ProviderConfig, provider_id)
    if cfg and cfg.api_key_encrypted:
        return decrypt_value(cfg.api_key_encrypted)
    return None


def has_env_key(provider_id: str) -> bool:
    return bool(os.environ.get(env_var_name(provider_id), "").strip())


def store_api_key(db: Session, provider_id: str, key: str) -> None:
    cfg = db.get(ProviderConfig, provider_id)
    if cfg is None:
        cfg = ProviderConfig(provider_id=provider_id)
        db.add(cfg)
    cfg.api_key_encrypted = encrypt_value(key.strip())
    db.commit()


def clear_api_key(db: Session, provider_id: str) -> None:
    cfg = db.get(ProviderConfig, provider_id)
    if cfg and cfg.api_key_encrypted:
        cfg.api_key_encrypted = None
        db.commit()


def masked_key(db: Session, provider_id: str) -> str:
    env_value = os.environ.get(env_var_name(provider_id), "").strip()
    if env_value:
        return mask_key(env_value)
    cfg = db.get(ProviderConfig, provider_id)
    if cfg and cfg.api_key_encrypted:
        value = decrypt_value(cfg.api_key_encrypted)
        return mask_key(value) if value else ""
    return ""
