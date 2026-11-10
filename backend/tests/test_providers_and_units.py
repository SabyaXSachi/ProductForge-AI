"""Provider management API tests + unit tests for secrets and prompt builder."""
from __future__ import annotations

from app.core.utils import mask_key
from app.services.generation.prompt_builder import build_negative, build_prompt
from app.services.secrets import decrypt_value, encrypt_value


def test_providers_endpoint_masks_keys(client, test_env):
    # store a key via the API
    resp = client.put("/api/providers/replicate/config", json={"api_key": "r8_secret_token_value_1234"})
    assert resp.status_code == 200
    info = resp.json()
    assert info["configured"] is True
    # masked: never contains the full secret
    assert "r8_secret_token_value_1234" not in resp.text
    assert "*" in info["key_masked"]

    # test endpoint reports a result (invalid key -> ok=False auth error class)
    resp = client.post("/api/providers/replicate/test")
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is False  # not a valid Replicate token

    # clear stored key again
    resp = client.put("/api/providers/replicate/config", json={"clear_api_key": True})
    assert resp.status_code == 200
    assert resp.json()["configured"] is False


def test_defaults_endpoints(client):
    resp = client.put("/api/providers/defaults/current", json={"default_provider": "stability"})
    assert resp.status_code == 200
    assert resp.json()["default_provider"] == "stability"

    resp = client.get("/api/settings")
    assert resp.json()["default_provider"] == "stability"


def test_secret_encryption_roundtrip():
    secret = "sk-test-abc123"
    encrypted = encrypt_value(secret)
    assert secret not in encrypted
    assert decrypt_value(encrypted) == secret
    assert mask_key(secret).endswith("c123")
    assert mask_key(secret).startswith("sk-")


def test_prompt_builder_composition():
    prompt = build_prompt(
        {
            "product_category": "electronics",
            "product_name": "Radio",
            "material": "anodised aluminium",
            "colour": "space grey",
            "finish": "matte",
            "lighting": "soft studio lighting",
            "background": "white background",
            "camera_angle": "front view",
            "style": "photorealistic product render",
            "auto_enhance_prompt": True,
            "prompt": " emphasise the speaker grille ",
        }
    )
    assert "consumer electronics product" in prompt
    assert '"Radio"' in prompt
    assert "anodised aluminium" in prompt
    assert "front view" in prompt
    assert "emphasise the speaker grille" in prompt
    assert "studio-grade" in prompt  # enhancement part

    negative = build_negative({"negative_prompt": "extra buttons"})
    assert "blurry" in negative
    assert "extra buttons" in negative
