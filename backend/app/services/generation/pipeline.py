"""Generation pipeline: orchestrates a single generation end to end.

Flow: load Generation row -> build provider request -> call adapter (with
live status notes) -> store output images -> update the row.

Runs as an asyncio task with its own DB session. Errors are classified and
persisted; a crash or server restart is reconciled at startup (any
'pending'/'processing' generation becomes failed/interrupted).
"""
from __future__ import annotations

import asyncio
import traceback

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, ProviderError, ValidationError
from app.core.logging import get_logger
from app.core.utils import utcnow
from app.database.db import SessionLocal
from app.models import ActivityLog, Generation
from app.services.ai_providers.base import GenerationRequest, StatusCallback
from app.services.ai_providers.registry import get_provider
from app.services.generation.prompt_builder import build_negative, build_prompt
from app.services.storage import file_storage

log = get_logger("pipeline")

# In-memory progress notes (same process as the poll endpoint).
_progress_notes: dict[str, str] = {}

# Providers whose stored cost is a documented fixed price rather than an
# approximation.
_EXACT_COST_PROVIDERS = {"replicate", "stability"}


def get_progress_note(generation_id: str) -> str:
    return _progress_notes.get(generation_id, "")


def _set_note(generation_id: str, note: str) -> None:
    if len(_progress_notes) > 500:
        _progress_notes.clear()
    _progress_notes[generation_id] = note


def build_provider_request(gen: Generation, sketch_bytes: bytes, sketch_mime: str,
                           material_prompt: str = "") -> GenerationRequest:
    settings_data = dict(gen.settings or {})
    prompt = gen.prompt or build_prompt(settings_data, material_prompt)
    return GenerationRequest(
        prompt=prompt,
        negative_prompt=gen.negative_prompt or build_negative(settings_data),
        model=gen.model,
        sketch_bytes=sketch_bytes,
        sketch_mime=sketch_mime,
        width=int(settings_data.get("width", 1024)),
        height=int(settings_data.get("height", 1024)),
        num_outputs=int(settings_data.get("num_outputs", 1)),
        quality=settings_data.get("quality", "standard"),
        seed=settings_data.get("seed"),
        strength=settings_data.get("strength"),
        extra=settings_data.get("extra") or {},
    )


def _fail(db: Session, gen: Generation, message: str, code: str) -> None:
    gen.status = "failed"
    gen.error = message
    gen.error_code = code
    gen.completed_at = utcnow()
    if gen.started_at:
        gen.duration_ms = int((gen.completed_at - gen.started_at).total_seconds() * 1000)
    db.add(ActivityLog(type="generation_failed", message=f"Generation {gen.id} failed: {message}",
                       meta={"generation_id": gen.id, "code": code}))
    db.commit()


