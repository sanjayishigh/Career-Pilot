from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.db.repository import Repository
from app.services.llm_client import generate_structured_json

OUTREACH_SCHEMA: Dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "subject": {"type": "STRING"},
        "body": {"type": "STRING"},
        "rationale": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
        },
    },
    "required": ["subject", "body", "rationale"],
}


async def generate_outreach_draft_service(
    repo: Repository,
    user_id: str,
    job_id: Optional[str],
    application_id: Optional[str],
    reply_to_email_id: Optional[str],
    purpose: str,
    tone: str,
    recipient_name: Optional[str],
) -> Dict[str, Any]:
    profile = await repo.get_profile(user_id)
    resume = await repo.get_primary_resume(user_id)
    job = await repo.get_job(job_id) if job_id else None
    app_doc = await repo.get_application(user_id, application_id) if application_id else None
    reply_email = await repo.get_email(user_id, reply_to_email_id) if reply_to_email_id else None

    highlights: List[str] = []
    skills: List[str] = []
    if resume:
        parsed = resume.get("parsed_data") or {}
        skills = [str(s["name"] if isinstance(s, dict) else s) for s in (parsed.get("technical_skills") or [])][:8]
        for exp in (parsed.get("experience") or []) + (parsed.get("projects") or []):
            highlights.extend((exp.get("highlights") or [])[:2])
            if exp.get("description"):
                highlights.append(exp["description"])

    target_role = (job.get("title") if job else None) or (app_doc.get("role_title") if app_doc else None) or "Software Engineer"
    target_company = (job.get("company_name") if job else None) or (app_doc.get("company_name") if app_doc else None) or (reply_email.get("organization") if reply_email else "the hiring team")

    system_prompt = (
        "You are CareerPilot AI, writing concise, authentic job-search outreach emails. "
        "Ground every achievement strictly in the candidate's provided resume highlights and profile. "
        "Never fabricate experience, metrics, or company names."
    )
    user_prompt = (
        f"Candidate Name: {profile.get('full_name')}\n"
        f"Candidate Skills: {', '.join(skills) or 'Not provided'}\n"
        f"Candidate Resume Highlights: {'; '.join(highlights[:4]) or 'Not provided'}\n"
        f"Target Role: {target_role}\n"
        f"Target Company: {target_company}\n"
        f"Purpose: {purpose}\n"
        f"Tone: {tone}\n"
        f"Recipient Name: {recipient_name or (reply_email.get('sender_name') if reply_email else 'Hiring Team')}\n"
        f"Replying To Subject: {reply_email.get('subject') if reply_email else 'None'}\n"
        f"Job Requirements Excerpt: {'; '.join((job.get('requirements') or [])[:4]) if job else 'Not specified'}\n\n"
        "Return a clean email subject, body, and 2-3 rationale bullet points explaining how the candidate's background aligns."
    )

    generated = await generate_structured_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        response_schema=OUTREACH_SCHEMA,
        temperature=0.4,
    )
    return {
        "subject": generated["subject"],
        "body": generated["body"],
        "rationale": generated.get("rationale") or [],
        "model_used": settings.GEMINI_MODEL,
        "target_role": target_role,
        "target_company": target_company,
    }
