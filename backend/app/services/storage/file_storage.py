"""File storage service: save image files under the data directory and
create/resolve Image records. Image binaries are never stored in SQLite."""
from __future__ import annotations

import mimetypes
import re
from io import BytesIO
from pathlib import Path

from PIL import Image as PILImage
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ValidationError
from app.core.logging import get_logger
from app.core.utils import new_id
from app.models import Image

log = get_logger("storage")

MAX_DIMENSION = 8192

_EXT_BY_MIME = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


def _safe_stem(name: str) -> str:
    stem = Path(name or "image").stem
    stem = re.sub(r"[^A-Za-z0-9_\-]+", "_", stem).strip("_") or "image"
    return stem[:80]


def sniff_mime(data: bytes) -> str | None:
    """Detect actual image type from magic bytes (never trust the client)."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def probe_dimensions(data: bytes) -> tuple[int, int]:
    try:
        with PILImage.open(BytesIO(data)) as im:
            return im.width, im.height
    except Exception:
        return 0, 0


def save_image_bytes(
    db: Session,
    *,
    data: bytes,
    kind: str,
    original_filename: str = "",
    project_id: str | None = None,
    generation_id: str | None = None,
    source_image_id: str | None = None,
    meta: dict | None = None,
    mime_type: str | None = None,
) -> Image:
    """Validate, persist to disk and register an image. Returns the Image row."""
    settings = get_settings()

    mime = sniff_mime(data)
    if mime is None:
        raise ValidationError("Unsupported image format. Use JPG, PNG or WebP.")
    if mime_type and mime_type not in settings.allowed_upload_types:
        raise ValidationError(f"Image type {mime_type} is not allowed.")

    ext = _EXT_BY_MIME.get(mime, ".png")
    width, height = probe_dimensions(data)
    if width == 0 or height == 0:
        raise ValidationError("File is not a readable image.")
    if width > MAX_DIMENSION or height > MAX_DIMENSION:
        raise ValidationError(
            f"Image is too large ({width}x{height}). Maximum dimension is {MAX_DIMENSION}px."
        )

    subdir_by_kind = {"sketch": settings.uploads_dir, "processed": settings.processed_dir,
                      "generated": settings.generated_dir, "reference": settings.uploads_dir}
    directory = subdir_by_kind.get(kind, settings.uploads_dir)

    stem = _safe_stem(original_filename or kind)
    filename = f"{new_id('', 10)}_{stem}{ext}"
    rel_path = Path(directory.name) / filename  # e.g. uploads/ab12cd_my_sketch.png
    abs_path = directory / filename
    abs_path.write_bytes(data)

    image = Image(
        kind=kind,
        project_id=project_id,
        generation_id=generation_id,
        source_image_id=source_image_id,
        original_filename=original_filename or filename,
        stored_path=rel_path.as_posix(),
        mime_type=mime,
        width=width,
        height=height,
        size_bytes=len(data),
        meta=meta or {},
    )
    db.add(image)
    db.commit()
    db.refresh(image)
    log.info("Saved %s image %s (%dx%d, %d bytes)", kind, image.id, width, height, len(data))
    return image


def absolute_path(image: Image) -> Path:
    return get_settings().data_path / image.stored_path


def read_image_bytes(image: Image) -> bytes:
    path = absolute_path(image)
    if not path.exists():
        raise ValidationError("Image file is missing on disk.")
    return path.read_bytes()


def image_url(image: Image) -> str:
    return f"/media/{image.stored_path}"


def delete_image_file(image: Image) -> None:
    try:
        path = absolute_path(image)
        if path.exists():
            path.unlink()
    except OSError as exc:  # non-fatal
        log.warning("Could not delete file for image %s: %s", image.id, exc)
