"""Provider registry — the single place where adapters are registered.

Adding a provider: write an adapter module implementing
ImageGenerationProvider, import it here and add it to ALL_PROVIDERS.
Nothing else (frontend, pipeline) needs to change.
"""
from __future__ import annotations

from app.core.config import Settings
from app.core.errors import NotFoundError
from app.services.ai_providers.base import ImageGenerationProvider
from app.services.ai_providers.clipdrop import ClipdropProvider
from app.services.ai_providers.falai import FalProvider
from app.services.ai_providers.gemini import GeminiProvider
from app.services.ai_providers.lightx import LightXProvider
from app.services.ai_providers.openai_adapter import OpenAIProvider
from app.services.ai_providers.replicate import ReplicateProvider
from app.services.ai_providers.stability import StabilityProvider

ALL_PROVIDERS: list[type[ImageGenerationProvider]] = [
    ReplicateProvider,
    FalProvider,
    StabilityProvider,
    ClipdropProvider,
    LightXProvider,
    OpenAIProvider,
    GeminiProvider,
]


def list_providers(settings: Settings) -> list[ImageGenerationProvider]:
    """All provider instances, including the offline mock when enabled."""
    instances: list[ImageGenerationProvider] = [cls() for cls in ALL_PROVIDERS]
    if settings.enable_mock_provider:
        from app.services.ai_providers.mock_provider import MockProvider

        instances.append(MockProvider())
    return instances


def get_provider(provider_id: str, settings: Settings) -> ImageGenerationProvider:
    for provider in list_providers(settings):
        if provider.id == provider_id:
            return provider
    raise NotFoundError(f"Unknown provider '{provider_id}'.")
