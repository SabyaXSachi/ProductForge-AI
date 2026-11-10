"""Provider-related API schemas."""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class ModelInfo(BaseModel):
    id: str
    label: str
    description: str = ""
    capabilities: dict[str, Any] = Field(default_factory=dict)
    pricing_note: str = ""
    is_default: bool = False


class ProviderInfo(BaseModel):
    id: str
    name: str
    description: str = ""
    docs_url: str = ""
    capabilities: dict[str, Any] = Field(default_factory=dict)
    models: list[ModelInfo] = Field(default_factory=list)
    configured: bool = False
    has_env_key: bool = False
    key_masked: str = ""
    enabled: bool = False
    is_default: bool = False
    default_model: Optional[str] = None
    last_test_ok: Optional[bool] = None
    last_test_at: Optional[str] = None
    last_test_message: Optional[str] = None


class ProviderConfigUpdate(BaseModel):
    api_key: Optional[str] = Field(default=None, max_length=400)
    clear_api_key: bool = False
    enabled: Optional[bool] = None
    default_model: Optional[str] = None
    extra: Optional[dict] = None


class ProviderTestResult(BaseModel):
    ok: bool
    latency_ms: Optional[int] = None
    message: str = ""
    details: dict[str, Any] = Field(default_factory=dict)


class AppSettingsOut(BaseModel):
    default_provider: Optional[str] = None
    default_model: Optional[str] = None
    default_settings: dict[str, Any] = Field(default_factory=dict)
    storage: dict[str, Any] = Field(default_factory=dict)
    mock_provider_enabled: bool = False


class AppSettingsUpdate(BaseModel):
    default_provider: Optional[str] = None
    default_model: Optional[str] = None
    default_settings: Optional[dict[str, Any]] = None


class DiagnosticsOut(BaseModel):
    version: str
    python_version: str
    database_path: str
    database_size_bytes: int
    data_dir: str
    counts: dict[str, int] = Field(default_factory=dict)
    providers_configured: int
    recent_errors: list[dict[str, Any]] = Field(default_factory=list)


class AnalyticsSummary(BaseModel):
    totals: dict[str, Any] = Field(default_factory=dict)
    by_status: dict[str, int] = Field(default_factory=dict)
    by_category: dict[str, int] = Field(default_factory=dict)
    by_material: dict[str, int] = Field(default_factory=dict)
    by_provider: dict[str, int] = Field(default_factory=dict)
    timeline: list[dict[str, Any]] = Field(default_factory=list)
    cost: dict[str, Any] = Field(default_factory=dict)
    recent_activity: list[dict[str, Any]] = Field(default_factory=list)
