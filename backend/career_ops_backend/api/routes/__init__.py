"""Route registration for the Career-Ops backend API."""

from fastapi import APIRouter

from career_ops_backend.api.routes import admin, apply, health, jobs, profile, resume


api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(jobs.router)
api_router.include_router(admin.router)
api_router.include_router(profile.router)
api_router.include_router(resume.router)
api_router.include_router(apply.router)
