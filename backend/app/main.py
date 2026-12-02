"""ProductForge AI — FastAPI application entry point."""
from __future__ import annotations

from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

# Load project .env into os.environ so provider API keys (e.g. REPLICATE_API_TOKEN)
# declared there are resolvable via os.environ.get. Already-exported shell vars win.
load_dotenv(override=False)

import app.models  # noqa: F401  (register all models on Base.metadata)
from app.api import (
    analytics,
    generations,
    health,
    images,
    materials,
    preprocessing,
    projects,
    providers,
    settings as settings_api,
)
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import get_logger, setup_logging
from app.database.db import SessionLocal, run_migrations
from app.services.generation.pipeline import reconcile_interrupted
from app.services.materials_seed import seed_materials
from app.services.settings_service import seed_defaults

log = get_logger("app")


@asynccontextmanager
async def lifespan(_: FastAPI):
    import asyncio

    from app.services.generation.pipeline import set_main_loop

    setup_logging()
    settings = get_settings()
    settings.ensure_dirs()
    run_migrations()
    set_main_loop(asyncio.get_running_loop())
    with SessionLocal() as db:
        seed_materials(db)
        seed_defaults(db)
        reconcile_interrupted(db)
    log.info("%s v%s ready (env=%s)", settings.app_name, settings.version, settings.env)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        lifespan=lifespan,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173", "http://127.0.0.1:5173",
            "http://localhost:4173", "http://127.0.0.1:4173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    for router in (
        health.router, projects.router, images.router, preprocessing.router,
        materials.router, generations.router, providers.router,
        settings_api.router, analytics.router,
    ):
        app.include_router(router)

    # Serve stored images (uploads/processed/generated) read-only.
    settings.ensure_dirs()
    app.mount("/media", StaticFiles(directory=str(settings.data_path)), name="media")

    @app.get("/")
    def root() -> dict:
        return {
            "app": settings.app_name,
            "version": settings.version,
            "docs": "/api/docs",
        }

    return app


app = create_app()
