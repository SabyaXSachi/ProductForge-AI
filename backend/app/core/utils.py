"""Short prefixed IDs and common helpers."""
from __future__ import annotations

import secrets
import string
from datetime import datetime, timezone

_ALPHABET = string.ascii_lowercase + string.digits


def new_id(prefix: str, length: int = 16) -> str:
    body = "".join(secrets.choice(_ALPHABET) for _ in range(length))
    return f"{prefix}_{body}"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def mask_key(key: str) -> str:
    """Mask an API key for display: keep prefix and last 4 characters."""
    if not key:
        return ""
    key = key.strip()
    if len(key) <= 8:
        return "*" * len(key)
    head = key[:3]
    return f"{head}{'*' * 8}{key[-4:]}"
