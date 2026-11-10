"""Offline test provider — NOT real AI.

Enabled only when PF_ENABLE_MOCK_PROVIDER=1 (the default in .env.example for
development). It composes a clearly-marked placeholder render from the
uploaded sketch so the full application workflow can be exercised without
any API key or paid request. Output is stamped "MOCK RENDER" so it can never
be mistaken for a real AI generation. Mock generations are stored with
cost_estimate=None and provider="mock".
"""
from __future__ import annotations

import io
import random

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from app.services.ai_providers.base import (
    ConnectionTestResult,
    GenerationRequest,
    GenerationResult,
    GeneratedImage,
    ImageGenerationProvider,
    ModelInfo,
)


def _compose(sketch_bytes: bytes, width: int, height: int, seed: int) -> bytes:
    rng = random.Random(seed)
    sketch = Image.open(io.BytesIO(sketch_bytes)).convert("L")
    sketch = ImageOps.autocontrast(sketch)
    sketch = sketch.resize((width, height))

    canvas = Image.new("RGB", (width, height), (234, 232, 228))
    draw = ImageDraw.Draw(canvas)
    # Neutral studio-style backdrop (synthetic, obviously not a real render)
    for y in range(height):
        shade = 236 - int(28 * (y / height))
        draw.line([(0, y), (width, y)], fill=(shade, shade - 2, shade - 4))
    canvas = canvas.filter(ImageFilter.GaussianBlur(2))

    # Embed the sketch as a soft grey "structure" layer
    sketch_rgb = ImageOps.colorize(sketch, black=(70, 70, 70), white=(205, 202, 198))
    canvas = Image.blend(canvas, sketch_rgb, 0.5)
    canvas = ImageEnhance.Contrast(canvas).enhance(1.05)

    draw = ImageDraw.Draw(canvas)
    band_h = max(28, height // 18)
    draw.rectangle([0, height - band_h, width, height], fill=(40, 40, 40))
    draw.text((12, height - band_h + band_h // 4),
              "MOCK RENDER - OFFLINE TEST PROVIDER (NOT AI)", fill=(235, 235, 235))
    return _to_png(canvas)


def _to_png(image: Image.Image) -> bytes:
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


class MockProvider(ImageGenerationProvider):
    id = "mock"
    name = "Offline Test Provider"
    description = (
        "Built-in offline provider for development and testing only. "
        "Produces clearly-labelled placeholder images — not AI generation."
    )
    docs_url = ""
    requires_api_key = False
    env_var_name = "MOCK_API_KEY"

    capabilities = {
        "sketch_conditioning": "Composition overlay of the sketch (no real conditioning)",
        "image_to_image": True,
        "negative_prompt": False,
        "seed": True,
        "strength": False,
        "num_outputs": True,
        "aspect_ratio": True,
        "sync": True,
        "max_outputs": 4,
        "max_resolution": "matches requested size",
        "auth_env_var": "MOCK_API_KEY",
        "is_mock": True,
    }

    def models(self) -> list[ModelInfo]:
        return [
            ModelInfo(
                id="placeholder-render",
                label="Placeholder render",
                description="Deterministic offline placeholder. For testing the workflow only.",
                capabilities={"seed": True, "num_outputs_max": 4, "aspect_ratio": True},
                pricing_note="Free (no API call)",
                is_default=True,
            )
        ]

    async def test_connection(self, api_key: str) -> ConnectionTestResult:
        return ConnectionTestResult(
            ok=True, latency_ms=0,
            message="Offline test provider ready (no external service).",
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
        images: list[GeneratedImage] = []
        base_seed = request.seed if request.seed is not None else random.randint(0, 2**31)
        for i in range(max(1, min(request.num_outputs, 4))):
            data = _compose(request.sketch_bytes, request.width, request.height, base_seed + i)
            images.append(GeneratedImage(data=data, mime="image/png"))
        return GenerationResult(
            images=images,
            provider_job_id=f"mock-{base_seed}",
            cost_estimate=None,
            currency="USD",
            raw={"mock": True, "seed": base_seed},
        )

    def estimate_cost(self, request: GenerationRequest) -> float | None:
        return None
