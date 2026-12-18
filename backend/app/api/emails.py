from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse

from app.core.config import settings
from app.core.security import AuthenticatedUser, get_current_user
from app.db.repository import Repository, get_repository
from app.models.schemas import (
    EmailAnalyzeRequest,
    EmailConfirmRequest,
    EmailResponse,
    EmailUpdateRequest,
)
from app.services.email_intelligence import (
    analyze_and_store_email,
    build_gmail_auth_url,
    handle_gmail_oauth_callback,
    sync_gmail_messages,
)

router = APIRouter()


@router.get("/emails", response_model=list[EmailResponse], tags=["Emails"])
async def list_my_emails(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> list[dict[str, Any]]:
    return await repo.list_emails(user.id)


@router.post("/emails/analyze", response_model=EmailResponse, tags=["Emails"])
async def analyze_manual_email(
    body: EmailAnalyzeRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    """Analyze a manually pasted recruitment email using Gemini with structured JSON schema & deduplication."""
    return await analyze_and_store_email(
        repo=repo,
        user_id=user.id,
        sender_name=body.sender_name,
        sender_email=body.sender_email,
        subject=body.subject,
        body=body.body,
        received_at=body.received_at,
        source="manual",
    )


@router.patch("/emails/{email_id}", response_model=EmailResponse, tags=["Emails"])
async def update_my_email(
    email_id: str,
    body: EmailUpdateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    updated = await repo.update_email(user.id, email_id, body.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Email not found.")
    return updated


@router.post("/emails/{email_id}/confirm", response_model=EmailResponse, tags=["Emails"])
async def confirm_email_proposal(
    email_id: str,
    body: EmailConfirmRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    """Confirm or dismiss extracted application match, stage transition, and interview schedule."""
    email_doc = await repo.get_email(user.id, email_id)
    if not email_doc:
        raise HTTPException(status_code=404, detail="Email not found.")

    if body.dismiss:
        updated = await repo.update_email(user.id, email_id, {"confirmation_status": "dismissed", "reviewed": True})
        return updated  # type: ignore[return-value]

    extracted = email_doc.get("extracted_json") or {}
    target_app_id = body.application_id or email_doc.get("proposed_application_id")

    if body.create_new_application or not target_app_id:
        new_app = await repo.create_application(
            user.id,
            {
                "role_title": extracted.get("job_role") or email_doc["subject"][:120],
                "company_name": extracted.get("company") or email_doc.get("organization") or email_doc["sender_name"],
                "status": body.apply_stage or email_doc.get("proposed_stage") or "Applied",
                "recruiter_name": email_doc.get("sender_name"),
                "recruiter_email": email_doc.get("sender_email"),
                "next_action": extracted.get("next_action") or "Follow up",
                "next_due_date": extracted.get("deadline") or extracted.get("interview_date"),
                "notes": f"Linked from email: {email_doc['subject']}",
            },
        )
        target_app_id = new_app["id"]
    elif body.apply_stage or email_doc.get("proposed_stage"):
        patch: dict[str, Any] = {
            "status": body.apply_stage or email_doc.get("proposed_stage"),
            "last_contact_date": (email_doc.get("received_at") or "")[:10] or None,
            "recruiter_name": email_doc.get("sender_name"),
            "recruiter_email": email_doc.get("sender_email"),
        }
        if extracted.get("next_action"):
            patch["next_action"] = extracted["next_action"][:255]
        await repo.update_application(user.id, target_app_id, patch)

    if body.schedule_interview and target_app_id:
        iv_date = body.interview_date or extracted.get("interview_date") or email_doc.get("proposed_interview_date")
        iv_time = body.interview_time or extracted.get("interview_time") or email_doc.get("proposed_interview_time") or "TBD"
        if iv_date:
            app_doc = await repo.get_application(user.id, target_app_id)
            if app_doc:
                await repo.create_interview(
                    user.id,
                    {
                        "application_id": target_app_id,
                        "company_name": app_doc["company_name"],
                        "role_title": app_doc["role_title"],
                        "round": body.interview_round or "Interview",
                        "interview_date": iv_date,
                        "interview_time": iv_time,
                        "time_zone": extracted.get("timezone") or "Asia/Kolkata",
                        "format": extracted.get("meeting_link") or "Video call",
                        "status": "Upcoming",
                    },
                )

    updated = await repo.update_email(
        user.id,
        email_id,
        {
            "related_application_id": target_app_id,
            "proposed_application_id": target_app_id,
            "confirmation_status": "confirmed",
            "reviewed": True,
        },
    )
    return updated  # type: ignore[return-value]


@router.get("/emails/gmail/auth-url", tags=["Emails"])
async def get_gmail_oauth_url(user: AuthenticatedUser = Depends(get_current_user)) -> dict[str, str]:
    return {"auth_url": build_gmail_auth_url(user.id)}


@router.get("/emails/gmail/callback", tags=["Emails"])
async def gmail_oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    repo: Repository = Depends(get_repository),
) -> RedirectResponse:
    await handle_gmail_oauth_callback(repo, code, state)
    return RedirectResponse(url=f"{settings.FRONTEND_URL.rstrip('/')}/app/inbox?gmail=connected")


@router.post("/emails/gmail/sync", tags=["Emails"])
async def sync_gmail(
    max_results: int = Query(default=10, ge=1, le=25),
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    return await sync_gmail_messages(repo, user.id, max_results=max_results)


@router.delete("/emails/gmail/disconnect", tags=["Emails"])
async def disconnect_gmail(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, bool]:
    await repo.delete_oauth_token(user.id)
    current_settings = await repo.get_settings(user.id)
    integrations = dict(current_settings.get("integrations") or {})
    integrations["gmail"] = False
    integrations.pop("gmail_email", None)
    await repo.update_settings(user.id, {"integrations": integrations})
    return {"disconnected": True}
