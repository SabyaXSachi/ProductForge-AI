"""Images API: upload, list, fetch file bytes, delete."""
from __future__ import annotations

import mimetypes

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import NotFoundError, ValidationError
from app.database.db import get_db
from app.models import Image
from app.schemas.common import ImageOut
from app.api.serializers import image_to_out
from app.services.storage import file_storage

router = APIRouter(prefix="/api/images", tags=["images"])

MAX_UPLOAD = get_settings().max_upload_mb * 1024 * 1024


@router.post("/upload")
async def upload_image(
    file: UploadFile = File(...),
    kind: str = Form("sketch"),
    project_id: str | None = Form(None),
    db: Session = Depends(get_db),
) -> ImageOut:
    if kind not in ("sketch", "processed", "reference"):
        raise ValidationError("Image kind must be sketch, processed or reference.")
    data = await file.read()
    if len(data) == 0:
        raise ValidationError("The uploaded file is empty.")
    if len(data) > MAX_UPLOAD:
        raise ValidationError(f"File exceeds the {get_settings().max_upload_mb} MB limit.")
    image = file_storage.save_image_bytes(
        db,
        data=data,
        kind=kind,
        original_filename=file.filename or "",
        project_id=project_id or None,
        mime_type=file.content_type,
    )
    return image_to_out(image)


@router.get("")
def list_images(
    kind: str = "", project_id: str = "", limit: int = 100,
    db: Session = Depends(get_db),
) -> list[ImageOut]:
    stmt = select(Image).order_by(Image.created_at.desc()).limit(min(limit, 500))
    if kind:
        stmt = stmt.where(Image.kind == kind)
    if project_id:
        stmt = stmt.where(Image.project_id == project_id)
    return [image_to_out(i) for i in db.scalars(stmt).all()]


@router.get("/{image_id}")
def get_image(image_id: str, db: Session = Depends(get_db)) -> ImageOut:
    image = db.get(Image, image_id)
    if image is None:
        raise NotFoundError("Image not found.")
    return image_to_out(image)


@router.get("/{image_id}/file")
def get_image_file(image_id: str, db: Session = Depends(get_db)) -> FileResponse:
    image = db.get(Image, image_id)
    if image is None:
        raise HTTPException(status_code=404, detail="Image not found.")
    path = file_storage.absolute_path(image)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Image file missing on disk.")
    media_type = image.mime_type or (mimetypes.guess_type(str(path))[0] or "application/octet-stream")
    return FileResponse(path, media_type=media_type, filename=image.original_filename or path.name)


@router.delete("/{image_id}")
def delete_image(image_id: str, db: Session = Depends(get_db)) -> dict:
    image = db.get(Image, image_id)
    if image is None:
        raise NotFoundError("Image not found.")
    file_storage.delete_image_file(image)
    db.delete(image)
    db.commit()
    return {"ok": True}
