"""Image preprocessing operations implemented with Pillow / OpenCV / NumPy.

Every op is registered with metadata (label, params) so the API can expose
a discoverable list to the frontend. All ops take and return PIL Images.
"""
from __future__ import annotations

from typing import Any, Callable

import cv2
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps


def _to_cv(im: Image.Image) -> np.ndarray:
    if im.mode == "RGBA":
        im = im.convert("RGB")
    return cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)


def _from_cv(arr: np.ndarray) -> Image.Image:
    return Image.fromarray(cv2.cvtColor(arr, cv2.COLOR_BGR2RGB))


# --- op implementations ------------------------------------------------------


def op_grayscale(im: Image.Image, p: dict) -> Image.Image:
    return ImageOps.grayscale(im).convert("RGB")


def op_autocontrast(im: Image.Image, p: dict) -> Image.Image:
    cutoff = float(p.get("cutoff", 1))
    return ImageOps.autocontrast(im, cutoff=cutoff)


def op_brightness(im: Image.Image, p: dict) -> Image.Image:
    factor = float(p.get("factor", 1.0))
    return ImageEnhance.Brightness(im).enhance(factor)


def op_contrast(im: Image.Image, p: dict) -> Image.Image:
    factor = float(p.get("factor", 1.0))
    return ImageEnhance.Contrast(im).enhance(factor)


def op_sharpness(im: Image.Image, p: dict) -> Image.Image:
    """Line enhancement via unsharp mask."""
    percent = float(p.get("percent", 120))
    radius = float(p.get("radius", 2))
    return im.filter(ImageFilter.UnsharpMask(radius=radius, percent=percent, threshold=2))


def op_denoise(im: Image.Image, p: dict) -> Image.Image:
    strength = int(p.get("strength", 8))
    arr = _to_cv(im)
    arr = cv2.fastNlMeansDenoisingColored(arr, None, strength, strength, 7, 21)
    return _from_cv(arr)


def op_canny_edges(im: Image.Image, p: dict) -> Image.Image:
    low = int(p.get("low", 80))
    high = int(p.get("high", 180))
    arr = _to_cv(im)
    gray = cv2.cvtColor(arr, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    edges = cv2.Canny(gray, low, high)
    # Render as dark lines on white — the standard input format for
    # canny-conditioned generation models.
    result = np.full_like(gray, 255)
    result[edges > 0] = 0
    return Image.fromarray(result).convert("RGB")


def op_line_art(im: Image.Image, p: dict) -> Image.Image:
    """Pencil-style line drawing (XDoG-ish), keeps more detail than Canny."""
    arr = _to_cv(im)
    gray = cv2.cvtColor(arr, cv2.COLOR_BGR2GRAY)
    inv = 255 - gray
    blur = cv2.GaussianBlur(inv, (21, 21), 0)
    sketch = cv2.divide(gray, 255 - blur, scale=256)
    return Image.fromarray(sketch).convert("RGB")


def op_background_cleanup(im: Image.Image, p: dict) -> Image.Image:
    """Flood-fill the outer background to a clean white."""
    tolerance = int(p.get("tolerance", 24))
    arr = _to_cv(im)
    h, w = arr.shape[:2]
    mask = np.zeros((h + 2, w + 2), np.uint8)
    flood = arr.copy()
    for seed in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]:
        cv2.floodFill(
            flood, mask, seed, (255, 255, 255), (tolerance,) * 3, (tolerance,) * 3,
            cv2.FLOODFILL_FIXED_RANGE,
        )
    return _from_cv(flood)


def op_resize(im: Image.Image, p: dict) -> Image.Image:
    width = int(p.get("width", 0) or 0)
    height = int(p.get("height", 0) or 0)
    if width <= 0 and height <= 0:
        return im
    if width <= 0:
        width = max(1, round(im.width * height / im.height))
    if height <= 0:
        height = max(1, round(im.height * width / im.width))
    resample = Image.LANCZOS
    return im.resize((width, height), resample)


def op_crop(im: Image.Image, p: dict) -> Image.Image:
    x = max(0, int(p.get("x", 0)))
    y = max(0, int(p.get("y", 0)))
    w = int(p.get("width", 0) or 0)
    h = int(p.get("height", 0) or 0)
    if w <= 0 or h <= 0:
        return im
    x2 = min(im.width, x + w)
    y2 = min(im.height, y + h)
    if x >= x2 or y >= y2:
        return im
    return im.crop((x, y, x2, y2))


