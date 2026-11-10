"""Generation pipeline tests — exercised end-to-end with the offline mock
provider (clearly NOT real AI; the mock adapter stamps its output).

Real-generation tests against live providers are intentionally separate:
see test_real_api.py (skipped unless RUN_REAL_API_TESTS=1 with keys).
"""
from __future__ import annotations

import time

import pytest


def _upload_sketch(client, sketch_png) -> str:
    resp = client.post(
        "/api/images/upload",
        files={"file": ("sketch.png", sketch_png, "image/png")},
        data={"kind": "sketch"},
    )
    assert resp.status_code == 200
    return resp.json()["id"]


def _wait_for_terminal(client, generation_id: str, timeout_s: float = 30.0) -> dict:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        body = client.get(f"/api/generations/{generation_id}").json()
        if body["status"] in ("succeeded", "failed", "canceled"):
            return body
        time.sleep(0.25)
    raise AssertionError("Generation did not reach a terminal state in time")


def test_mock_generation_end_to_end(client, sketch_png):
    sketch_id = _upload_sketch(client, sketch_png)
    resp = client.post(
        "/api/generations",
        json={
            "sketch_image_id": sketch_id,
            "provider": "mock",
            "model": "placeholder-render",
            "settings": {"num_outputs": 2, "width": 512, "height": 384, "material": "Walnut Wood"},
        },
    )
    assert resp.status_code == 200
    gen = resp.json()
    assert gen["status"] in ("pending", "processing", "succeeded")
    assert gen["provider"] == "mock"
    assert "walnut" in gen["prompt"].lower()

    final = _wait_for_terminal(client, gen["id"])
    assert final["status"] == "succeeded", final.get("error")
    assert len(final["outputs"]) == 2

    output = final["outputs"][0]
    assert output["kind"] == "generated"
    assert output["width"] == 512
    file_resp = client.get(output["url"])
    assert file_resp.status_code == 200
    assert file_resp.content[:8] == b"\x89PNG\r\n\x1a\n"

    # status endpoint exposes progress bookkeeping
    status = client.get(f"/api/generations/{gen['id']}/status").json()
    assert status["status"] == "succeeded"


def test_generation_validation_errors(client, sketch_png):
    sketch_id = _upload_sketch(client, sketch_png)

    # unknown provider
    resp = client.post(
        "/api/generations",
        json={"sketch_image_id": sketch_id, "provider": "nope", "model": "x"},
    )
    assert resp.status_code == 404

    # unknown model for a real provider
    resp = client.post(
        "/api/generations",
        json={"sketch_image_id": sketch_id, "provider": "replicate", "model": "nope/model"},
    )
    assert resp.status_code == 422

    # missing sketch
    resp = client.post(
        "/api/generations",
        json={"sketch_image_id": "img_missing", "provider": "mock", "model": "placeholder-render"},
    )
    assert resp.status_code == 422

    # seed requested on a model that does not support it (OpenAI)
    resp = client.post(
        "/api/generations",
        json={
            "sketch_image_id": sketch_id,
            "provider": "openai",
            "model": "gpt-image-1.5",
            "settings": {"seed": 42},
        },
    )
    assert resp.status_code == 422


def test_variations_and_history(client, sketch_png):
    sketch_id = _upload_sketch(client, sketch_png)
    resp = client.post(
        "/api/generations",
        json={"sketch_image_id": sketch_id, "provider": "mock", "model": "placeholder-render"},
    )
    base = _wait_for_terminal(client, resp.json()["id"])
    assert base["status"] == "succeeded"

    resp = client.post(
        "/api/generations/variations",
        json={
            "base_generation_id": base["id"],
            "variations": [{"material": "Copper"}, {"finish": "glossy", "colour": "deep navy"}],
        },
    )
    assert resp.status_code == 200
    variations = resp.json()
    assert len(variations) == 2
    batch_ids = {v["batch_id"] for v in variations}
    assert len(batch_ids) == 1

    for variation in variations:
        final = _wait_for_terminal(client, variation["id"])
        assert final["status"] == "succeeded", final.get("error")
        settings = final["settings"]
        assert settings.get("material") == "Copper" or settings.get("finish") == "glossy"

    # history listing with filters
    resp = client.get("/api/generations", params={"batch_id": variations[0]["batch_id"]})
    assert resp.json()["total"] == 2

    resp = client.get("/api/generations", params={"status": "succeeded", "limit": 5})
    assert all(item["status"] == "succeeded" for item in resp.json()["items"])

    # regenerate creates a new attempt
    resp = client.post(f"/api/generations/regenerate/{base['id']}")
    assert resp.status_code == 200
    assert resp.json()["attempt"] == 2
    final = _wait_for_terminal(client, resp.json()["id"])
    assert final["status"] == "succeeded"

    # delete cleans up
    resp = client.delete(f"/api/generations/{variations[0]['id']}")
    assert resp.status_code == 200
    assert client.get(f"/api/generations/{variations[0]['id']}").status_code == 404


def test_analytics_uses_real_data(client, sketch_png):
    sketch_id = _upload_sketch(client, sketch_png)
    client.post(
        "/api/generations",
        json={"sketch_image_id": sketch_id, "provider": "mock", "model": "placeholder-render"},
    )
    resp = client.get("/api/analytics/summary")
    assert resp.status_code == 200
    body = resp.json()
    assert body["totals"]["generations"] >= 1
    assert body["totals"]["materials"] >= 15
    assert len(body["timeline"]) == 14
    assert body["totals"]["projects"] == body["totals"]["projects"]  # shape sanity
