"""Prompt builder: composes product attributes into a rendering prompt.

This is deterministic text composition (templates + attributes) — not an AI
call. The result is always shown to and editable by the user.
"""
from __future__ import annotations

PRODUCT_CATEGORIES = {
    "furniture": "furniture piece",
    "electronics": "consumer electronics product",
    "home_appliance": "home appliance",
    "industrial_equipment": "industrial equipment",
    "consumer_product": "consumer product",
    "accessories": "personal accessory",
    "automotive_component": "automotive component",
    "other": "product",
}

CATEGORY_TEMPLATE = (
    "Professional {category} design render: transform this hand-drawn sketch into a "
    "photorealistic {category}, strictly preserving the sketch's silhouette, proportions "
    "and component layout."
)

ENHANCEMENT_PARTS = {
    "quality": "studio-grade product photography quality, sharp focus, high detail, "
               "physically accurate materials",
    "lighting": "{lighting}",
    "background": "{background}",
    "camera": "seen from a {camera_angle}",
    "style": "{style}",
}

DEFAULT_NEGATIVE = (
    "blurry, low quality, distorted proportions, extra components, missing parts, "
    "text, watermark, logo, cropped, deformed, sketch lines visible, cartoon, "
    "low-poly, unrealistic shadows"
)


def build_prompt(settings: dict, material_prompt: str = "") -> str:
    """Compose the final positive prompt from generation settings."""
    category = PRODUCT_CATEGORIES.get(settings.get("product_category", "other"), "product")
    parts: list[str] = []

    base = CATEGORY_TEMPLATE.format(category=category)
    product_name = (settings.get("product_name") or "").strip()
    if product_name:
        base += f' The product is a "{product_name}".'
    parts.append(base)

    appearance: list[str] = []
    if settings.get("material"):
        appearance.append(f"made of {settings['material']}")
    if settings.get("colour"):
        appearance.append(f"in {settings['colour']}")
    if settings.get("finish"):
        appearance.append(f"with a {settings['finish']} finish")
    if material_prompt:
        appearance.append(material_prompt)
    if appearance:
        parts.append("Appearance: " + ", ".join(appearance) + ".")

    if settings.get("style"):
        parts.append(f"Style: {settings['style']}.")
    if settings.get("lighting"):
        parts.append(f"Lighting: {settings['lighting']}.")
    if settings.get("background"):
        parts.append(f"Background: {settings['background']}.")
    if settings.get("camera_angle"):
        parts.append(f"Camera: {settings['camera_angle']}.")

    if settings.get("auto_enhance_prompt", True):
        parts.append(ENHANCEMENT_PARTS["quality"])

    user_prompt = (settings.get("prompt") or "").strip()
    if user_prompt:
        parts.append(user_prompt)

    return " ".join(parts)


def build_negative(settings: dict) -> str:
    user_negative = (settings.get("negative_prompt") or "").strip()
    default = DEFAULT_NEGATIVE
    if user_negative:
        return f"{default}, {user_negative}"
    return default
