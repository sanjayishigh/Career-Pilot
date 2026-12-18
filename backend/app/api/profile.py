from datetime import datetime, timedelta, timezone
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException

from app.core.security import AuthenticatedUser, get_current_user
from app.db.repository import Repository, get_repository
from app.models.schemas import (
    DashboardSummaryResponse,
    NotificationResponse,
    ProfileResponse,
    ProfileUpdate,
    UserSettingsResponse,
    UserSettingsUpdate,
)
from app.services.job_matching import format_job_response

router = APIRouter()


@router.get("/profile", response_model=ProfileResponse, tags=["Profile"])
async def get_my_profile(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    return await repo.get_profile(user.id, user.email)


@router.patch("/profile", response_model=ProfileResponse, tags=["Profile"])
async def update_my_profile(
    body: ProfileUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    return await repo.update_profile(user.id, body.model_dump(exclude_none=True))


@router.get("/settings", response_model=UserSettingsResponse, tags=["Settings"])
async def get_my_settings(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    return await repo.get_settings(user.id, user.email)


@router.patch("/settings", response_model=UserSettingsResponse, tags=["Settings"])
async def update_my_settings(
    body: UserSettingsUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    return await repo.update_settings(user.id, body.model_dump(exclude_none=True))


@router.get("/notifications", response_model=list[NotificationResponse], tags=["Notifications"])
async def list_my_notifications(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> list[dict[str, Any]]:
    return await repo.list_notifications(user.id)


@router.patch("/notifications/{notif_id}", tags=["Notifications"])
async def mark_my_notification(
    notif_id: str,
    read: bool = True,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, bool]:
    ok = await repo.mark_notification(user.id, notif_id, read)
    if not ok:
        raise HTTPException(status_code=404, detail="Notification not found.")
    return {"ok": True, "read": read}


@router.post("/notifications/mark-all-read", tags=["Notifications"])
async def mark_all_read(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, int]:
    updated = await repo.mark_all_notifications(user.id)
    return {"updated": updated}


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse, tags=["Dashboard"])
async def get_dashboard_summary(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    """Compute real unified dashboard metrics strictly from database records."""
    resume = await repo.get_primary_resume(user.id)
    settings_doc = await repo.get_settings(user.id, user.email)
    jobs = await repo.list_jobs(active_only=True)
    saved_job_ids = set(await repo.list_saved_job_ids(user.id))
    apps = await repo.list_applications(user.id)
    interviews = await repo.list_interviews(user.id)
    emails = await repo.list_emails(user.id)
    prep_sessions = await repo.list_prep_sessions(user.id)
    notifications = await repo.list_notifications(user.id)

    formatted_jobs = [format_job_response(j, resume, settings_doc, saved_job_ids) for j in jobs]
    formatted_jobs.sort(key=lambda x: (-x["match_score"], x["posted_days_ago"]))

    # Format resume cleanly if present
    latest_resume = None
    if resume:
        meta = resume.get("analysis_metadata") or {}
        latest_resume = {
            "id": resume["id"],
            "file_name": resume["file_name"],
            "file_size_bytes": resume["file_size_bytes"],
            "uploaded_at": resume["created_at"],
            "target_role": resume.get("target_role"),
            "headline": resume.get("headline") or "",
            "summary": resume.get("summary") or "",
            "parsed_data": resume.get("parsed_data") or {},
            "ats_score": int(resume.get("ats_score") or 0),
            "generic_quality_score": int(meta.get("generic_quality_score") or resume.get("ats_score") or 0),
            "job_specific_score": meta.get("job_specific_score"),
            "ats_disclaimer": meta.get("ats_disclaimer")
            or "This is an explainable heuristic readiness estimate based on your extracted resume content, not a score from any employer's proprietary ATS.",
            "ats_breakdown": resume.get("ats_breakdown") or [],
            "compatibility": resume.get("compatibility") or [],
            "coverage": resume.get("coverage") or [],
            "strengths": resume.get("strengths") or [],
            "improvements": resume.get("improvements") or [],
            "recommendations": resume.get("recommendations") or [],
            "recommended_titles": resume.get("recommended_titles") or [],
            "bullet_rewrites": resume.get("bullet_rewrites") or [],
            "analysis_metadata": meta,
        }

    stages = ["Saved", "Applied", "Assessment", "Interviewing", "Offer", "Rejected"]
    pipeline_counts = {s: sum(1 for a in apps if a.get("status") == s) for s in stages}
    active_apps = [a for a in apps if a.get("status") not in ("Rejected", "Offer")]
    sent_apps = [a for a in apps if a.get("status") != "Saved"]
    pending_assessments = [a for a in apps if a.get("status") == "Assessment"]
    follow_up_deadlines = [
        a for a in apps if (a.get("next_due_date") or a.get("follow_up_date") or a.get("assessment_deadline")) and a.get("status") not in ("Rejected",)
    ][:6]
    upcoming_interviews = [i for i in interviews if i.get("status") == "Upcoming"]

    recruiter_replies = sum(
        1 for e in emails if e.get("category") in ("Recruiters", "Interview Invitations", "Offers")
    )
    reply_needed = sum(1 for e in emails if e.get("reply_required") and not e.get("reviewed"))

    total_prep_items = sum(s.get("total_count", 0) for s in prep_sessions)
    completed_prep_items = sum(s.get("completed_count", 0) for s in prep_sessions)

    # Real 30-day activity counts derived from application applied_date and email received_at
    today = datetime.now(timezone.utc).date()
    day_buckets: Dict[str, Dict[str, Any]] = {}
    ordered_days: list[str] = []
    for offset in range(29, -1, -1):
        d = today - timedelta(days=offset)
        iso = d.isoformat()
        ordered_days.append(iso)
        day_buckets[iso] = {"date": d.strftime("%b %d"), "applied": 0, "replies": 0}

    for a in sent_apps:
        d_str = (a.get("applied_date") or a.get("created_at") or "")[:10]
        if d_str in day_buckets:
            day_buckets[d_str]["applied"] += 1
    for e in emails:
        d_str = (e.get("received_at") or "")[:10]
        if d_str in day_buckets and e.get("category") in ("Recruiters", "Interview Invitations", "Offers", "Deadlines"):
            day_buckets[d_str]["replies"] += 1

    return {
        "latest_resume": latest_resume,
        "top_jobs": formatted_jobs[:5],
        "total_jobs_matched": sum(1 for j in formatted_jobs if j["match_score"] >= 65),
        "active_applications_count": len(active_apps),
        "applications_sent_count": len(sent_apps),
        "pipeline_counts": pipeline_counts,
        "upcoming_interviews": upcoming_interviews[:5],
        "pending_assessments": pending_assessments[:5],
        "follow_up_deadlines": follow_up_deadlines,
        "recent_emails": emails[:5],
        "recruiter_replies_count": recruiter_replies,
        "reply_needed_count": reply_needed,
        "interview_prep_progress": {
            "sessions_count": len(prep_sessions),
            "total_items": total_prep_items,
            "completed_items": completed_prep_items,
            "completion_pct": round((completed_prep_items / total_prep_items) * 100) if total_prep_items else 0,
        },
        "activity_30d": [day_buckets[k] for k in ordered_days],
        "unread_notifications_count": sum(1 for n in notifications if not n.get("read")),
    }
