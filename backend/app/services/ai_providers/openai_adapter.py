"""OpenAI adapter — sketch-to-render via the Images edits endpoint.

Verified against platform.openai.com API reference and image guides (2026-11):

- POST /v1/images/edits (multipart): model*, image[] (up to 16 files),
  prompt*, input_fidelity (high|low — supported on gpt-image-1.5; OMIT for
  gpt-image-2+ which process inputs at high fidelity by default and reject
  the parameter), n (1..10), size (1024x1024|1536x1024|1024x1536|auto),
  quality (low|medium|high|auto), output_format, background.
- gpt-image-1 was shut down 2026-10-23; current models: gpt-image-1.5,
  gpt-image-2, gpt-image-2.5-*.
- Response: {data: [{b64_json}], usage: {input_tokens, output_tokens, ...}}.
- No seed / no strength / no dedicated negative prompt (fold into prompt).
- Synchronous call; usage token counts are returned.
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

API_BASE = "https://api.openai.com/v1"

MODELS = [
    ModelInfo(
        id="gpt-image-1.5",
        label="GPT Image 1.5",
        description=(
            "Strong prompt following with explicit high input fidelity. "
            "Preserves sketch layout, proportions and details well."
        ),
        capabilities={
            "sketch_input": "sketch",
            "seed": False,
            "num_outputs_max": 4,
            "aspect_ratio": True,
            "strength": False,
            "negative_prompt": False,
            "input_fidelity": "high",
        },
        pricing_note="Token-based; ≈ $0.02–$0.25 per image by quality",
        is_default=True,
    ),
    ModelInfo(
        id="gpt-image-2",
        label="GPT Image 2",
        description=(
            "Newer generation; processes inputs at high fidelity by default "
            "(input_fidelity must be omitted)."
        ),
        capabilities={
            "sketch_input": "sketch",
            "seed": False,
            "num_outputs_max": 4,
            "aspect_ratio": True,
            "strength": False,
            "negative_prompt": False,
        },
        pricing_note="Token-based; ≈ $0.02–$0.25 per image by quality",
    ),
    ModelInfo(
        id="gpt-image-2.5-sunburst",
        label="GPT Image 2.5 (Sunburst)",
        description="Latest 2.5-tier image model; high-fidelity edits by default.",
        capabilities={
            "sketch_input": "sketch",
            "seed": False,
            "num_outputs_max": 4,
            "aspect_ratio": True,
            "strength": False,
            "negative_prompt": False,
        },
        pricing_note="Token-based; see OpenAI pricing",
    ),
]

SIZES = ["1024x1024", "1536x1024", "1024x1536"]

# Rough per-image estimates by quality (documented per-image pricing of the
# image tier; token usage is returned by the API for exact accounting).
QUALITY_PRICE = {"low": 0.02, "medium": 0.06, "high": 0.22}


class OpenAIProvider(ImageGenerationProvider):
    id = "openai"
    name = "OpenAI"
    description = "GPT Image models with high-fidelity sketch-to-render edits."
    docs_url = "https://platform.openai.com/docs/guides/image-generation"
    env_var_name = "OPENAI_API_KEY"

    capabilities = {
        "sketch_conditioning": "Image edits with high input fidelity — follows layout and proportions",
        "image_to_image": True,
        "negative_prompt": False,
        "seed": False,
        "strength": False,
        "num_outputs": True,
        "aspect_ratio": True,
        "sync": True,
        "max_outputs": 4,
        "max_resolution": "1536x1024 / 1024x1536 / 1024x1024",
        "auth_env_var": "OPENAI_API_KEY",
    }

    def models(self) -> list[ModelInfo]:
        return [ModelInfo(**m.__dict__) for m in MODELS]

    def _headers(self, api_key: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {api_key}"}

    async def test_connection(self, api_key: str) -> ConnectionTestResult:
        start = time.perf_counter()
        try:
            async with make_client(20, 10) as client:
                resp = await client.get(
                    f"{API_BASE}/models", headers=self._headers(api_key)
                )
                latency = int((time.perf_counter() - start) * 1000)
                raise_for_provider_response(resp, "OpenAI")
                ids = [m.get("id") for m in resp.json().get("data", [])]
                has_image = any(i and i.startswith("gpt-image") for i in ids)
                message = "Connected." + ("" if has_image else " No gpt-image models visible for this account.")
                return ConnectionTestResult(ok=True, latency_ms=latency, message=message,
                                            details={"model_count": len(ids)})
        except httpx.TimeoutException:
            return ConnectionTestResult(ok=False, message="Connection timed out.")
        except ProviderError as exc:
            return ConnectionTestResult(ok=False, message=exc.message, details=exc.details)
        except Exception as exc:  # noqa: BLE001
            return ConnectionTestResult(ok=False, message=str(exc))

    @staticmethod
    def _pick_size(width: int, height: int) -> str:
        target = width / max(1, height)
        if target > 1.2:
            return "1536x1024"
        if target < 0.83:
            return "1024x1536"
        return "1024x1024"

    def _compose_prompt(self, request: GenerationRequest) -> str:
        prompt = request.prompt
        negative = request.negative_prompt.strip()
        if negative:
            # OpenAI has no negative-prompt parameter; phrase exclusions.
            prompt = f"{prompt}\nAvoid: {negative}."
        return prompt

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
        ext = "png" if "png" in request.sketch_mime else (
            "webp" if "webp" in request.sketch_mime else "jpeg"
        )
        quality = {"draft": "low", "standard": "medium", "high": "high"}.get(
            request.quality, "medium"
        )

        data: dict = {
            "model": (None, request.model),
            "prompt": (None, self._compose_prompt(request).encode("utf-8")),
            "n": (None, str(max(1, min(request.num_outputs, 4)))),
            "size": (None, self._pick_size(request.width, request.height)),
            "quality": (None, quality),
            "output_format": (None, "png"),
        }
        model_caps = self.get_model(request.model).capabilities
        if model_caps.get("input_fidelity") == "high":
            data["input_fidelity"] = (None, "high")

        if on_status:
            await on_status("Sending sketch to OpenAI")

        async with make_client(timeout_seconds, connect_seconds) as client:
            resp = await client.post(
                f"{API_BASE}/images/edits",
                headers=self._headers(api_key),
                files={"image[]": (f"sketch.{ext}", request.sketch_bytes, request.sketch_mime)},
                data=data,
            )
            raise_for_provider_response(resp, "OpenAI")
            body = resp.json()

        if on_status:
            await on_status("Downloading result")
        images: list[GeneratedImage] = []
        for item in body.get("data", []):
            b64 = item.get("b64_json")
            if b64:
                import base64

                images.append(GeneratedImage(data=base64.b64decode(b64), mime="image/png"))
        if not images:
            raise ProviderError("OpenAI returned no image output.", details={"response": body})

        usage = body.get("usage") or {}
        return GenerationResult(
            images=images,
            provider_job_id=None,
            cost_estimate=round(QUALITY_PRICE.get(quality, 0.06) * len(images), 4),
            currency="USD",
            raw={"usage": usage, "quality": quality, "size": data["size"][1]},
        )

    def estimate_cost(self, request: GenerationRequest) -> float | None:
        quality = {"draft": "low", "standard": "medium", "high": "high"}.get(
            request.quality, "medium"
        )
        return round(QUALITY_PRICE.get(quality, 0.06) * max(1, request.num_outputs), 4)
