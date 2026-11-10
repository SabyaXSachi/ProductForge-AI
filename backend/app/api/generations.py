"""Generations API: create, track, list, retry, delete, and variations."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import NotFoundError, ValidationError
from app.core.utils import new_id, utcnow
from app.database.db import get_db
from app.models import ActivityLog, Generation, Image, Material
from app.api.serializers import generation_status_to_out, generation_to_out
from app.schemas.common import (
    GenerationCreate,
    GenerationOut,
    GenerationSettings,
    GenerationStatusOut,
    VariationCreate,
)
from app.services.ai_providers.base import GenerationRequest
from app.services.ai_providers.registry import get_provider
from app.services.generation.pipeline import schedule_generation
from app.services.generation.prompt_builder import build_negative, build_prompt

router = APIRouter(prefix="/api/generations", tags=["generations"])


@router.post("")
def create_generation(payload: GenerationCreate,
                      db: Session = Depends(get_db)) -> GenerationOut:
    settings = get_settings()
    sketch = db.get(Image, payload.sketch_image_id)
    if sketch is None:
        raise ValidationError("Sketch image not found. Upload a sketch first.")
    if sketch.kind not in ("sketch", "processed"):
        raise ValidationError("Select an image of kind 'sketch' or 'processed'.")

    provider = get_provider(payload.provider, settings)
    # Validates the model id; raises ValidationError for unknown models.
    model_info = provider.get_model(payload.model)

    settings_data = payload.settings.model_dump()

    # Fail fast on settings the selected provider/model does not support.
    provider.validate_request(
        GenerationRequest(
            prompt="",
            model=model_info.id,
            width=int(settings_data.get("width", 1024)),
            height=int(settings_data.get("height", 1024)),
            num_outputs=int(settings_data.get("num_outputs", 1)),
            seed=settings_data.get("seed"),
            strength=settings_data.get("strength"),
        )
    )
    material_prompt = ""
    if settings_data.get("material"):
        material = db.scalar(select(Material).where(Material.name == settings_data["material"]))
        if material and material.prompt_description:
            material_prompt = material.prompt_description
            settings_data["material_name"] = material.name

    prompt = build_prompt(settings_data, material_prompt)
    negative = build_negative(settings_data)

    gen = Generation(
        project_id=payload.project_id,
        sketch_image_id=sketch.id,
        name=payload.name or f"{settings_data.get('product_name') or 'Render'} {utcnow().strftime('%b %d, %H:%M')}",
        status="pending",
        provider=provider.id,
        model=model_info.id,
        prompt=prompt,
        negative_prompt=negative,
        settings=settings_data,
        batch_id=new_id("batch", 10),
    )
    db.add(gen)
    db.add(ActivityLog(
        type="generation_created",
        message=f"Generation queued via {provider.name} / {model_info.label}",
        meta={"generation_id": gen.id},
    ))
    db.commit()
    db.refresh(gen)
    schedule_generation(gen.id)
    return generation_to_out(db, gen)


@router.post("/variations")
def create_variations(payload: VariationCreate,
                      db: Session = Depends(get_db)) -> list[GenerationOut]:
    """Create design variations from a base generation (materials, colours,
    finishes, lighting, styles, backgrounds)."""
    settings = get_settings()
    base = db.get(Generation, payload.base_generation_id)
    if base is None:
        raise NotFoundError("Base generation not found.")
    if base.status != "succeeded":
        raise ValidationError("The base generation has not completed successfully.")

    provider_id = payload.provider or base.provider
    model_id = payload.model or base.model
    provider = get_provider(provider_id, settings)
    model_info = provider.get_model(model_id)

    allowed_fields = {"material", "colour", "finish", "lighting", "background",
                      "style", "camera_angle", "product_category", "product_name"}
    batch_id = new_id("batch", 10)
    created: list[Generation] = []

    for variation in payload.variations:
        if not isinstance(variation, dict) or not variation:
            raise ValidationError("Each variation must be a non-empty object.")
        unknown = set(variation) - allowed_fields - {"prompt"}
        if unknown:
            raise ValidationError(f"Unknown variation fields: {', '.join(sorted(unknown))}")

        settings_data = dict(base.settings or {})
        for key, value in variation.items():
            settings_data[key] = value
        settings_data.pop("seed", None)

        material_prompt = ""
        if settings_data.get("material"):
            material = db.scalar(select(Material).where(Material.name == settings_data["material"]))
            if material and material.prompt_description:
                material_prompt = material.prompt_description
                settings_data["material_name"] = material.name

        prompt = build_prompt(settings_data, material_prompt)
        gen = Generation(
            project_id=base.project_id,
            sketch_image_id=base.sketch_image_id,
            name=f"{(base.name or 'Variation')} — {', '.join(f'{k}: {v}' for k, v in list(variation.items())[:2])}"[:200],
            status="pending",
            provider=provider_id,
            model=model_info.id,
            prompt=prompt,
            negative_prompt=build_negative(settings_data),
            settings=settings_data,
            batch_id=batch_id,
            parent_generation_id=base.id,
        )
        db.add(gen)
        created.append(gen)

    db.commit()
    for gen in created:
        db.refresh(gen)
        schedule_generation(gen.id)
    return [generation_to_out(db, gen) for gen in created]


@router.post("/regenerate/{generation_id}")
def regenerate(generation_id: str, db: Session = Depends(get_db)) -> GenerationOut:
    """Re-run a previous generation with identical settings (new result)."""
    base = db.get(Generation, generation_id)
    if base is None:
        raise NotFoundError("Generation not found.")
    sketch = db.get(Image, base.sketch_image_id) if base.sketch_image_id else None
    if sketch is None:
        raise ValidationError("The original sketch is no longer available.")

    gen = Generation(
        project_id=base.project_id,
        sketch_image_id=base.sketch_image_id,
        name=base.name,
        status="pending",
        provider=base.provider,
        model=base.model,
        prompt=base.prompt,
        negative_prompt=base.negative_prompt,
        settings=dict(base.settings or {}),
        batch_id=new_id("batch", 10),
        parent_generation_id=base.id,
        attempt=base.attempt + 1,
    )
    db.add(gen)
    db.commit()
    db.refresh(gen)
    schedule_generation(gen.id)
    return generation_to_out(db, gen)


@router.get("")
def list_generations(
    project_id: str = "",
    status: str = "",
    provider: str = "",
    batch_id: str = "",
    search: str = "",
    limit: int = Query(default=50, le=200),
    offset: int = 0,
    db: Session = Depends(get_db),
) -> dict:
    stmt = select(Generation).order_by(Generation.created_at.desc())
    count_stmt = select(func.count(Generation.id))
    if project_id:
        stmt = stmt.where(Generation.project_id == project_id)
        count_stmt = count_stmt.where(Generation.project_id == project_id)
    if status:
        stmt = stmt.where(Generation.status == status)
        count_stmt = count_stmt.where(Generation.status == status)
    if provider:
        stmt = stmt.where(Generation.provider == provider)
        count_stmt = count_stmt.where(Generation.provider == provider)
    if batch_id:
        stmt = stmt.where(Generation.batch_id == batch_id)
        count_stmt = count_stmt.where(Generation.batch_id == batch_id)
    if search:
        like = f"%{search}%"
        stmt = stmt.where(Generation.name.ilike(like) | Generation.prompt.ilike(like))
        count_stmt = count_stmt.where(Generation.name.ilike(like) | Generation.prompt.ilike(like))
    total = db.scalar(count_stmt) or 0
    rows = db.scalars(stmt.offset(offset).limit(limit)).all()
    return {
        "total": int(total),
        "items": [generation_to_out(db, g) for g in rows],
    }


@router.get("/{generation_id}")
def get_generation(generation_id: str, db: Session = Depends(get_db)) -> GenerationOut:
    gen = db.get(Generation, generation_id)
    if gen is None:
        raise NotFoundError("Generation not found.")
    return generation_to_out(db, gen)


@router.get("/{generation_id}/status")
def get_generation_status(generation_id: str,
                          db: Session = Depends(get_db)) -> GenerationStatusOut:
    gen = db.get(Generation, generation_id)
    if gen is None:
        raise NotFoundError("Generation not found.")
    return generation_status_to_out(gen)


@router.delete("/{generation_id}")
def delete_generation(generation_id: str, db: Session = Depends(get_db)) -> dict:
    gen = db.get(Generation, generation_id)
    if gen is None:
        raise NotFoundError("Generation not found.")
    # Delete generated output files owned by this generation
    outputs = db.scalars(select(Image).where(Image.generation_id == gen.id)).all()
    for image in outputs:
        file_storage_delete(image)
    db.delete(gen)  # outputs cascade via FK ondelete=CASCADE
    db.commit()
    return {"ok": True}


def file_storage_delete(image: Image) -> None:
    from app.services.storage import file_storage

    file_storage.delete_image_file(image)
