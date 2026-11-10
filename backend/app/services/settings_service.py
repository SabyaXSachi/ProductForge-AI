"""App settings service — typed access to the key/value AppSetting table."""
from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.models import AppSetting

DEFAULTS: dict[str, dict] = {
    "default_provider": {"value": None},
    "default_model": {"value": None},
    "default_settings": {
        "value": {
            "aspect_ratio": "1:1",
            "num_outputs": 1,
            "quality": "standard",
            "lighting": "neutral studio lighting",
            "background": "clean light grey studio background",
            "camera_angle": "three-quarter view",
            "style": "photorealistic product render",
        }
    },
}


def get_setting(db: Session, key: str) -> dict:
    """Return the stored wrapper {"value": ...} for a setting key."""
    row = db.get(AppSetting, key)
    if row is not None and isinstance(row.value, dict):
        return row.value
    default = DEFAULTS.get(key, {}).get("value")
    return {"value": default}


def set_setting(db: Session, key: str, value: dict) -> None:
    row = db.get(AppSetting, key)
    if row is None:
        row = AppSetting(key=key, value=value)
        db.add(row)
    else:
        row.value = value
    db.commit()


def get_all_settings(db: Session) -> dict:
    return {key: get_setting(db, key) for key in DEFAULTS}


def seed_defaults(db: Session) -> None:
    for key, default in DEFAULTS.items():
        if db.get(AppSetting, key) is None:
            db.add(AppSetting(key=key, value=dict(default) if isinstance(default, dict) else {"value": default}))
    db.commit()


def dumps(value: dict) -> str:
    return json.dumps(value)
