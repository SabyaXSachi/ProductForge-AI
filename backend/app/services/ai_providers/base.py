"""Provider-independent abstraction for image-generation providers.

Every provider implements this interface; the generation pipeline and the
frontend only talk to these types. Adding a provider = adding one adapter
module + registering it in registry.py.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

import httpx

from app.core.errors import (
    ProviderAuthError,
    ProviderError,
    ProviderRateLimitError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    ValidationError,
)

StatusCallback = Callable[[str], Awaitable[None]]


# --- data types ---------------------------------------------------------------


@dataclass
class ModelInfo:
    id: str
    label: str
    description: str = ""
    # Model-level capability overrides for the UI, e.g.
    # {"seed": True, "negative_prompt": False, "num_outputs_max": 4,
    #  "aspect_ratios": [...], "sketch_input": "raw_sketch" | "edge_map" | "sketch"}
    capabilities: dict[str, Any] = field(default_factory=dict)
    pricing_note: str = ""
    is_default: bool = False


@dataclass
class GenerationRequest:
    """Normalized internal generation request."""

    prompt: str
    model: str
    negative_prompt: str = ""
    sketch_bytes: bytes | None = None
    sketch_mime: str = "image/png"
    width: int = 1024
    height: int = 1024
    num_outputs: int = 1
    quality: str = "standard"  # draft | standard | high
    seed: int | None = None
    strength: float | None = None  # 0..1 control strength / image guidance
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class GeneratedImage:
    data: bytes
    mime: str = "image/png"


@dataclass
class GenerationResult:
    images: list[GeneratedImage]
    provider_job_id: str | None = None
    cost_estimate: float | None = None
    currency: str = "USD"
    # Provider-specific metadata worth showing to the user (never secrets).
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ConnectionTestResult:
    ok: bool
    latency_ms: int | None = None
    message: str = ""
    details: dict[str, Any] = field(default_factory=dict)


# --- HTTP helpers --------------------------------------------------------------


def make_client(timeout_seconds: float, connect_seconds: float) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(timeout_seconds, connect=connect_seconds),
        follow_redirects=True,
    )


def raise_for_provider_response(response: httpx.Response, provider: str) -> None:
    """Map an HTTP error response to a typed ProviderError."""
    if response.is_success:
        return
    try:
        payload: Any = response.json()
    except Exception:
        payload = response.text[:500]

    detail = _extract_message(payload)

    if response.status_code in (401, 403):
        raise ProviderAuthError(
            f"{provider} rejected the API key (HTTP {response.status_code}). {detail}".strip(),
            details={"status": response.status_code, "response": payload},
        )
    if response.status_code == 429:
        raise ProviderRateLimitError(
            f"{provider} rate limit reached (HTTP 429). {detail}".strip(),
            details={"status": 429, "response": payload},
        )
    if response.status_code in (408, 504):
        raise ProviderTimeoutError(
            f"{provider} timed out (HTTP {response.status_code}).",
            details={"status": response.status_code, "response": payload},
        )
    if response.status_code >= 500:
        raise ProviderUnavailableError(
            f"{provider} is unavailable (HTTP {response.status_code}). {detail}".strip(),
            details={"status": response.status_code, "response": payload},
        )
    raise ProviderError(
        f"{provider} returned HTTP {response.status_code}. {detail}".strip(),
        details={"status": response.status_code, "response": payload},
    )


def _extract_message(payload: Any) -> str:
    """Pull a human-readable message out of common error payload shapes."""
    if isinstance(payload, dict):
        for key in ("message", "error", "detail"):
            value = payload.get(key)
            if isinstance(value, str):
                return value
            if isinstance(value, dict):
                inner = _extract_message(value)
                if inner:
                    return inner
            if isinstance(value, list) and value:
                first = value[0]
                if isinstance(first, dict):
                    return str(first.get("msg") or first.get("message") or first)
                return str(first)
        if "errors" in payload and isinstance(payload["errors"], list):
            return "; ".join(str(e) for e in payload["errors"][:5])
    return ""


async def download_bytes(
    client: httpx.AsyncClient, url: str, headers: dict[str, str] | None = None
) -> tuple[bytes, str]:
    """Download an image file, returning (data, mime)."""
    response = await client.get(url, headers=headers)
    raise_for_provider_response(response, "download")
    mime = response.headers.get("content-type", "image/png").split(";")[0]
    if not mime.startswith("image/"):
        mime = "image/png"
    return response.content, mime


def data_uri(data: bytes, mime: str) -> str:
    import base64

    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


# --- provider interface ---------------------------------------------------------


class ImageGenerationProvider(ABC):
    """Abstract provider adapter."""

    id: str = ""
    name: str = ""
    description: str = ""
    docs_url: str = ""
    # Offline/mock providers can set this False to skip key checks.
    requires_api_key: bool = True

    # Provider-level capability summary (drives the UI's controls).
    # Keys: sketch_conditioning (str: how), image_to_image (bool),
    # negative_prompt (bool), seed (bool), strength (bool),
    # num_outputs (bool), aspect_ratio (bool), sync (bool),
    # max_outputs (int), max_resolution (str), auth_env_var (str)
    capabilities: dict[str, Any] = {}

    @abstractmethod
    def models(self) -> list[ModelInfo]: ...

    def default_model(self) -> str:
        for m in self.models():
            if m.is_default:
                return m.id
        return self.models()[0].id

    def get_model(self, model_id: str) -> ModelInfo:
        for m in self.models():
            if m.id == model_id:
                return m
        raise ValidationError(
            f"Unknown model '{model_id}' for provider '{self.id}'.",
            details={"available": [m.id for m in self.models()]},
        )

    def validate_request(self, request: GenerationRequest) -> None:
        """Raise ValidationError when the request uses unsupported settings."""
        model = self.get_model(request.model)
        caps = {**self.capabilities, **model.capabilities}
        if not caps.get("seed", False) and request.seed is not None:
            raise ValidationError(
                f"{self.name} / {model.label} does not support a fixed seed. Remove the seed or pick another model."
            )
        if not caps.get("negative_prompt", False) and request.negative_prompt.strip():
            # Not fatal: the adapter folds negatives into the prompt when possible.
            pass
        max_outputs = int(caps.get("num_outputs_max", 1))
        if request.num_outputs > max_outputs:
            raise ValidationError(
                f"{model.label} supports at most {max_outputs} image(s) per generation."
            )

    @abstractmethod
    async def test_connection(self, api_key: str) -> ConnectionTestResult: ...

    @abstractmethod
    async def generate(
        self,
        api_key: str,
        request: GenerationRequest,
        *,
        timeout_seconds: float,
        connect_seconds: float,
        on_status: StatusCallback | None = None,
    ) -> GenerationResult: ...

    def estimate_cost(self, request: GenerationRequest) -> float | None:
        return None
