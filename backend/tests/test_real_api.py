"""Optional REAL generation tests against live providers.

These tests make PAID API calls and are skipped unless explicitly enabled:

    set RUN_REAL_API_TESTS=1
    set REPLICATE_API_TOKEN=r8_...      (and/or FAL_KEY / STABILITY_API_KEY /
                                         OPENAI_API_KEY / GEMINI_API_KEY)
    pytest tests/test_real_api.py -v

They are clearly separated from the mock tests above: a pass here means a
real image was generated and downloaded from the provider.
"""
from __future__ import annotations

import os

import pytest

pytestmark = [
    pytest.mark.skipif(
        os.environ.get("RUN_REAL_API_TESTS") != "1",
        reason="Real API tests are disabled (set RUN_REAL_API_TESTS=1 to enable; PAID calls)",
    )
]

REAL_CASES = [
    ("replicate", "black-forest-labs/flux-canny-pro", "REPLICATE_API_TOKEN"),
    ("fal", "fal-ai/flux-canny", "FAL_KEY"),
    ("stability", "sketch", "STABILITY_API_KEY"),
    ("openai", "gpt-image-1.5", "OPENAI_API_KEY"),
    ("gemini", "gemini-3.1-flash-image", "GEMINI_API_KEY"),
]


def _upload_sketch(client) -> str:
    import io

    from PIL import Image, ImageDraw

    img = Image.new("RGB", (512, 384), "white")
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([120, 100, 400, 300], radius=24, outline="black", width=4)
    draw.line([160, 200, 360, 200], fill="black", width=3)
    buf = io.BytesIO()
    img.save(buf, format="PNG")

    resp = client.post(
        "/api/images/upload",
        files={"file": ("real_sketch.png", buf.getvalue(), "image/png")},
        data={"kind": "sketch"},
    )
    return resp.json()["id"]


@pytest.mark.parametrize("provider,model,env_var", REAL_CASES)
def test_real_generation(client, provider, model, env_var):
    if not os.environ.get(env_var):
        pytest.skip(f"{env_var} not configured")
    sketch_id = _upload_sketch(client)
    resp = client.post(
        "/api/generations",
        json={
            "sketch_image_id": sketch_id,
            "provider": provider,
            "model": model,
            "settings": {"num_outputs": 1, "product_category": "consumer_product",
                          "product_name": "Test device"},
        },
    )
    assert resp.status_code == 200, resp.text
    gen_id = resp.json()["id"]

    import time

    deadline = time.time() + 300
    while time.time() < deadline:
        body = client.get(f"/api/generations/{gen_id}").json()
        if body["status"] in ("succeeded", "failed"):
            break
        time.sleep(2)
    assert body["status"] == "succeeded", body.get("error")
    assert len(body["outputs"]) >= 1
    file_resp = client.get(body["outputs"][0]["url"])
    assert file_resp.status_code == 200
    assert len(file_resp.content) > 10_000  # a real render, not an empty file
