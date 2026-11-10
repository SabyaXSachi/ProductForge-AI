"""Application configuration (pydantic-settings)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root: backend/app/core/config.py -> parents[3]
ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = ROOT_DIR / "backend"


class Settings(BaseSettings):
    """Central application settings, loaded from environment / .env file."""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "ProductForge AI"
    env: str = "development"
    host: str = "127.0.0.1"
    port: int = 8000
    version: str = "1.0.0"

    # Storage
    data_dir: str = "data"
    enable_mock_provider: bool = True

    # Uploads
    max_upload_mb: int = 20
    allowed_upload_types: list[str] = ["image/jpeg", "image/png", "image/webp"]

    # Provider calls
    provider_timeout_seconds: float = 300.0
    provider_connect_timeout_seconds: float = 15.0
    provider_max_retries: int = 2

    @property
    def data_path(self) -> Path:
        p = Path(self.data_dir)
        return p if p.is_absolute() else (ROOT_DIR / p)

    @property
    def database_url(self) -> str:
        return f"sqlite:///{(self.data_path / 'productforge.db').as_posix()}"

    @property
    def uploads_dir(self) -> Path:
        return self.data_path / "uploads"

    @property
    def processed_dir(self) -> Path:
        return self.data_path / "processed"

    @property
    def generated_dir(self) -> Path:
        return self.data_path / "generated"

    @property
    def logs_dir(self) -> Path:
        return self.data_path / "logs"

    def ensure_dirs(self) -> None:
        for d in (
            self.data_path,
            self.uploads_dir,
            self.processed_dir,
            self.generated_dir,
            self.logs_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.ensure_dirs()
    return s
