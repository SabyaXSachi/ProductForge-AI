"""fal.ai adapter — sketch-conditioned generation via FLUX Canny endpoints.

Verified against https://fal.ai/docs/model-endpoints/queue and fal's
published input schemas (2026-11):

- Auth header: `Authorization: Key <FAL_KEY>`.
- Submit:   POST https://queue.fal.run/{endpoint_id}  -> {request_id, status_url, response_url, ...}
- Poll:     GET {status_url}  -> status IN_QUEUE | IN_PROGRESS | COMPLETED
- Result:   GET {response_url} -> model output, image models return
            {images: [{url, width, height, content_type}], seed, ...}
- Inputs accept base64 data URIs for images.
- Use only the URLs returned by the API (status URLs built by hand can 405).
"""
from __future__ import annotations

import asyncio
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
    data_uri,
    download_bytes,
    make_client,
    raise_for_provider_response,
)

QUEUE_BASE = "https://queue.fal.run"

MODELS = [
    ModelInfo(
        id="fal-ai/flux-canny",
        label="FLUX.1 [dev] Canny",
        description=(
            "Edge-conditioned FLUX dev model. Passes the sketch as the canny "
            "control image; custom output sizes supported."
        ),
        capabilities={
            "sketch_input": "raw_sketch",
            "seed": True,
            "num_outputs_max": 4,
            "aspect_ratio": True,
            "strength": False,
            "negative_prompt": False,
        },
        pricing_note="≈ $0.025 per image (fal per-output pricing)",
    ),
    ModelInfo(
        id="fal-ai/flux-canny/pro",
        label="FLUX.1 Canny [pro]",
        description=(
            "Professional edge-guided generation (BFL pro endpoint). Follows "
            "the sketch's edges closely; aspect-ratio presets."
        ),
        capabilities={
            "sketch_input": "raw_sketch",
            "seed": True,
            "num_outputs_max": 4,
            "aspect_ratio": True,
            "strength": False,
            "negative_prompt": False,
        },
        pricing_note="≈ $0.04 per image (fal per-output pricing)",
        is_default=True,
    ),
]

PER_IMAGE_PRICE = {
    "fal-ai/flux-canny": 0.025,
    "fal-ai/flux-canny/pro": 0.04,
}

PRO_ASPECTS = ["1:1", "16:9", "9:16", "3:2", "2:3", "4:3", "3:4", "21:9", "9:21"]


def _closest_aspect(width: int, height: int) -> str:
    ratio = width / max(1, height)
    best, best_diff = "1:1", float("inf")
    for option in PRO_ASPECTS:
        w, h = option.split(":")
        diff = abs(ratio - int(w) / int(h))
        if diff < best_diff:
            best, best_diff = option, diff
    return best


