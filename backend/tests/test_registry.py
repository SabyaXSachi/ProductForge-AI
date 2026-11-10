"""Provider registry unit tests (cleaned up imports)."""
from __future__ import annotations

from app.core.config import get_settings
from app.services.ai_providers.registry import get_provider, list_providers


def test_provider_registry_shape(test_env):
    providers = {p.id: p for p in list_providers(get_settings())}
    assert {"replicate", "fal", "stability", "openai", "gemini", "mock"} <= set(providers)

    for pid in ("replicate", "fal", "stability", "openai", "gemini"):
        provider = get_provider(pid, get_settings())
        assert provider.models(), f"{pid} must expose models"
        assert provider.capabilities.get("sketch_conditioning"), f"{pid} must document sketch conditioning"
        for model in provider.models():
            assert model.label and model.pricing_note


def test_mock_provider_clearly_labelled(test_env):
    mock = get_provider("mock", get_settings())
    assert "not" in mock.description.lower() and "ai" in mock.description.lower()
    assert mock.capabilities.get("is_mock") is True
