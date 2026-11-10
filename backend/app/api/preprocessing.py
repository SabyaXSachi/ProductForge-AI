"""Preprocessing API: discoverable op list, preview (no save), apply (saves)."""
from __future__ import annotations

import base64
import io

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from PIL import Image as PILImage
from sqlalchemy.orm import Session

from app.database.db import get_db
from app.core.errors import NotFoundError, ValidationError
from app.models import Image
from app.api.serializers import image_to_out
from app.schemas.common import ImageOut
from app.services.preprocessing.image_ops import apply_ops, list_ops
from app.services.storage import file_storage

router = APIRouter(prefix="/api/preprocessing", tags=["preprocessing"])


class OpsRequest(BaseModel):
    image_id: str
    ops: list[dict] = Field(default_factory=list, max_length=20)


class ApplyRequest(OpsRequest):
    project_id: str | None = None
    name: str = ""


@router.get("/ops")
def get_ops() -> list[dict]:
    return list_ops()


def _load_pil(db: Session, image_id: str) -> tuple[Image, PILImage.Image]:
    image = db.get(Image, image_id)
    if image is None:
        raise NotFoundError("Image not found.")
    data = file_storage.read_image_bytes(image)
    try:
        return image, PILImage.open(io.BytesIO(data)).convert("RGB")
    except Exception as exc:  # noqa: BLE001
        raise ValidationError(f"Could not read image: {exc}") from exc


@router.post("/preview")
def preview(payload: OpsRequest, db: Session = Depends(get_db)) -> dict:
    """Apply ops and return a PNG data URL without saving anything."""
    _, pil = _load_pil(db, payload.image_id)
    pil.thumbnail((1600, 1600))
    result = apply_ops(pil, payload.ops)
    buf = io.BytesIO()
    result.save(buf, format="PNG")
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return {
        "data_url": f"data:image/png;base64,{encoded}",
        "width": result.width,
        "height": result.height,
    }


@router.post("/apply")
def apply(payload: ApplyRequest, db: Session = Depends(get_db)) -> ImageOut:
    """Apply ops and store the result as a new processed image."""
    source, pil = _load_pil(db, payload.image_id)
    result = apply_ops(pil, payload.ops)
    buf = io.BytesIO()
    result.save(buf, format="PNG")
    image = file_storage.save_image_bytes(
        db,
        data=buf.getvalue(),
        kind="processed",
        original_filename=payload.name or f"{source.original_filename}_processed.png",
        project_id=payload.project_id or source.project_id,
        source_image_id=source.id,
        meta={"ops": payload.ops, "source_image_id": source.id},
    )
    return image_to_out(image)
