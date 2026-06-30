"""FastAPI entry point for the Career-Ops backend."""

import asyncio
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from career_ops_backend.api.routes import api_router
from career_ops_backend.config import settings
from career_ops_backend.database.init_db import init_db
from career_ops_backend.core.posted_time_refresher import run_posted_time_refresher_loop


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
    )

    # ── CORS ──────────────────────────────────────────────────────────────
    allowed_origins = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
    ]
    if settings.frontend_origin:
        allowed_origins.append(settings.frontend_origin)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # ─────────────────────────────────────────────────────────────────────

    app.include_router(api_router)

    local_resume_dir = Path(__file__).resolve().parent / "career_ops_backend" / "storage" / "resumes"
    local_resume_dir.mkdir(parents=True, exist_ok=True)
    app.mount(
        "/storage/resumes",
        StaticFiles(directory=str(local_resume_dir)),
        name="resume-storage",
    )

    @app.on_event("startup")
    async def on_startup() -> None:
        init_db()
        # Fire-and-forget hourly background task
        asyncio.create_task(run_posted_time_refresher_loop())

    return app


app = create_app()