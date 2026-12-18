from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.core.security import AuthenticatedUser, get_current_user
from app.db.repository import Repository, get_repository
from app.models.schemas import (
    InterviewPrepGenerateRequest,
    InterviewPrepItemResponse,
    InterviewPrepItemUpdate,
    InterviewPrepSessionResponse,
    InterviewPrepSessionUpdate,
)
from app.services.interview_prep import generate_interview_prep_session

router = APIRouter()


@router.get("/interview-prep/sessions", response_model=list[InterviewPrepSessionResponse], tags=["Interview Prep"])
async def list_prep_sessions(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> list[dict[str, Any]]:
    return await repo.list_prep_sessions(user.id)


@router.post("/interview-prep/generate", response_model=InterviewPrepSessionResponse, tags=["Interview Prep"])
async def generate_prep(
    body: InterviewPrepGenerateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    return await generate_interview_prep_session(
        repo=repo,
        user_id=user.id,
        application_id=body.application_id,
        job_id=body.job_id,
        target_role=body.target_role,
        company_name=body.company_name,
        job_description=body.job_description,
        difficulty=body.difficulty,
        categories=list(body.categories),
    )


@router.patch("/interview-prep/sessions/{session_id}", response_model=InterviewPrepSessionResponse, tags=["Interview Prep"])
async def update_prep_session(
    session_id: str,
    body: InterviewPrepSessionUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    updated = await repo.update_prep_session(user.id, session_id, body.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Interview preparation session not found.")
    return updated


@router.patch("/interview-prep/items/{item_id}", response_model=InterviewPrepItemResponse, tags=["Interview Prep"])
async def update_prep_item(
    item_id: str,
    body: InterviewPrepItemUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    updated = await repo.update_prep_item(user.id, item_id, body.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Interview preparation item not found.")
    return updated
