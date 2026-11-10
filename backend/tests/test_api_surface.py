"""Health, projects, materials, images, preprocessing — API surface tests."""
from __future__ import annotations


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["app"] == "ProductForge AI"


def test_project_crud(client):
    # create
    resp = client.post("/api/projects", json={"name": "Fixture Project", "category": "furniture"})
    assert resp.status_code == 200
    project = resp.json()
    assert project["name"] == "Fixture Project"
    assert project["sketch_count"] == 0

    # read
    resp = client.get(f"/api/projects/{project['id']}")
    assert resp.status_code == 200
    assert resp.json()["description"] == ""

    # update
    resp = client.patch(f"/api/projects/{project['id']}", json={"description": "Updated"})
    assert resp.json()["description"] == "Updated"

    # list + search
    resp = client.get("/api/projects", params={"search": "fixture"})
    assert any(p["id"] == project["id"] for p in resp.json())

    # delete
    resp = client.delete(f"/api/projects/{project['id']}")
    assert resp.status_code == 200
    resp = client.get(f"/api/projects/{project['id']}")
    assert resp.status_code == 404


def test_materials_seeded_and_search(client):
    resp = client.get("/api/materials")
    assert resp.status_code == 200
    materials = resp.json()
    assert len(materials) >= 15  # default library seeded on startup
    names = {m["name"] for m in materials}
    assert "Walnut Wood" in names

    resp = client.get("/api/materials", params={"search": "walnut"})
    assert len(resp.json()) == 1

    # create custom material
    resp = client.post(
        "/api/materials",
        json={"name": "Titanium", "category": "metal", "prompt_description": "brushed titanium"},
    )
    assert resp.status_code == 200
    created = resp.json()
    assert created["is_custom"] is True

    # duplicate name rejected
    resp = client.post("/api/materials", json={"name": "Titanium"})
    assert resp.status_code == 422

    # delete custom
    resp = client.delete(f"/api/materials/{created['id']}")
    assert resp.status_code == 200


def test_image_upload_validation(client, sketch_png):
    # valid upload
    resp = client.post(
        "/api/images/upload",
        files={"file": ("sketch.png", sketch_png, "image/png")},
        data={"kind": "sketch"},
    )
    assert resp.status_code == 200
    image = resp.json()
    assert image["width"] == 320
    assert image["height"] == 240
    assert image["url"].startswith("/media/")

    # file bytes served correctly
    resp = client.get(image["url"])
    assert resp.status_code == 200
    assert resp.content == sketch_png

    # non-image rejected (magic byte sniffing)
    resp = client.post(
        "/api/images/upload",
        files={"file": ("evil.png", b"not an image at all", "image/png")},
        data={"kind": "sketch"},
    )
    assert resp.status_code == 422

    # bad kind rejected
    resp = client.post(
        "/api/images/upload",
        files={"file": ("sketch.png", sketch_png, "image/png")},
        data={"kind": "generated"},
    )
    assert resp.status_code == 422


def test_preprocessing_preview_and_apply(client, sketch_png):
    resp = client.post(
        "/api/images/upload",
        files={"file": ("sketch.png", sketch_png, "image/png")},
        data={"kind": "sketch"},
    )
    image_id = resp.json()["id"]

    # ops list is discoverable
    resp = client.get("/api/preprocessing/ops")
    ops = {op["op"] for op in resp.json()}
    assert {"grayscale", "canny_edges", "denoise", "crop", "resize"} <= ops

    # preview returns a data URL without saving
    resp = client.post(
        "/api/preprocessing/preview",
        json={"image_id": image_id, "ops": [{"op": "grayscale"}, {"op": "canny_edges"}]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["data_url"].startswith("data:image/png;base64,")

    # apply saves a processed image linked to the source
    resp = client.post(
        "/api/preprocessing/apply",
        json={"image_id": image_id, "ops": [{"op": "grayscale"}], "name": "gray"},
    )
    assert resp.status_code == 200
    processed = resp.json()
    assert processed["kind"] == "processed"

    # unknown image id -> 404
    resp = client.post("/api/preprocessing/preview", json={"image_id": "img_missing", "ops": []})
    assert resp.status_code == 404
