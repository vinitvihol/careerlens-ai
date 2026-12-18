import uuid

from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limit
from app.db.session import get_db
from app.models.user import User
from app.schemas.resume import (
    ResumeAnalysisResponse,
    ResumeDetailResponse,
    ResumeListResponse,
)
from app.services.resume_service import (
    delete_resume,
    get_resume_analysis,
    get_resume_detail,
    list_user_resumes,
    upload_and_analyze_resume,
)

router = APIRouter(prefix="/resumes", tags=["Resumes"])


@router.post(
    "/upload",
    response_model=ResumeDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and analyze a PDF resume",
    dependencies=[Depends(rate_limit("resume_upload", "RATE_LIMIT_UPLOAD_PER_MINUTE"))],
)
async def upload_resume(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ResumeDetailResponse:
    """Upload a PDF resume, extract text, and persist structured career analysis."""
    return await upload_and_analyze_resume(
        db=db,
        current_user=current_user,
        file=file,
        settings=settings,
    )


@router.get(
    "",
    response_model=ResumeListResponse,
    status_code=status.HTTP_200_OK,
    summary="List authenticated user's resumes",
)
def list_resumes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ResumeListResponse:
    """Return all resumes belonging to the authenticated user."""
    return list_user_resumes(db=db, current_user=current_user)


@router.get(
    "/{resume_id}",
    response_model=ResumeDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get resume details",
)
def get_resume(
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ResumeDetailResponse:
    """Return resume metadata, extracted text, and structured analysis for the owner."""
    return get_resume_detail(db=db, current_user=current_user, resume_id=resume_id)


@router.get(
    "/{resume_id}/analysis",
    response_model=ResumeAnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="Get structured resume analysis",
)
def read_resume_analysis(
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ResumeAnalysisResponse:
    """Return structured analysis for a resume owned by the authenticated user."""
    return get_resume_analysis(db=db, current_user=current_user, resume_id=resume_id)


@router.delete(
    "/{resume_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a resume",
)
def remove_resume(
    resume_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> None:
    """Delete an owned resume and its stored PDF file."""
    delete_resume(
        db=db,
        current_user=current_user,
        resume_id=resume_id,
        settings=settings,
    )
