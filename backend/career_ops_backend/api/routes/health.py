"""Health and root routes."""

from fastapi import APIRouter


router = APIRouter()


@router.get("/")
def root() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "Career-Ops Backend",
    }


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "healthy"}

