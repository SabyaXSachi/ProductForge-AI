"""ORM -> API serialization helpers."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Generation, Image
from app.schemas.common import GenerationOut, GenerationStatusOut, ImageOut
from app.services.generation.pipeline import get_progress_note
from app.services.storage import file_storage


def image_to_out(image: Image) -> ImageOut:
    return ImageOut(
        id=image.id,
        kind=image.kind,
        project_id=image.project_id,
        generation_id=image.generation_id,
        original_filename=image.original_filename,
        mime_type=image.mime_type,
        width=image.width,
        height=image.height,
        size_bytes=image.size_bytes,
        url=file_storage.image_url(image),
        created_at=image.created_at,
    )


def generation_to_out(db: Session, gen: Generation) -> GenerationOut:
    sketch = db.get(Image, gen.sketch_image_id) if gen.sketch_image_id else None
    return GenerationOut(
        id=gen.id,
        project_id=gen.project_id,
        sketch_image_id=gen.sketch_image_id,
        name=gen.name or "",
        status=gen.status,
        provider=gen.provider,
        model=gen.model,
        prompt=gen.prompt or "",
        negative_prompt=gen.negative_prompt or "",
        settings=gen.settings or {},
        provider_job_id=gen.provider_job_id,
        batch_id=gen.batch_id,
        attempt=gen.attempt,
        error=gen.error,
        error_code=gen.error_code,
        cost_estimate=gen.cost_estimate,
        currency=gen.currency,
        cost_is_estimate=gen.cost_is_estimate,
        duration_ms=gen.duration_ms,
        created_at=gen.created_at,
        started_at=gen.started_at,
        completed_at=gen.completed_at,
        sketch=image_to_out(sketch) if sketch else None,
        outputs=[image_to_out(im) for im in gen.outputs],
    )


def generation_status_to_out(gen: Generation) -> GenerationStatusOut:
    return GenerationStatusOut(
        id=gen.id,
        status=gen.status,
        error=gen.error,
        error_code=gen.error_code,
        provider_job_id=gen.provider_job_id,
        duration_ms=gen.duration_ms,
        progress_note=get_progress_note(gen.id),
    )
