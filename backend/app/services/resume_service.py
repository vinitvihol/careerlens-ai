import logging
from pathlib import Path
import re
import uuid

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.resume import Resume
from app.models.user import User
from app.schemas.resume import (
    ResumeAnalysisData,
    ResumeAnalysisResponse,
    ResumeDetailResponse,
    ResumeListResponse,
    ResumeSummaryResponse,
)
from app.services.pdf_extractor import (
    InvalidPDFError,
    ScannedPDFUnsupportedError,
    extract_text_from_pdf,
    validate_pdf_bytes,
)
from app.services.resume_analyzer import analyze_resume_text

logger = logging.getLogger(__name__)

_CHUNK_SIZE = 64 * 1024  # 64 KB
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._ -]+")


def sanitize_original_filename(filename: str | None) -> str:
    """Return a safe display filename stripped of any path components."""
    if not filename:
        return "resume.pdf"
    base = Path(filename.replace("\\", "/")).name.strip()
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip(". ")
    if not cleaned:
        return "resume.pdf"
    return cleaned[:255]


def _resolve_upload_root(settings: Settings) -> Path:
    return Path(settings.RESUME_UPLOAD_DIR).resolve()


def _resolve_safe_storage_path(upload_root: Path, relative_path: str) -> Path:
    """Resolve a storage path and verify it stays strictly inside upload_root."""
    candidate = (upload_root / relative_path).resolve()
    if not candidate.is_relative_to(upload_root):
        raise ValueError("Unsafe storage path detected.")
    return candidate


def _delete_file_quietly(
    path: Path | None,
    upload_root: Path | None = None,
) -> None:
    if path is None:
        return
    try:
        path.unlink(missing_ok=True)
        if (
            upload_root is not None
            and path.parent != upload_root
            and path.parent.is_relative_to(upload_root)
        ):
            try:
                path.parent.rmdir()
            except OSError:
                # Non-empty or already removed directory is safe to leave intact.
                pass
    except OSError as exc:
        logger.warning("Failed to remove resume file: %s", type(exc).__name__)


async def _read_upload_with_limit(file: UploadFile, max_bytes: int) -> bytes:
    """Read uploaded bytes in chunks while enforcing a hard size limit."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(_CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"File exceeds maximum allowed size of {max_bytes} bytes.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


async def upload_and_analyze_resume(
    db: Session,
    current_user: User,
    file: UploadFile,
    settings: Settings,
) -> ResumeDetailResponse:
    """Validate, store, extract text from, and analyze an uploaded PDF resume."""
    content = await _read_upload_with_limit(file, settings.MAX_RESUME_FILE_SIZE_BYTES)
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    try:
        validate_pdf_bytes(content)
    except InvalidPDFError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    resume_id = uuid.uuid4()
    upload_root = _resolve_upload_root(settings)
    relative_path = f"{current_user.id}/{resume_id}.pdf"
    storage_path = _resolve_safe_storage_path(upload_root, relative_path)
    original_filename = sanitize_original_filename(file.filename)

    # Validate & extract before persisting permanent disk/DB state so corrupted PDFs
    # are rejected cleanly without leaving orphaned files.
    extracted_text: str | None = None
    page_count: int | None = None
    structured_analysis: dict | None = None
    processing_status = "processing"
    error_message: str | None = None

    try:
        extracted_text, page_count = extract_text_from_pdf(
            content,
            max_pages=settings.MAX_RESUME_PDF_PAGES,
        )
        analysis = analyze_resume_text(extracted_text)
        structured_analysis = analysis.model_dump()
        processing_status = "completed"
    except InvalidPDFError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except ScannedPDFUnsupportedError as exc:
        processing_status = "failed"
        error_message = str(exc)

    try:
        storage_path.parent.mkdir(parents=True, exist_ok=True)
        storage_path.write_bytes(content)
    except OSError as exc:
        logger.warning("Failed to store uploaded resume file: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to store uploaded file.",
        ) from exc

    resume = Resume(
        id=resume_id,
        user_id=current_user.id,
        original_filename=original_filename,
        file_path=relative_path,
        extracted_text=extracted_text,
        structured_analysis=structured_analysis,
        page_count=page_count,
        error_message=error_message,
        file_size_bytes=len(content),
        mime_type="application/pdf",
        processing_status=processing_status,
    )
    db.add(resume)

    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        _delete_file_quietly(storage_path, upload_root)
        logger.warning("Database error while saving resume %s: %s", resume_id, type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to save resume record.",
        ) from exc

    db.refresh(resume)
    return _to_detail_response(resume)


def list_user_resumes(db: Session, current_user: User) -> ResumeListResponse:
    """List all resumes owned by the authenticated user, newest first."""
    resumes = list(
        db.scalars(
            select(Resume)
            .where(Resume.user_id == current_user.id)
            .order_by(Resume.uploaded_at.desc(), Resume.created_at.desc())
        )
    )
    return ResumeListResponse(
        items=[ResumeSummaryResponse.model_validate(item) for item in resumes],
        total=len(resumes),
    )


def get_owned_resume(db: Session, current_user: User, resume_id: uuid.UUID) -> Resume:
    """Fetch a resume only if it belongs to current_user; otherwise raise 404."""
    resume = db.scalar(
        select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
    )
    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found.",
        )
    return resume


def get_resume_detail(
    db: Session,
    current_user: User,
    resume_id: uuid.UUID,
) -> ResumeDetailResponse:
    """Return full resume metadata, extracted text, and analysis for the owner."""
    resume = get_owned_resume(db, current_user, resume_id)
    return _to_detail_response(resume)


def get_resume_analysis(
    db: Session,
    current_user: User,
    resume_id: uuid.UUID,
) -> ResumeAnalysisResponse:
    """Return structured resume analysis for the owner."""
    resume = get_owned_resume(db, current_user, resume_id)
    analysis = (
        ResumeAnalysisData.model_validate(resume.structured_analysis)
        if resume.structured_analysis is not None
        else None
    )
    return ResumeAnalysisResponse(
        resume_id=resume.id,
        original_filename=resume.original_filename,
        processing_status=resume.processing_status,
        page_count=resume.page_count,
        error_message=resume.error_message,
        analysis=analysis,
    )


def delete_resume(
    db: Session,
    current_user: User,
    resume_id: uuid.UUID,
    settings: Settings,
) -> None:
    """Delete an owned resume record and safely clean up its stored file."""
    resume = get_owned_resume(db, current_user, resume_id)
    upload_root = _resolve_upload_root(settings)
    storage_path: Path | None = None
    try:
        storage_path = _resolve_safe_storage_path(upload_root, resume.file_path)
    except ValueError:
        logger.warning("Skipped unsafe file path cleanup for resume %s.", resume.id)

    db.delete(resume)
    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Database error deleting resume %s: %s", resume_id, type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete resume.",
        ) from exc

    _delete_file_quietly(storage_path, upload_root)


def _to_detail_response(resume: Resume) -> ResumeDetailResponse:
    analysis = (
        ResumeAnalysisData.model_validate(resume.structured_analysis)
        if resume.structured_analysis is not None
        else None
    )
    return ResumeDetailResponse(
        id=resume.id,
        original_filename=resume.original_filename,
        file_size_bytes=resume.file_size_bytes,
        mime_type=resume.mime_type,
        processing_status=resume.processing_status,
        page_count=resume.page_count,
        error_message=resume.error_message,
        uploaded_at=resume.uploaded_at,
        created_at=resume.created_at,
        updated_at=resume.updated_at,
        extracted_text=resume.extracted_text,
        structured_analysis=analysis,
    )