# --- registry ----------------------------------------------------------------

OP_REGISTRY: dict[str, dict[str, Any]] = {
    "grayscale": {
        "label": "Grayscale",
        "description": "Convert the sketch to black & white.",
        "params": {},
        "apply": op_grayscale,
    },
    "autocontrast": {
        "label": "Auto contrast",
        "description": "Stretch contrast to use the full tonal range.",
        "params": {"cutoff": {"type": "number", "min": 0, "max": 10, "default": 1}},
        "apply": op_autocontrast,
    },
    "brightness": {
        "label": "Brightness",
        "description": "Lighten or darken the sketch.",
        "params": {"factor": {"type": "number", "min": 0.2, "max": 3, "default": 1.0}},
        "apply": op_brightness,
    },
    "contrast": {
        "label": "Contrast",
        "description": "Increase or decrease contrast.",
        "params": {"factor": {"type": "number", "min": 0.2, "max": 3, "default": 1.0}},
        "apply": op_contrast,
    },
    "line_enhance": {
        "label": "Line enhancement",
        "description": "Sharpen sketch lines with an unsharp mask.",
        "params": {
            "percent": {"type": "number", "min": 0, "max": 500, "default": 120},
            "radius": {"type": "number", "min": 0.5, "max": 8, "default": 2},
        },
        "apply": op_sharpness,
    },
    "denoise": {
        "label": "Noise reduction",
        "description": "Remove paper grain and scanner noise.",
        "params": {"strength": {"type": "integer", "min": 1, "max": 30, "default": 8}},
        "apply": op_denoise,
    },
    "canny_edges": {
        "label": "Edge detection (Canny)",
        "description": "Reduce the sketch to clean edge lines on white.",
        "params": {
            "low": {"type": "integer", "min": 0, "max": 500, "default": 80},
            "high": {"type": "integer", "min": 0, "max": 500, "default": 180},
        },
        "apply": op_canny_edges,
    },
    "line_art": {
        "label": "Line art",
        "description": "Pencil-style line drawing that keeps interior detail.",
        "params": {},
        "apply": op_line_art,
    },
    "background_cleanup": {
        "label": "Clean background",
        "description": "Flood the surrounding paper colour to a clean white.",
        "params": {"tolerance": {"type": "integer", "min": 0, "max": 120, "default": 24}},
        "apply": op_background_cleanup,
    },
    "resize": {
        "label": "Resize",
        "description": "Scale the sketch (keeps aspect ratio).",
        "params": {
            "width": {"type": "integer", "min": 16, "max": 4096, "default": None},
            "height": {"type": "integer", "min": 16, "max": 4096, "default": None},
        },
        "apply": op_resize,
    },
    "crop": {
        "label": "Crop",
        "description": "Crop a region of the sketch.",
        "params": {
            "x": {"type": "integer", "min": 0, "max": 8192, "default": 0},
            "y": {"type": "integer", "min": 0, "max": 8192, "default": 0},
            "width": {"type": "integer", "min": 1, "max": 8192, "default": None},
            "height": {"type": "integer", "min": 1, "max": 8192, "default": None},
        },
        "apply": op_crop,
    },
}


def apply_ops(im: Image.Image, ops: list[dict]) -> Image.Image:
    """Apply an ordered list of {op, params} to a PIL image."""
    for step in ops:
        name = (step or {}).get("op", "")
        entry = OP_REGISTRY.get(name)
        if entry is None:
            continue
        params = (step or {}).get("params") or {}
        # Apply parameter defaults and bounds
        clean: dict[str, Any] = {}
        for pname, meta in entry["params"].items():
            value = params.get(pname, meta.get("default"))
            if value is None:
                continue
            try:
                value = float(value)
                value = int(value) if meta["type"] == "integer" else value
            except (TypeError, ValueError):
                continue
            value = max(meta.get("min", value), min(value, meta.get("max", value)))
            clean[pname] = value
        try:
            im = entry["apply"](im, clean)
        except Exception:
            # A failing single op must not corrupt the whole pipeline
            continue
    return im


def list_ops() -> list[dict]:
    return [
        {
            "op": name,
            "label": entry["label"],
            "description": entry["description"],
            "params": entry["params"],
        }
        for name, entry in OP_REGISTRY.items()
    ]