async def run_generation(generation_id: str) -> None:
    """Execute a generation. Fire-and-forget task; all errors are persisted."""
    settings = get_settings()
    db: Session = SessionLocal()
    try:
        gen = db.get(Generation, generation_id)
        if gen is None:
            log.error("Generation %s not found", generation_id)
            return
        if gen.status not in ("pending",):
            return

        gen.status = "processing"
        gen.started_at = utcnow()
        db.commit()
        _set_note(generation_id, "Preparing request")

        sketch = None
        if gen.sketch_image_id:
            from app.models import Image as ImageModel

            sketch = db.get(ImageModel, gen.sketch_image_id)
        if sketch is None:
            _fail(db, gen, "The sketch image for this generation is missing.", "missing_sketch")
            return
        try:
            sketch_bytes = file_storage.read_image_bytes(sketch)
        except AppError as exc:
            _fail(db, gen, exc.message, "sketch_unreadable")
            return

        # Material prompt description (if the settings reference one)
        material_prompt = ""
        material_name = (gen.settings or {}).get("material_name")
        if material_name:
            from sqlalchemy import select

            from app.models import Material

            material = db.scalar(select(Material).where(Material.name == material_name))
            if material and material.prompt_description:
                material_prompt = material.prompt_description

        try:
            provider = get_provider(gen.provider, settings)
        except AppError as exc:
            _fail(db, gen, exc.message, "unknown_provider")
            return

        api_key = None
        if provider.requires_api_key:
            from app.services.secrets import get_api_key

            api_key = get_api_key(db, provider.id)
            if not api_key:
                _fail(
                    db, gen,
                    f"No API key configured for {provider.name}. Add one on the AI Providers page.",
                    "missing_api_key",
                )
                return

        request = build_provider_request(gen, sketch_bytes, sketch.mime_type, material_prompt)
        try:
            provider.validate_request(request)
        except ValidationError as exc:
            _fail(db, gen, exc.message, "unsupported_setting")
            return

        async def on_status(note: str) -> None:
            _set_note(generation_id, note)

        _set_note(generation_id, "Contacting provider")
        try:
            result = await provider.generate(
                api_key or "",
                request,
                timeout_seconds=settings.provider_timeout_seconds,
                connect_seconds=settings.provider_connect_timeout_seconds,
                on_status=on_status,
            )
        except AppError as exc:
            _fail(db, gen, exc.message, exc.error_code)
            return
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            log.error("Provider %s crashed: %s\n%s", provider.id, exc, traceback.format_exc())
            _fail(db, gen, f"Unexpected provider error: {exc}", "provider_crash")
            return

        if on_status is not None:
            await on_status("Saving result")
        try:
            for index, image in enumerate(result.images):
                file_storage.save_image_bytes(
                    db,
                    data=image.data,
                    kind="generated",
                    original_filename=f"{gen.name or 'render'}_{index + 1}.png",
                    project_id=gen.project_id,
                    generation_id=gen.id,
                    meta={"provider": gen.provider, "model": gen.model},
                    mime_type=image.mime,
                )
        except AppError as exc:
            _fail(db, gen, f"Generated image could not be stored: {exc.message}", "storage_error")
            return

        gen.status = "succeeded"
        gen.provider_job_id = result.provider_job_id
        gen.cost_estimate = result.cost_estimate
        if result.cost_estimate is None:
            gen.cost_estimate = provider.estimate_cost(request)
        gen.cost_is_estimate = provider.id not in _EXACT_COST_PROVIDERS
        gen.completed_at = utcnow()
        if gen.started_at:
            gen.duration_ms = int((gen.completed_at - gen.started_at).total_seconds() * 1000)
        db.add(ActivityLog(
            type="generation_succeeded",
            message=f"Generation {gen.id} succeeded via {provider.name}",
            meta={"generation_id": gen.id, "provider": gen.provider, "model": gen.model},
        ))
        db.commit()
        _set_note(generation_id, "Done")
        log.info("Generation %s succeeded (%d image(s))", gen.id, len(result.images))

    except asyncio.CancelledError:
        # Server shutting down or task cancelled — mark as interrupted.
        try:
            gen = db.get(Generation, generation_id)
            if gen and gen.status == "processing":
                _fail(db, gen, "Generation was interrupted (application stopped).", "interrupted")
        except Exception:  # noqa: BLE001
            log.exception("Could not mark generation %s interrupted", generation_id)
        raise
    finally:
        db.close()
        _progress_notes.pop(generation_id, None)


_main_loop: asyncio.AbstractEventLoop | None = None


def set_main_loop(loop: asyncio.AbstractEventLoop) -> None:
    global _main_loop
    _main_loop = loop


def schedule_generation(generation_id: str) -> None:
    """Start the pipeline. Safe to call from sync endpoints (worker threads)."""
    if _main_loop is not None and not _main_loop.is_closed():
        asyncio.run_coroutine_threadsafe(run_generation(generation_id), _main_loop)
    else:
        # Fallback: dedicated thread with its own event loop
        import threading

        threading.Thread(
            target=lambda: asyncio.run(run_generation(generation_id)), daemon=True
        ).start()


def reconcile_interrupted(db: Session) -> int:
    """On startup: mark stale pending/processing generations as failed."""
    from sqlalchemy import select

    stale = db.scalars(
        select(Generation).where(Generation.status.in_(["pending", "processing"]))
    ).all()
    count = 0
    for gen in stale:
        gen.status = "failed"
        gen.error = "Generation was interrupted (application restarted)."
        gen.error_code = "interrupted"
        gen.completed_at = utcnow()
        count += 1
    if count:
        db.commit()
        log.warning("Marked %d interrupted generation(s) as failed", count)
    return count