class FalProvider(ImageGenerationProvider):
    id = "fal"
    name = "fal.ai"
    description = "Fast hosted diffusion endpoints with a queue-based async API."
    docs_url = "https://fal.ai/docs/model-endpoints/queue"
    env_var_name = "FAL_KEY"

    capabilities = {
        "sketch_conditioning": "Canny control image — sketch edges guide the generation",
        "image_to_image": True,
        "negative_prompt": False,
        "seed": True,
        "strength": False,
        "num_outputs": True,
        "aspect_ratio": True,
        "sync": False,
        "max_outputs": 4,
        "max_resolution": "custom width/height (dev) or aspect presets (pro)",
        "auth_env_var": "FAL_KEY",
    }

    def models(self) -> list[ModelInfo]:
        return [ModelInfo(**m.__dict__) for m in MODELS]

    def _headers(self, api_key: str) -> dict[str, str]:
        return {"Authorization": f"Key {api_key}"}

    async def test_connection(self, api_key: str) -> ConnectionTestResult:
        """Zero-cost auth probe: an empty submit must fail validation (422)
        when the key is valid, and 401/403 when it is not."""
        start = time.perf_counter()
        try:
            async with make_client(20, 10) as client:
                resp = await client.post(
                    f"{QUEUE_BASE}/fal-ai/flux-canny",
                    headers=self._headers(api_key),
                    json={},
                )
                latency = int((time.perf_counter() - start) * 1000)
                if resp.status_code in (401, 403):
                    return ConnectionTestResult(
                        ok=False, latency_ms=latency,
                        message="fal.ai rejected the API key.",
                        details={"status": resp.status_code},
                    )
                if resp.status_code in (200, 202, 400, 422):
                    # 200/202 should not happen with an empty body; if it does,
                    # cancel the accidentally-created request immediately.
                    request_id = None
                    try:
                        request_id = resp.json().get("request_id")
                    except Exception:  # noqa: BLE001
                        pass
                    if request_id:
                        await client.put(
                            f"{QUEUE_BASE}/fal-ai/flux-canny/requests/{request_id}/cancel",
                            headers=self._headers(api_key),
                        )
                        return ConnectionTestResult(
                            ok=True, latency_ms=latency,
                            message="Key accepted (test request was cancelled immediately).",
                        )
                    return ConnectionTestResult(
                        ok=True, latency_ms=latency,
                        message="Key accepted (validation check).",
                    )
                return ConnectionTestResult(
                    ok=False, latency_ms=latency,
                    message=f"Unexpected response from fal.ai (HTTP {resp.status_code}).",
                    details={"status": resp.status_code, "response": resp.text[:300]},
                )
        except httpx.TimeoutException:
            return ConnectionTestResult(ok=False, message="Connection timed out.")
        except Exception as exc:  # noqa: BLE001
            return ConnectionTestResult(ok=False, message=str(exc))

    def _build_input(self, request: GenerationRequest) -> dict:
        assert request.sketch_bytes is not None
        control_image = data_uri(request.sketch_bytes, request.sketch_mime)
        inp: dict = {"prompt": request.prompt, "control_image": control_image}
        if request.model == "fal-ai/flux-canny/pro":
            inp["aspect_ratio"] = _closest_aspect(request.width, request.height)
            inp["num_images"] = max(1, min(request.num_outputs, 4))
            if request.quality == "high":
                inp["prompt_upsampling"] = False
        else:
            inp["image_size"] = {"width": request.width, "height": request.height}
            inp["num_images"] = max(1, min(request.num_outputs, 4))
            if request.quality == "draft":
                inp["num_inference_steps"] = 16
            elif request.quality == "high":
                inp["num_inference_steps"] = 40
        if request.seed is not None:
            inp["seed"] = request.seed
        inp["output_format"] = "png"
        for key, value in (request.extra or {}).items():
            if key in {"guidance_scale", "num_inference_steps", "prompt_upsampling",
                       "safety_tolerance", "enable_safety_checker"}:
                inp[key] = value
        return inp

    async def generate(
        self,
        api_key: str,
        request: GenerationRequest,
        *,
        timeout_seconds: float,
        connect_seconds: float,
        on_status=None,
    ) -> GenerationResult:
        headers = self._headers(api_key)
        async with make_client(timeout_seconds, connect_seconds) as client:
            if on_status:
                await on_status("Submitting request to fal.ai")
            resp = await client.post(
                f"{QUEUE_BASE}/{request.model}",
                headers=headers,
                json=self._build_input(request),
            )
            raise_for_provider_response(resp, "fal.ai")
            submission = resp.json()
            request_id = submission.get("request_id")
            status_url = submission.get("status_url")
            response_url = submission.get("response_url")
            if not (request_id and status_url and response_url):
                raise ProviderError("fal.ai did not return queue URLs.",
                                    details={"response": submission})

            deadline = asyncio.get_event_loop().time() + timeout_seconds
            status = "IN_QUEUE"
            while status != "COMPLETED":
                if asyncio.get_event_loop().time() > deadline:
                    raise ProviderError("fal.ai generation exceeded the configured timeout.",
                                        details={"request_id": request_id})
                await asyncio.sleep(2.0)
                poll = await client.get(f"{status_url}?logs=0", headers=headers)
                raise_for_provider_response(poll, "fal.ai")
                body = poll.json()
                status = body.get("status", "IN_QUEUE")
                if on_status:
                    if status == "IN_QUEUE":
                        await on_status(f"Queued (position {body.get('queue_position', '?')})")
                    else:
                        await on_status("Generating image")
                if status == "COMPLETED":
                    error = body.get("error") or body.get("error_type")
                    if error:
                        raise ProviderError(f"fal.ai request failed: {error}",
                                            details={"request_id": request_id})

            if on_status:
                await on_status("Downloading result")
            result_resp = await client.get(response_url, headers=headers)
            raise_for_provider_response(result_resp, "fal.ai")
            result = result_resp.json()
            images: list[GeneratedImage] = []
            for item in result.get("images", []):
                url = item.get("url")
                if not url:
                    continue
                data, mime = await download_bytes(client, url)
                images.append(GeneratedImage(data=data, mime=mime))
            if not images:
                raise ProviderError("fal.ai returned no image output.",
                                    details={"request_id": request_id})
            cost = PER_IMAGE_PRICE.get(request.model)
            return GenerationResult(
                images=images,
                provider_job_id=request_id,
                cost_estimate=round(cost * len(images), 4) if cost else None,
                currency="USD",
                raw={
                    "seed": result.get("seed"),
                    "inference_time": (result.get("timings") or {}).get("inference_time"),
                    "image_count": len(images),
                },
            )

    def estimate_cost(self, request: GenerationRequest) -> float | None:
        base = PER_IMAGE_PRICE.get(request.model)
        if base is None:
            return None
        return round(base * max(1, request.num_outputs), 4)
