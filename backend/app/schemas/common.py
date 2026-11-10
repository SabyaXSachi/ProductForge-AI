"""Shared API schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict = Field(default_factory=dict)


class ImageOut(BaseModel):
    id: str
    kind: str
    project_id: Optional[str] = None
    generation_id: Optional[str] = None
    original_filename: str = ""
    mime_type: str = ""
    width: int = 0
    height: int = 0
    size_bytes: int = 0
    url: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProjectOut(BaseModel):
    id: str
    name: str
    description: str
    category: str
    created_at: datetime
    updated_at: datetime
    sketch_count: int = 0
    render_count: int = 0

    model_config = ConfigDict(from_attributes=True)


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    category: str = "other"


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = None
    category: Optional[str] = None


class ProjectDetail(ProjectOut):
    sketches: list[ImageOut] = Field(default_factory=list)
    renders: list[ImageOut] = Field(default_factory=list)


class MaterialOut(BaseModel):
    id: str
    name: str
    category: str
    description: str
    colour: str
    finish: str
    prompt_description: str
    reference_image_id: Optional[str] = None
    is_custom: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MaterialCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: str = "general"
    description: str = ""
    colour: str = ""
    finish: str = ""
    prompt_description: str = ""
    reference_image_id: Optional[str] = None


class MaterialUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    category: Optional[str] = None
    description: Optional[str] = None
    colour: Optional[str] = None
    finish: Optional[str] = None
    prompt_description: Optional[str] = None
    reference_image_id: Optional[str] = None


class GenerationOut(BaseModel):
    id: str
    project_id: Optional[str] = None
    sketch_image_id: Optional[str] = None
    name: str = ""
    status: str
    provider: str
    model: str
    prompt: str = ""
    negative_prompt: str = ""
    settings: dict = Field(default_factory=dict)
    provider_job_id: Optional[str] = None
    batch_id: Optional[str] = None
    attempt: int = 1
    error: Optional[str] = None
    error_code: Optional[str] = None
    cost_estimate: Optional[float] = None
    currency: str = "USD"
    cost_is_estimate: bool = True
    duration_ms: Optional[int] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    sketch: Optional[ImageOut] = None
    outputs: list[ImageOut] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class GenerationStatusOut(BaseModel):
    id: str
    status: str
    error: Optional[str] = None
    error_code: Optional[str] = None
    provider_job_id: Optional[str] = None
    duration_ms: Optional[int] = None
    progress_note: str = ""

    model_config = ConfigDict(from_attributes=True)


class GenerationSettings(BaseModel):
    """All user-facing generation settings. Only supported fields are sent
    to the provider by the adapter."""

    product_category: str = "consumer_product"
    product_name: str = ""
    material: str = ""
    colour: str = ""
    finish: str = ""
    lighting: str = "neutral studio lighting"
    background: str = "clean light grey studio background"
    camera_angle: str = "three-quarter view"
    style: str = "photorealistic product render"

    prompt: str = ""
    negative_prompt: str = ""
    auto_enhance_prompt: bool = True

    aspect_ratio: str = "1:1"
    width: int = 1024
    height: int = 1024
    num_outputs: int = Field(default=1, ge=1, le=4)
    quality: str = "standard"  # draft | standard | high
    seed: Optional[int] = None
    strength: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    extra: dict = Field(default_factory=dict)


class GenerationCreate(BaseModel):
    project_id: Optional[str] = None
    sketch_image_id: str
    name: str = ""
    provider: str
    model: str
    settings: GenerationSettings = Field(default_factory=GenerationSettings)


class VariationCreate(BaseModel):
    """Create design variations from a base generation."""

    base_generation_id: str
    variations: list[dict] = Field(min_length=1, max_length=12)
    provider: Optional[str] = None
    model: Optional[str] = None


class ActivityOut(BaseModel):
    id: int
    type: str
    message: str
    meta: dict = Field(default_factory=dict)
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
