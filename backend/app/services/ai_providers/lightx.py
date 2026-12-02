"""LightX adapter — sketch-to-image via LightX's sketch2image API.

Verified against https://docs.lightxeditor.com/api/ai-sketch-to-image (v2):
- Step 1: POST https://api.lightxeditor.com/external/api/v2/uploadImageUrl
  {"uploadType": "imageUrl", "size": <bytes>, "contentType": <mime>}
  -> {"body": {"uploadImage": <presigned S3 PUT url>, "imageUrl": <cdn url>}}
- Step 2: PUT image bytes to the presigned uploadImage URL.
- Step 3: POST https://api.lightxeditor.com/external/api/v2/sketch2image/
  {"imageUrl": <cdn url>, "textPrompt": <prompt>, "strength": 0.5}
  -> {"body": {"orderId": <id>, "status": "init"}}
- Step 4: Poll POST .../v2/sketch2image/status (or same endpoint with orderId)
  -> {"body": {"status": "active", "output": <result url>}}
- Auth: x-api-key header. 1 credit per generation. JPEG output.
- Min image size 512x512.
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
    download_bytes,
    make_client,
    raise_for_provider_response,
)

API_BASE = "https://api.lightxeditor.com/external/api/v2"
UPLOAD_URL = f"{API_BASE}/uploadImageUrl"
SKETCH2IMAGE_URL = f"{API_BASE}/sketch2image/"
STATUS_URL = f"{API_BASE}/sketch2image/status"

MODELS = [
    ModelInfo(
        id="sketch2image",
        label="Sketch to image",
        description=(
            "LightX sketch-to-image: transforms a sketch into a detailed image "
            "guided by a text prompt. Output JPEG, 1 credit per generation."
        ),
        capabilities={
            "sketch_input": "sketch",
            "seed": False,
            "num_outputs_max": 1,
            "aspect_ratio": False,
            "strength": True,
            "negative_prompt": False,
            "output_follows_input_size": False,
        },
        pricing_note="1 credit per image (25 free credits on signup)",
        is_default=True,
    ),
]


class LightXProvider(ImageGenerationProvider):
    id = "lightx"
    name = "LightX"
    description = "Sketch-to-image generation via LightX's sketch2image API."
    docs_url = "https://docs.lightxeditor.com/api/ai-sketch-to-image"
    env_var_name = "LIGHTX_API_KEY"

    capabilities = {
        "sketch_conditioning": "Sketch-to-image with text prompt guidance",
        "image_to_image": True,
        "negative_prompt": False,
        "seed": False,
        "strength": True,
        "num_outputs": False,
        "aspect_ratio": False,
        "sync": False,
        "max_outputs": 1,
        "max_resolution": "varies",
        "auth_env_var": "LIGHTX_API_KEY",
    }

    def models(self) -> list[ModelInfo]:
        return [ModelInfo(**m.__dict__) for m in MODELS]

    def _headers(self, api_key: str) -> dict[str, str]:
        return {"x-api-key": api_key, "Content-Type": "application/json"}

    async def test_connection(self, api_key: str) -> ConnectionTestResult:
        # LightX has no health/balance endpoint; key is validated on first use.
        return ConnectionTestResult(
            ok=True,
            message="LightX key accepted (validated on first generation).",
        )

    async def _upload_image(
        self, client: httpx.AsyncClient, api_key: str, data: bytes, mime: str
    ) -> str:
        # Step 1: get presigned upload URL
        resp = await client.post(
            UPLOAD_URL,
            headers=self._headers(api_key),
            json={"uploadType": "imageUrl", "size": len(data), "contentType": mime},
        )
        raise_for_provider_response(resp, "LightX")
        body = resp.json().get("body", {})
        upload_url = body.get("uploadImage")
        image_url = body.get("imageUrl")
        if not (upload_url and image_url):
            raise ProviderError("LightX did not return upload URLs.", details={"response": resp.json()})
        # Step 2: PUT bytes to presigned URL
        put_resp = await client.put(upload_url, content=data, headers={"Content-Type": mime})
        raise_for_provider_response(put_resp, "LightX upload")
        return image_url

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
        headers = self._headers(api_key)
        async with make_client(timeout_seconds, connect_seconds) as client:
            if on_status:
                await on_status("Uploading sketch")
            image_url = await self._upload_image(
                client, api_key, request.sketch_bytes, request.sketch_mime
            )

            if on_status:
                await on_status("Submitting request")
            strength = request.strength if request.strength is not None else 0.5
            strength = max(0.0, min(1.0, strength))
            payload = {
                "imageUrl": image_url,
                "textPrompt": request.prompt,
                "strength": strength,
            }
            resp = await client.post(SKETCH2IMAGE_URL, headers=headers, json=payload)
            raise_for_provider_response(resp, "LightX")
            body = resp.json().get("body", {})
            order_id = body.get("orderId")
            if not order_id:
                raise ProviderError("LightX did not return an order ID.", details={"response": resp.json()})

            # Poll for result
            deadline = asyncio.get_event_loop().time() + timeout_seconds
            status = body.get("status", "init")
            output_url = None
            while status not in ("active", "failed", "completed"):
                if asyncio.get_event_loop().time() > deadline:
                    raise ProviderError("LightX generation exceeded the configured timeout.",
                                        details={"order_id": order_id})
                await asyncio.sleep(3.0)
                if on_status:
                    await on_status("Generating image")
                poll = await client.post(
                    STATUS_URL, headers=headers, json={"orderId": order_id}
                )
                raise_for_provider_response(poll, "LightX")
                poll_body = poll.json().get("body", {})
                status = poll_body.get("status", status)
                output_url = poll_body.get("output") or output_url
                if status in ("failed",):
                    raise ProviderError(f"LightX generation failed (order {order_id}).",
                                        details={"order_id": order_id})

            if not output_url:
                raise ProviderError("LightX returned no output image.", details={"order_id": order_id})

            if on_status:
                await on_status("Downloading result")
            data, mime = await download_bytes(client, output_url)
            return GenerationResult(
                images=[GeneratedImage(data=data, mime=mime)],
                provider_job_id=order_id,
                cost_estimate=0.01,
                currency="USD",
                raw={"order_id": order_id, "status": status},
            )

    def estimate_cost(self, request: GenerationRequest) -> float | None:
        return 0.01
