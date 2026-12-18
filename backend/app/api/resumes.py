from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.core.config import settings
from app.core.security import AuthenticatedUser, get_current_user
from app.db.repository import Repository, get_repository
from app.models.schemas import ResumeAnalysisResponse, ResumeReanalyzeRequest
from app.services.resume_intelligence import analyze_extracted_resume_text, analyze_resume_content

router = APIRouter()


def _to_response(row: dict[str, Any]) -> dict[str, Any]:
    meta = row.get("analysis_metadata") or {}
    return {
        "id": row["id"],
        "file_name": row["file_name"],
        "file_size_bytes": row["file_size_bytes"],
        "uploaded_at": row["created_at"],
        "target_role": row.get("target_role"),
        "headline": row.get("headline") or "",
        "summary": row.get("summary") or "",
        "parsed_data": row.get("parsed_data") or {},
        "ats_score": int(row.get("ats_score") or 0),
        "generic_quality_score": int(meta.get("generic_quality_score") or row.get("ats_score") or 0),
        "job_specific_score": meta.get("job_specific_score"),
        "ats_disclaimer": meta.get("ats_disclaimer")
        or "This is an explainable heuristic readiness estimate based on your extracted resume content, not a score from any employer's proprietary ATS.",
        "ats_breakdown": row.get("ats_breakdown") or [],
        "compatibility": row.get("compatibility") or [],
        "coverage": row.get("coverage") or [],
        "strengths": row.get("strengths") or [],
        "improvements": row.get("improvements") or [],
        "recommendations": row.get("recommendations") or [],
        "recommended_titles": row.get("recommended_titles") or [],
        "bullet_rewrites": row.get("bullet_rewrites") or [],
        "analysis_metadata": meta,
    }


@router.post("/resumes/upload", response_model=ResumeAnalysisResponse, tags=["Resumes"])
async def upload_and_analyze_resume(
    file: UploadFile = File(...),
    target_role: Optional[str] = Form(default=None),
    job_description: Optional[str] = Form(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    filename = file.filename or "resume.pdf"
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext not in ("pdf", "docx"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only PDF (.pdf) and DOCX (.docx) files are supported.",
        )

    content = await file.read()
    if len(content) > settings.MAX_RESUME_BYTES:
        raise HTTPException(
            status_code=413,
            detail="File exceeds the 10 MB maximum size limit.",
        )

    # Analyze first so invalid/corrupt/image-only files are rejected before storage write
    analyzed = analyze_resume_content(
        file_bytes=content,
        filename=filename,
        storage_path="",
        target_role=target_role,
        job_description=job_description,
    )

    content_type = (
        file.content_type
        or ("application/pdf" if ext == "pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    )
    storage_path = await repo.store_resume_file(user.id, filename, content, content_type)
    analyzed["storage_path"] = storage_path
    saved = await repo.save_resume(user.id, analyzed)
    return _to_response(saved)


@router.get("/resumes/current", response_model=Optional[ResumeAnalysisResponse], tags=["Resumes"])
async def get_current_resume(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> Optional[dict[str, Any]]:
    row = await repo.get_primary_resume(user.id)
    return _to_response(row) if row else None


@router.get("/resumes", response_model=list[ResumeAnalysisResponse], tags=["Resumes"])
async def list_my_resumes(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> list[dict[str, Any]]:
    rows = await repo.list_resumes(user.id)
    return [_to_response(r) for r in rows]


@router.post("/resumes/reanalyze", response_model=ResumeAnalysisResponse, tags=["Resumes"])
async def reanalyze_current_resume(
    body: ResumeReanalyzeRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    row = await repo.get_primary_resume(user.id)
    if not row or not row.get("raw_text"):
        raise HTTPException(status_code=404, detail="No resume found to re-analyze. Upload a PDF or DOCX first.")

    meta = dict(row.get("analysis_metadata") or {})
    layout_meta = {
        "parser": meta.get("parser", "cached_text"),
        "pages": meta.get("pages", 1),
        "char_count": meta.get("char_count", len(row["raw_text"])),
        "multi_column": meta.get("multi_column", False),
    }
    analyzed = analyze_extracted_resume_text(
        raw_text=row["raw_text"],
        layout_meta=layout_meta,
        filename=row["file_name"],
        file_size_bytes=int(row["file_size_bytes"]),
        storage_path=row["storage_path"],
        target_role=body.target_role,
        job_description=body.job_description,
        existing_embedding=row.get("embedding"),
    )
    updated = await repo.update_resume(user.id, row["id"], analyzed)
    return _to_response(updated)


@router.delete("/resumes/{resume_id}", tags=["Resumes"])
async def remove_resume(
    resume_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, bool]:
    deleted = await repo.delete_resume(user.id, resume_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Resume not found.")
    return {"deleted": True}
