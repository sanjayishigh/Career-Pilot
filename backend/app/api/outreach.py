from typing import Any

from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, get_current_user
from app.db.repository import Repository, get_repository
from app.models.schemas import OutreachDraftResponse, OutreachGenerateRequest, OutreachSaveRequest
from app.services.outreach import generate_outreach_draft_service

router = APIRouter()


@router.get("/outreach/drafts", response_model=list[OutreachDraftResponse], tags=["Outreach"])
async def list_drafts(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> list[dict[str, Any]]:
    return await repo.list_outreach_drafts(user.id)


@router.post("/outreach/generate", tags=["Outreach"])
async def generate_draft(
    body: OutreachGenerateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    return await generate_outreach_draft_service(
        repo=repo,
        user_id=user.id,
        job_id=body.job_id,
        application_id=body.application_id,
        reply_to_email_id=body.reply_to_email_id,
        purpose=body.purpose,
        tone=body.tone,
        recipient_name=body.recipient_name,
    )


@router.post("/outreach/drafts", response_model=OutreachDraftResponse, tags=["Outreach"])
async def save_draft(
    body: OutreachSaveRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    return await repo.create_outreach_draft(user.id, body.model_dump())
