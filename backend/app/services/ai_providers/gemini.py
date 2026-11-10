"""Google Gemini adapter — image generation via the Interactions API.

Verified against aistudio.google.com/docs/image-generation (2026-11):

- POST https://generativelanguage.googleapis.com/v1beta/interactions
  Headers: x-goog-api-key, Api-Revision: 2026-05-20.
- Body: {model, input: [{type: "text", text}, {type: "image", mime_type,
  data(base64)}], response_format: {type: "image", mime_type, aspect_ratio,
  image_size: "1K"|"2K"|"4K"}}.
- Response contains generated image bytes (interaction.output_image.data via
  the SDK; in raw REST the image appears as a part with base64 data).
- No seed / no negative prompt / no strength parameter.
- Editing with an input sketch preserves layout when instructed explicitly.
"""
from __future__ import annotations

import base64
import time
from typing import Any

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

API_BASE = "https://generativelanguage.googleapis.com/v1beta"

MODELS = [
    ModelInfo(
        id="gemini-3.1-flash-image",
        label="Gemini 3.1 Flash Image (Nano Banana 2)",
        description=(
            "Google's current workhorse image model. Renders the sketch as a "
            "photorealistic product with strong prompt understanding."
        ),
        capabilities={
            "sketch_input": "sketch",
            "seed": False,
            "num_outputs_max": 1,
            "aspect_ratio": True,
            "strength": False,
            "negative_prompt": False,
        },
        pricing_note="Per-image pricing; ≈ $0.04 per image (flash tier)",
        is_default=True,
    ),
    ModelInfo(
        id="gemini-3-pro-image",
        label="Gemini 3 Pro Image (Nano Banana Pro)",
        description="Higher-quality pro image model with up to 4K output.",
        capabilities={
            "sketch_input": "sketch",
            "seed": False,
            "num_outputs_max": 1,
            "aspect_ratio": True,
            "strength": False,
            "negative_prompt": False,
        },
        pricing_note="Premium per-image pricing; see Google AI pricing",
    ),
    ModelInfo(
        id="gemini-2.5-flash-image",
        label="Gemini 2.5 Flash Image (legacy)",
        description="Previous-generation image model, kept for compatibility.",
        capabilities={
            "sketch_input": "sketch",
            "seed": False,
            "num_outputs_max": 1,
            "aspect_ratio": True,
            "strength": False,
            "negative_prompt": False,
        },
        pricing_note="Priced like 2.5 Flash tokens; ≈ $0.04 per image",
    ),
]

ASPECTS = ["1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"]


def _closest_aspect(width: int, height: int) -> str:
    ratio = width / max(1, height)
    best, best_diff = "1:1", float("inf")
    for option in ASPECTS:
        w, h = option.split(":")
        diff = abs(ratio - int(w) / int(h))
        if diff < best_diff:
            best, best_diff = option, diff
    return best


def _find_images(node: Any, found: list[GeneratedImage]) -> None:
    """Recursively collect base64 image parts from any response shape."""
    if isinstance(node, dict):
        mime = node.get("mime_type") or node.get("mimeType")
        data = node.get("data") or node.get("inlineData", {}).get("data") \
            if isinstance(node.get("inlineData"), dict) else node.get("data")
        if isinstance(mime, str) and mime.startswith("image/") and isinstance(data, str) and data:
            try:
                found.append(GeneratedImage(data=base64.b64decode(data), mime=mime))
            except Exception:  # noqa: BLE001
                pass
            return
        for value in node.values():
            _find_images(value, found)
    elif isinstance(node, list):
        for item in node:
            _find_images(item, found)


class GeminiProvider(ImageGenerationProvider):
    id = "gemini"
    name = "Google Gemini"
    description = "Nano Banana image models with contextual sketch-to-render editing."
    docs_url = "https://aistudio.google.com/docs/image-generation"
    env_var_name = "GEMINI_API_KEY"

    capabilities = {
        "sketch_conditioning": "Image + text editing — instructs the model to realize the sketch; layout followed, not edge-locked",
        "image_to_image": True,
        "negative_prompt": False,
        "seed": False,
        "strength": False,
        "num_outputs": False,
        "aspect_ratio": True,
        "sync": True,
        "max_outputs": 1,
        "max_resolution": "1K / 2K / 4K by model",
        "auth_env_var": "GEMINI_API_KEY",
    }

    def models(self) -> list[ModelInfo]:
        return [ModelInfo(**m.__dict__) for m in MODELS]

    def _headers(self, api_key: str) -> dict[str, str]:
        return {"x-goog-api-key": api_key, "Api-Revision": "2026-05-20"}

    async def test_connection(self, api_key: str) -> ConnectionTestResult:
        start = time.perf_counter()
        try:
            async with make_client(20, 10) as client:
                resp = await client.get(f"{API_BASE}/models", headers=self._headers(api_key))
                latency = int((time.perf_counter() - start) * 1000)
                if resp.status_code in (400, 401, 403):
                    return ConnectionTestResult(
                        ok=False, latency_ms=latency,
                        message="Google rejected the API key.",
                        details={"status": resp.status_code},
                    )
                raise_for_provider_response(resp, "Google Gemini")
                names = [m.get("name", "") for m in resp.json().get("models", [])]
                image_models = [n for n in names if "image" in n]
                return ConnectionTestResult(
                    ok=True, latency_ms=latency,
                    message=f"Connected. {len(image_models)} image model(s) available.",
                    details={"image_models": image_models[:10]},
                )
        except httpx.TimeoutException:
            return ConnectionTestResult(ok=False, message="Connection timed out.")
        except ProviderError as exc:
            return ConnectionTestResult(ok=False, message=exc.message, details=exc.details)
        except Exception as exc:  # noqa: BLE001
            return ConnectionTestResult(ok=False, message=str(exc))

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
        image_size = "2K" if request.quality == "high" else "1K"
        payload = {
            "model": request.model,
            "input": [
                {"type": "text", "text": request.prompt},
                {
                    "type": "image",
                    "mime_type": request.sketch_mime,
                    "data": base64.b64encode(request.sketch_bytes).decode("ascii"),
                },
            ],
            "response_format": {
                "type": "image",
                "mime_type": "image/png",
                "aspect_ratio": _closest_aspect(request.width, request.height),
                "image_size": image_size,
            },
        }
        if on_status:
            await on_status("Sending sketch to Google Gemini")

        async with make_client(timeout_seconds, connect_seconds) as client:
            resp = await client.post(
                f"{API_BASE}/interactions", headers=self._headers(api_key), json=payload
            )
            raise_for_provider_response(resp, "Google Gemini")
            body = resp.json()

        if on_status:
            await on_status("Downloading result")
        found: list[GeneratedImage] = []
        _find_images(body, found)
        if not found:
            # Surface any text the model returned instead of an image.
            text = ""
            steps = body.get("steps") or []
            for step in steps:
                if isinstance(step, dict) and step.get("type") == "model_output":
                    text = str(step.get("output_text") or step.get("text") or "")[:300]
                    break
            raise ProviderError(
                "Gemini returned no image." + (f" Model said: {text}" if text else ""),
                details={"interaction_id": body.get("id")},
            )
        price = 0.134 if "pro" in request.model else 0.04
        return GenerationResult(
            images=found[:1],
            provider_job_id=body.get("id"),
            cost_estimate=price,
            currency="USD",
            raw={"interaction_id": body.get("id"), "model": request.model},
        )

    def estimate_cost(self, request: GenerationRequest) -> float | None:
        return 0.134 if "pro" in request.model else 0.04
