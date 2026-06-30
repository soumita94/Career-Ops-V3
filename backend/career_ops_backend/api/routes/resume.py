"""Resume upload routes."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from career_ops_backend.api.dependencies.database import get_db
from career_ops_backend.schemas.resume import ResumeResponse, ResumeUploadResponse
from career_ops_backend.services.resume_service import ResumeService
from career_ops_backend.storage.resume_storage import get_storage_service


router = APIRouter(prefix="/api/resume", tags=["Resume"])


@router.post("/upload", response_model=ResumeUploadResponse)
async def upload_resume(
    profile_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    service = ResumeService(db, get_storage_service())
    resume = await service.upload_resume(profile_id, file)
    return {"success": True, "resume_url": resume.public_url}


@router.get("/{profile_id}", response_model=ResumeResponse)
def get_resume(profile_id: int, db: Session = Depends(get_db)):
    service = ResumeService(db, get_storage_service())
    resume = service.get_resume(profile_id)
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    return {
        "profile_id": resume.profile_id,
        "resume_url": resume.public_url,
        "uploaded_at": resume.uploaded_at,
    }


@router.delete("/{profile_id}")
def delete_resume(profile_id: int, db: Session = Depends(get_db)):
    service = ResumeService(db, get_storage_service())
    deleted = service.delete_resume(profile_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    return {"success": True}

