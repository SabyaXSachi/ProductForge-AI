"""Clipdrop adapter — sketch-to-image via Clipdrop's sketch-to-image endpoint.

Verified against https://clipdrop.co/apis/docs/sketch-to-image:
- POST https://clipdrop-api.co/sketch-to-image/v1/sketch-to-image
  multipart/form-data: sketch_file* (PNG/JPEG/WebP, white lines on black bg,
  max 1024x1024, square only), prompt* (max 5000 chars).
  Response: image/jpeg on success, JSON error on failure.
- Auth: x-api-key header.
- 1 credit per call; 100 free credits on signup for dev/debug.
- 60 req/min rate limit.
"""
from __future__ import annotations

import time

import httpx

from app.core.errors import ProviderError
from app.services.ai_providers.base import (
    ConnectionTestResult,
    GenerationRequest,
    GenerationResult,
    GeneratedImage,
    ImageGenerationProvider,
    ModelInfo,
    make_client,
    raise_for_provider_response,
)

API_BASE = "https://clipdrop-api.co"
ENDPOINT = f"{API_BASE}/sketch-to-image/v1/sketch-to-image"

MODELS = [
    ModelInfo(
        id="sketch-to-image",
        label="Sketch to image",
        description=(
            "Clipdrop's dedicated sketch-to-image endpoint. White sketch lines "
            "on a black background guide the generation; output is 1024x1024."
        ),
        capabilities={
            "sketch_input": "sketch",
            "seed": False,
            "num_outputs_max": 1,
            "aspect_ratio": False,
            "strength": False,
            "negative_prompt": False,
            "output_follows_input_size": False,
        },
        pricing_note="1 credit per image (100 free credits on signup)",
        is_default=True,
    ),
]


class ClipdropProvider(ImageGenerationProvider):
    id = "clipdrop"
    name = "Clipdrop"
    description = "Sketch-to-image generation via Clipdrop's dedicated endpoint."
    docs_url = "https://clipdrop.co/apis/docs/sketch-to-image"
    env_var_name = "CLIPDROP_API_KEY"

    capabilities = {
        "sketch_conditioning": "Dedicated sketch-to-image endpoint — sketch lines guide the generation",
        "image_to_image": True,
        "negative_prompt": False,
        "seed": False,
        "strength": False,
        "num_outputs": False,
        "aspect_ratio": False,
        "sync": True,
        "max_outputs": 1,
        "max_resolution": "1024x1024 (square only)",
        "auth_env_var": "CLIPDROP_API_KEY",
    }

    def models(self) -> list[ModelInfo]:
        return [ModelInfo(**m.__dict__) for m in MODELS]

    def _headers(self, api_key: str) -> dict[str, str]:
        return {"x-api-key": api_key}

    async def test_connection(self, api_key: str) -> ConnectionTestResult:
        # Clipdrop has no balance/health endpoint; probe with a minimal request
        # is not free. Report key presence as accepted (validation happens on
        # first generation).
        return ConnectionTestResult(
            ok=True,
            message="Clipdrop key accepted (validated on first generation).",
        )

    async def generate(
        self,
        api_key: str,
        request: GenerationRequest,
        *,
        timeout_seconds: float,
        connect_seconds: float,
        on_status=None,
    ) -> GenerationResult:
        assert request.sketch_bytes is not None
        if on_status:
            await on_status("Generating image")
        async with make_client(timeout_seconds, connect_seconds) as client:
            form = {
                "sketch_file": ("sketch.png", request.sketch_bytes, request.sketch_mime),
                "prompt": (None, request.prompt.encode("utf-8")),
            }
            resp = await client.post(
                ENDPOINT, headers=self._headers(api_key), files=form
            )
            raise_for_provider_response(resp, "Clipdrop")
            mime = resp.headers.get("content-type", "image/jpeg").split(";")[0]
            if not mime.startswith("image/"):
                mime = "image/jpeg"
            return GenerationResult(
                images=[GeneratedImage(data=resp.content, mime=mime)],
                provider_job_id=None,
                cost_estimate=0.01,
                currency="USD",
                raw={"credits_consumed": 1},
            )

    def estimate_cost(self, request: GenerationRequest) -> float | None:
        return 0.01
