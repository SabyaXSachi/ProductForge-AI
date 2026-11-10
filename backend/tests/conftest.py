"""Pytest fixtures — isolated app instance with a temporary data directory."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

# Configure the environment BEFORE the app (and its cached settings) load.
# The data directory is injected per test session via PF_DATA_DIR below.


@pytest.fixture(scope="session")
def test_env(tmp_path_factory):
    data_dir = tmp_path_factory.mktemp("pf_data")
    os.environ["PF_DATA_DIR"] = str(data_dir)
    os.environ["PF_ENABLE_MOCK_PROVIDER"] = "1"
    os.environ["PF_ENV"] = "test"
    yield data_dir


@pytest.fixture(scope="session")
def client(test_env):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def sketch_png() -> bytes:
    import io

    from PIL import Image, ImageDraw

    img = Image.new("RGB", (320, 240), "white")
    draw = ImageDraw.Draw(img)
    draw.ellipse([80, 60, 240, 180], outline="black", width=3)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
