"""Replicate adapter — sketch-conditioned generation via FLUX Canny models.

Verified against https://replicate.com/docs/reference/http and the models'
published input schemas (2026-11):

- POST /v1/predictions  {"version": "<owner/model>", "input": {...}}
- Poll GET /v1/predictions/{id}  (status: starting|processing|succeeded|failed|canceled)
- flux-canny-pro inputs: prompt*, control_image* (URI or data URI), seed,
  steps (15..50), guidance (1..100), output_format (jpg|png),
  safety_tolerance (1..6), prompt_upsampling. Output: one image URI.
- flux-canny-dev inputs: prompt*, control_image* (canny edges are generated
  automatically from it), seed, guidance (0..100), megapixels
  (1|0.25|match_input), num_outputs (1..4), output_format (webp|jpg|png),
  output_quality, num_inference_steps (1..50). Output: list of URIs.
- Data URLs must be <= 256 KB; larger files go through POST /v1/files.
- metrics.predict_time is returned for completed predictions.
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

API_BASE = "https://api.replicate.com/v1"
# Replicate data URLs should stay <= 256 KB; above that use the files API.
DATA_URI_LIMIT = 200 * 1024

MODELS = [
    ModelInfo(
        id="black-forest-labs/flux-canny-pro",
        label="FLUX.1 Canny [pro]",
        description=(
            "Professional edge-guided generation. Follows the sketch's edges "
            "closely; best structure fidelity. One image per run."
        ),
        capabilities={
            "sketch_input": "raw_sketch",
            "seed": True,
            "num_outputs_max": 1,
            "aspect_ratio": False,
            "strength": False,
            "negative_prompt": False,
            "output_follows_input_size": True,
        },
        pricing_note="≈ $0.05 per image (BFL per-output pricing)",
        is_default=True,
    ),
    ModelInfo(
        id="black-forest-labs/flux-canny-dev",
        label="FLUX.1 Canny [dev]",
        description=(
            "Open-weights Canny Control-LoRA model. Automatically extracts "
            "edges from the uploaded sketch; up to 4 outputs per run."
        ),
        capabilities={
            "sketch_input": "raw_sketch",
            "seed": True,
            "num_outputs_max": 4,
            "aspect_ratio": False,
            "strength": False,
            "negative_prompt": False,
            "output_follows_input_size": True,
        },
        pricing_note="≈ $0.025 per image (BFL per-output pricing)",
    ),
]

PER_IMAGE_PRICE = {
    "black-forest-labs/flux-canny-pro": 0.05,
    "black-forest-labs/flux-canny-dev": 0.025,
}


class ReplicateProvider(ImageGenerationProvider):
    id = "replicate"
    name = "Replicate"
    description = "Hosted FLUX Canny models with edge-guided (sketch) conditioning."
    docs_url = "https://replicate.com/docs/reference/http"
    env_var_name = "REPLICATE_API_TOKEN"

    capabilities = {
        "sketch_conditioning": "Canny edge conditioning — the model follows the sketch's edges",
        "image_to_image": True,
        "negative_prompt": False,
        "seed": True,
        "strength": False,
        "num_outputs": True,
        "aspect_ratio": False,
        "sync": False,
        "max_outputs": 4,
        "max_resolution": "matches input sketch (pro) / up to 1440px (dev)",
        "auth_env_var": "REPLICATE_API_TOKEN",
    }

    def models(self) -> list[ModelInfo]:
        return [ModelInfo(**m.__dict__) for m in MODELS]

    def _headers(self, api_key: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {api_key}"}

    async def test_connection(self, api_key: str) -> ConnectionTestResult:
        start = time.perf_counter()
        try:
            async with make_client(20, 10) as client:
                resp = await client.get(f"{API_BASE}/account", headers=self._headers(api_key))
                raise_for_provider_response(resp, "Replicate")
                data = resp.json()
                latency = int((time.perf_counter() - start) * 1000)
                return ConnectionTestResult(
                    ok=True,
                    latency_ms=latency,
                    message=f"Connected as {data.get('username', 'unknown')}.",
                    details={"account": data},
                )
        except httpx.TimeoutException:
            return ConnectionTestResult(ok=False, message="Connection timed out.")
        except ProviderError as exc:
            return ConnectionTestResult(ok=False, message=exc.message, details=exc.details)
        except Exception as exc:  # noqa: BLE001
            return ConnectionTestResult(ok=False, message=str(exc))

    async def _upload_file(
        self, client: httpx.AsyncClient, api_key: str, data: bytes, filename: str, mime: str
    ) -> str:
        resp = await client.post(
            f"{API_BASE}/files",
            headers=self._headers(api_key),
            files={"content": (filename, data, mime)},
        )
        raise_for_provider_response(resp, "Replicate")
        return resp.json()["urls"]["get"]

    async def _resolve_control_image(
        self, client: httpx.AsyncClient, api_key: str, request: GenerationRequest
    ) -> str:
        assert request.sketch_bytes is not None
        if len(request.sketch_bytes) <= DATA_URI_LIMIT:
            return data_uri(request.sketch_bytes, request.sketch_mime)
        ext = "png" if "png" in request.sketch_mime else "jpg"
        return await self._upload_file(
            client, api_key, request.sketch_bytes, f"sketch.{ext}", request.sketch_mime
        )

    def _build_input(self, request: GenerationRequest, control_image: str) -> dict:
        model = request.model
        inp: dict = {
            "prompt": request.prompt,
            "control_image": control_image,
            "output_format": "png",
        }
        if model.endswith("-dev"):
            if request.seed is not None:
                inp["seed"] = request.seed
            inp["num_outputs"] = max(1, min(request.num_outputs, 4))
            if request.quality == "draft":
                inp["num_inference_steps"] = 20
            elif request.quality == "high":
                inp["num_inference_steps"] = 45
            inp["megapixels"] = "match_input"
        else:  # pro
            if request.seed is not None:
                inp["seed"] = request.seed
            if request.quality == "draft":
                inp["steps"] = 30
            elif request.quality == "high":
                inp["steps"] = 50
        for key, value in (request.extra or {}).items():
            if key in {"steps", "guidance", "safety_tolerance", "prompt_upsampling",
                       "num_inference_steps", "megapixels"}:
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
                await on_status("Submitting request to Replicate")
            control_image = await self._resolve_control_image(client, api_key, request)
            payload = {
                "version": request.model,
                "input": self._build_input(request, control_image),
            }
            resp = await client.post(
                f"{API_BASE}/predictions", headers=headers, json=payload
            )
            raise_for_provider_response(resp, "Replicate")
            prediction = resp.json()
            prediction_id = prediction["id"]

            # Poll until terminal state
            deadline = asyncio.get_event_loop().time() + timeout_seconds
            status_note = {"processing": "Generating image", "starting": "Waiting for a GPU worker"}
            while prediction.get("status") not in ("succeeded", "failed", "canceled"):
                if asyncio.get_event_loop().time() > deadline:
                    raise ProviderError(
                        "Replicate generation exceeded the configured timeout.",
                        details={"prediction_id": prediction_id},
                    )
                await asyncio.sleep(2.0)
                poll = await client.get(
                    f"{API_BASE}/predictions/{prediction_id}", headers=headers
                )
                raise_for_provider_response(poll, "Replicate")
                prediction = poll.json()
                if on_status:
                    note = status_note.get(prediction.get("status", ""), "Working")
                    await on_status(note)

            if prediction.get("status") == "canceled":
                raise ProviderError("Replicate prediction was canceled.",
                                    details={"prediction_id": prediction_id})
            if prediction.get("status") == "failed" or prediction.get("error"):
                raise ProviderError(
                    f"Replicate prediction failed: {prediction.get('error') or 'unknown error'}",
                    details={"prediction_id": prediction_id},
                )

            if on_status:
                await on_status("Downloading result")
            output = prediction.get("output")
            urls = output if isinstance(output, list) else [output]
            images: list[GeneratedImage] = []
            for url in urls:
                if not url:
                    continue
                data, mime = await download_bytes(client, url, headers=headers)
                images.append(GeneratedImage(data=data, mime=mime))
            if not images:
                raise ProviderError("Replicate returned no image output.",
                                    details={"prediction_id": prediction_id})

            metrics = prediction.get("metrics") or {}
            predict_time = metrics.get("predict_time")
            cost = PER_IMAGE_PRICE.get(request.model)
            return GenerationResult(
                images=images,
                provider_job_id=prediction_id,
                cost_estimate=cost,
                currency="USD",
                raw={
                    "status": prediction.get("status"),
                    "predict_time": predict_time,
                    "metrics": metrics,
                    "web_url": (prediction.get("urls") or {}).get("web"),
                },
            )

    def estimate_cost(self, request: GenerationRequest) -> float | None:
        base = PER_IMAGE_PRICE.get(request.model)
        if base is None:
            return None
        outputs = request.num_outputs if request.model.endswith("-dev") else 1
        return round(base * outputs, 4)
