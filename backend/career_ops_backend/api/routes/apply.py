"""Auto-apply routes."""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from career_ops_backend.api.dependencies.database import get_db
from career_ops_backend.schemas.apply import (
    ApplyDetailsResponse,
    ApplyHistoryItem,
    ApplyStartRequest,
    ApplyStartResponse,
    ApplyStatusResponse,
)
from career_ops_backend.services.apply_service import ApplyService


router = APIRouter(prefix="/api/apply", tags=["Auto Apply"])


@router.post("/start", response_model=ApplyStartResponse)
def start_apply(
    payload: ApplyStartRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    return ApplyService(db).start_application(
        profile_id=payload.profile_id,
        job_id=payload.job_id,
        background_tasks=background_tasks,
    )


@router.get("/status/{application_id}", response_model=ApplyStatusResponse)
def get_apply_status(application_id: str, db: Session = Depends(get_db)):
    task = ApplyService(db).get_status(application_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    return task


@router.get("/history/{profile_id}", response_model=list[ApplyHistoryItem])
def get_apply_history(profile_id: int, db: Session = Depends(get_db)):
    return ApplyService(db).list_profile_applications(profile_id)


@router.get("/details/{application_id}", response_model=ApplyDetailsResponse)
def get_apply_details(application_id: str, db: Session = Depends(get_db)):
    details = ApplyService(db).get_application_details(application_id)
    if not details:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    return details
