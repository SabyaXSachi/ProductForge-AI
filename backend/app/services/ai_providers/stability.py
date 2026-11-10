"""Stability AI adapter — sketch conditioning via Stable Image control/sketch.

Verified against https://docs.stability.ai/api-reference/control/sketch.md
and docs.stability.ai/pricing.md (2026-11):

- POST https://api.stability.ai/v2beta/stable-image/control/sketch
  multipart/form-data: image* (jpeg/png/webp, >=64px per side), prompt*
  (1..10000 chars), control_strength (0..1, default 0.7), negative_prompt,
  seed (0..4294967294, 0=random), output_format (png|jpeg|webp),
  style_preset (enum). Output size matches the input image.
- Accept: application/json -> {"image": "<base64>", "seed", "finish_reason"}.
- 5 credits ($0.05) per successful generation; failures are not charged.
- Errors: {id, name, errors[]}; 429 rate limit 150 req/10s.
- Balance check: GET https://api.stability.ai/v1/user/balance -> {"credits": n}.
"""
from __future__ import annotations

import base64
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

API_BASE = "https://api.stability.ai"

MODELS = [
    ModelInfo(
        id="sketch",
        label="Sketch conditioning",
        description=(
            "Purpose-built sketch-to-image control. Keeps the sketch's outline "
            "and composition; output matches the sketch's resolution."
        ),
        capabilities={
            "sketch_input": "sketch",
            "seed": True,
            "num_outputs_max": 4,
            "aspect_ratio": False,
            "strength": True,
            "negative_prompt": True,
            "output_follows_input_size": True,
        },
        pricing_note="$0.05 per image (5 credits)",
        is_default=True,
    ),
    ModelInfo(
        id="structure",
        label="Structure conditioning",
        description=(
            "Structure control derived from the input image (depth-like). "
            "Softer structural guidance than sketch conditioning."
        ),
        capabilities={
            "sketch_input": "sketch",
            "seed": True,
            "num_outputs_max": 4,
            "aspect_ratio": False,
            "strength": True,
            "negative_prompt": True,
            "output_follows_input_size": True,
        },
        pricing_note="$0.05 per image (5 credits)",
    ),
]

CREDIT_COST = {"sketch": 5, "structure": 5}


class StabilityProvider(ImageGenerationProvider):
    id = "stability"
    name = "Stability AI"
    description = "Stable Image control endpoints with dedicated sketch conditioning."
    docs_url = "https://docs.stability.ai/api-reference"
    env_var_name = "STABILITY_API_KEY"

    capabilities = {
        "sketch_conditioning": "Dedicated sketch control endpoint — outline preserved, output matches input size",
        "image_to_image": True,
        "negative_prompt": True,
        "seed": True,
        "strength": True,
        "num_outputs": False,
        "aspect_ratio": False,
        "sync": True,
        "max_outputs": 1,
        "max_resolution": "matches input sketch (max ~9.4 MP)",
        "auth_env_var": "STABILITY_API_KEY",
    }

    def models(self) -> list[ModelInfo]:
        return [ModelInfo(**m.__dict__) for m in MODELS]

    def _headers(self, api_key: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}

    async def test_connection(self, api_key: str) -> ConnectionTestResult:
        start = time.perf_counter()
        try:
            async with make_client(20, 10) as client:
                resp = await client.get(f"{API_BASE}/v1/user/balance",
                                        headers=self._headers(api_key))
                latency = int((time.perf_counter() - start) * 1000)
                if resp.status_code == 200:
                    credits = resp.json().get("credits")
                    return ConnectionTestResult(
                        ok=True, latency_ms=latency,
                        message=f"Connected. Credit balance: {credits}.",
                        details={"credits": credits},
                    )
                raise_for_provider_response(resp, "Stability AI")
                return ConnectionTestResult(ok=True, latency_ms=latency, message="Connected.")
        except httpx.TimeoutException:
            return ConnectionTestResult(ok=False, message="Connection timed out.")
        except ProviderError as exc:
            return ConnectionTestResult(ok=False, message=exc.message, details=exc.details)
        except Exception as exc:  # noqa: BLE001
            return ConnectionTestResult(ok=False, message=str(exc))

    def _style_preset(self, request: GenerationRequest) -> str | None:
        style = (request.extra or {}).get("style_preset")
        allowed = {
            "enhance", "anime", "photographic", "digital-art", "comic-book",
            "fantasy-art", "line-art", "analog-film", "neon-punk", "isometric",
            "low-poly", "origami", "modeling-compound", "cinematic", "3d-model",
            "pixel-art", "tile-texture",
        }
        return style if style in allowed else None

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
        endpoint = f"{API_BASE}/v2beta/stable-image/control/{request.model}"
        outputs = max(1, request.num_outputs)
        images: list[GeneratedImage] = []
        seeds: list[int] = []
        cost_estimate = 0.0

        async with make_client(timeout_seconds, connect_seconds) as client:
            for index in range(outputs):
                if on_status:
                    await on_status(
                        f"Generating image {index + 1} of {outputs}"
                        if outputs > 1 else "Generating image"
                    )
                form: dict = {
                    "prompt": (None, request.prompt.encode("utf-8")),
                    "image": ("sketch.png", request.sketch_bytes, request.sketch_mime),
                    "control_strength": (None, str(
                        request.strength if request.strength is not None else 0.7)),
                    "output_format": (None, "png"),
                }
                if request.negative_prompt.strip():
                    form["negative_prompt"] = (None, request.negative_prompt.encode("utf-8"))
                if request.seed is not None:
                    form["seed"] = (None, str(max(0, min(request.seed, 4294967294))))
                preset = self._style_preset(request)
                if preset:
                    form["style_preset"] = (None, preset)

                resp = await client.post(endpoint, headers=self._headers(api_key), files=form)
                raise_for_provider_response(resp, "Stability AI")
                body = resp.json()
                image_b64 = body.get("image")
                if not image_b64:
                    raise ProviderError("Stability AI returned no image.",
                                        details={"response": body})
                images.append(GeneratedImage(
                    data=base64.b64decode(image_b64),
                    mime="image/png",
                ))
                seeds.append(body.get("seed") or 0)
                cost_estimate += CREDIT_COST.get(request.model, 5) * 0.01

        return GenerationResult(
            images=images,
            provider_job_id=None,
            cost_estimate=round(cost_estimate, 4),
            currency="USD",
            raw={"seeds": seeds, "endpoint": request.model,
                 "finish_reasons": "see per-request headers"},
        )

    def estimate_cost(self, request: GenerationRequest) -> float | None:
        return round(CREDIT_COST.get(request.model, 5) * 0.01 * max(1, request.num_outputs), 4)
