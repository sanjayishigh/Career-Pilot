from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.core.security import AuthenticatedUser, get_current_user
from app.db.repository import Repository, get_repository
from app.models.schemas import (
    ApplicationCreate,
    ApplicationResponse,
    ApplicationUpdate,
    InterviewCreate,
    InterviewResponse,
)

router = APIRouter()


@router.get("/applications", response_model=list[ApplicationResponse], tags=["Applications"])
async def list_my_applications(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> list[dict[str, Any]]:
    return await repo.list_applications(user.id)


@router.post("/applications", response_model=ApplicationResponse, tags=["Applications"])
async def create_my_application(
    body: ApplicationCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    existing = await repo.list_applications(user.id)
    for app in existing:
        if body.job_id and app.get("job_id") == body.job_id:
            raise HTTPException(status_code=409, detail="This job is already in your Application Tracker.")
        if (
            app.get("company_name", "").strip().lower() == body.company_name.strip().lower()
            and app.get("role_title", "").strip().lower() == body.role_title.strip().lower()
        ):
            raise HTTPException(status_code=409, detail="An application for this role and company already exists in your tracker.")
    payload = body.model_dump()
    if payload.get("job_id") and not payload.get("resume_version_name"):
        resume = await repo.get_primary_resume(user.id)
        if resume:
            payload["resume_used_id"] = resume["id"]
            payload["resume_version_name"] = resume["file_name"]
    return await repo.create_application(user.id, payload)


@router.get("/applications/{app_id}", response_model=ApplicationResponse, tags=["Applications"])
async def get_my_application(
    app_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    row = await repo.get_application(user.id, app_id)
    if not row:
        raise HTTPException(status_code=404, detail="Application not found.")
    return row


@router.patch("/applications/{app_id}", response_model=ApplicationResponse, tags=["Applications"])
async def update_my_application(
    app_id: str,
    body: ApplicationUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    updated = await repo.update_application(user.id, app_id, body.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Application not found.")
    return updated


@router.delete("/applications/{app_id}", tags=["Applications"])
async def delete_my_application(
    app_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, bool]:
    deleted = await repo.delete_application(user.id, app_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Application not found.")
    return {"deleted": True}


@router.get("/interviews", response_model=list[InterviewResponse], tags=["Interviews"])
async def list_my_interviews(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> list[dict[str, Any]]:
    return await repo.list_interviews(user.id)


@router.post("/interviews", response_model=InterviewResponse, tags=["Interviews"])
async def create_my_interview(
    body: InterviewCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    app_doc = await repo.get_application(user.id, body.application_id)
    if not app_doc:
        raise HTTPException(status_code=404, detail="Parent application not found.")
    return await repo.create_interview(user.id, body.model_dump())
