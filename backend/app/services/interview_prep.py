from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.db.repository import Repository
from app.services.llm_client import generate_structured_json

PREP_SCHEMA: Dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "questions": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "category": {
                        "type": "STRING",
                        "enum": ["technical", "behavioral", "coding", "system_design"],
                    },
                    "question": {"type": "STRING"},
                    "suggested_answer": {"type": "STRING"},
                    "key_points": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"},
                    },
                },
                "required": ["category", "question", "suggested_answer", "key_points"],
            },
        }
    },
    "required": ["questions"],
}


async def generate_interview_prep_session(
    repo: Repository,
    user_id: str,
    application_id: Optional[str],
    job_id: Optional[str],
    target_role: Optional[str],
    company_name: Optional[str],
    job_description: Optional[str],
    difficulty: str,
    categories: List[str],
) -> Dict[str, Any]:
    """Generate contextual interview questions grounded in candidate resume, target JD, and skill gaps."""
    resume = await repo.get_primary_resume(user_id)
    app_doc = await repo.get_application(user_id, application_id) if application_id else None
    effective_job_id = job_id or (app_doc.get("job_id") if app_doc else None)
    job_doc = await repo.get_job(effective_job_id) if effective_job_id else None

    role = target_role or (app_doc.get("role_title") if app_doc else None) or (job_doc.get("title") if job_doc else None) or "Software Engineer"
    company = company_name or (app_doc.get("company_name") if app_doc else None) or (job_doc.get("company_name") if job_doc else None)
    jd = job_description or (job_doc.get("description") if job_doc else "") or ""

    resume_skills: List[str] = []
    resume_exp: List[str] = []
    if resume:
        parsed = resume.get("parsed_data") or {}
        resume_skills = [str(s["name"] if isinstance(s, dict) else s) for s in (parsed.get("technical_skills") or [])]
        for exp in (parsed.get("experience") or []) + (parsed.get("projects") or []):
            highlights = exp.get("highlights") or ([exp.get("description")] if exp.get("description") else [])
            resume_exp.extend(highlights[:2])

    req_skills = list(job_doc.get("matched_skills") or []) if job_doc else []
    resume_set = {s.lower() for s in resume_skills}
    missing_skills = [s for s in req_skills if s.lower() not in resume_set]

    system_prompt = (
        "You are an expert technical interview coach. Generate realistic, role-specific interview preparation "
        "questions and structured suggested answers strictly grounded in the candidate's actual resume skills, "
        "missing skill gaps, experience level, and the target job description. Do not invent fake employer facts."
    )
    user_prompt = (
        f"Target Role: {role}\n"
        f"Company: {company or 'General target'}\n"
        f"Difficulty Level: {difficulty}\n"
        f"Requested Categories: {', '.join(categories)}\n"
        f"Candidate Technical Skills: {', '.join(resume_skills) or 'Not provided'}\n"
        f"Candidate Resume Highlights: {'; '.join(resume_exp[:5]) or 'Not provided'}\n"
        f"Required Job Skills: {', '.join(req_skills) or 'Not provided'}\n"
        f"Missing Skills / Gaps to Probe: {', '.join(missing_skills) or 'None identified'}\n"
        f"Target Job Description Excerpt:\n{jd[:4000] or 'Not provided'}\n\n"
        "Generate 8 targeted questions balanced across the requested categories (include coding & system_design where requested) "
        "with practical suggested_answer and 3 concise key_points each."
    )

    result = await generate_structured_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        response_schema=PREP_SCHEMA,
        temperature=0.35,
    )

    items = [
        {
            "category": q["category"] if q["category"] in categories else categories[0],
            "difficulty": difficulty,
            "question": q["question"],
            "suggested_answer": q["suggested_answer"],
            "key_points": q.get("key_points") or [],
        }
        for q in (result.get("questions") or [])[:12]
    ]

    default_checklist = {
        "Review job description & core requirements": False,
        "Prepare 3 quantified STAR stories from your projects": False,
        "Brush up on identified skill gaps": False,
        "Practice coding & complexity trade-offs": False,
        "Prepare 2 thoughtful questions for the interviewer": False,
    }

    return await repo.create_prep_session(
        user_id,
        {
            "application_id": application_id,
            "job_id": effective_job_id,
            "target_role": role,
            "company_name": company,
            "difficulty": difficulty,
            "missing_skills": missing_skills,
            "checklist": default_checklist,
            "notes": "",
            "model_used": settings.GEMINI_MODEL,
        },
        items,
    )
