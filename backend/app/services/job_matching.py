from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.services.embeddings import cosine_similarity, embed_document


def _posted_days_ago(posted_at: str) -> int:
    try:
        dt = datetime.fromisoformat(posted_at.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        delta = datetime.now(timezone.utc) - dt
        return max(0, delta.days)
    except Exception:
        return 0


def _experience_compatibility(candidate_years: float, job_min_years: float, job_level: str) -> float:
    if candidate_years <= 0 and job_level in ("Internship", "Fresher", "Entry"):
        return 1.0
    if candidate_years >= job_min_years:
        # Slight penalty only if heavily over-qualified for internship/entry
        if job_level in ("Internship", "Fresher") and candidate_years > 3:
            return 0.5
        return 1.0
    gap = job_min_years - candidate_years
    return max(0.15, round(1.0 - min(0.85, gap * 0.2), 3))


def _location_compatibility(
    job: Dict[str, Any],
    preferred_locations: List[str],
    preferred_modes: List[str],
) -> float:
    work_mode = job.get("work_mode", "On-site")
    city = (job.get("city") or "").lower()
    raw_loc = (job.get("raw_location") or "").lower()
    country = job.get("country_code", "IN")

    mode_ok = not preferred_modes or work_mode in preferred_modes
    loc_ok = False
    if not preferred_locations:
        loc_ok = country == "IN" or work_mode == "Remote"
    else:
        for pref in preferred_locations:
            p = pref.lower().strip()
            if p == "remote" and work_mode == "Remote":
                loc_ok = True
                break
            if p and (p in city or p in raw_loc):
                loc_ok = True
                break
        if not loc_ok and work_mode == "Remote" and job.get("remote_country_scope") in ("IN", "GLOBAL"):
            loc_ok = True

    if mode_ok and loc_ok:
        return 1.0
    if mode_ok or loc_ok:
        return 0.6
    return 0.2


def score_job_for_candidate(
    job: Dict[str, Any],
    resume: Optional[Dict[str, Any]],
    settings_doc: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Hybrid Matching Formula:
      Final Score = 0.55 * Semantic Similarity
                  + 0.25 * Technical Skill Overlap
                  + 0.10 * Experience Compatibility
                  + 0.10 * Location & Work Preference Compatibility
    """
    job_skills: List[str] = list(job.get("matched_skills") or [])
    pref_locs = (settings_doc or {}).get("preferred_locations") or ["Bengaluru", "Hyderabad", "Pune", "Remote"]
    pref_modes = (settings_doc or {}).get("work_modes") or ["Remote", "Hybrid"]
    loc_compat = _location_compatibility(job, pref_locs, pref_modes)

    if not resume:
        # Without a resume, return location/skill metadata honestly with 0 semantic score
        return {
            "match_score": 0,
            "semantic_similarity": 0.0,
            "skill_overlap": 0.0,
            "experience_compatibility": 0.0,
            "location_compatibility": round(loc_compat, 3),
            "matched_skills": [],
            "missing_skills": job_skills,
            "match_explanation": "Upload a resume in Resume Intelligence to compute your BAAI/bge-small-en-v1.5 semantic & skill match score.",
        }

    parsed = resume.get("parsed_data") or {}
    resume_skills = [
        str(s["name"] if isinstance(s, dict) else s)
        for s in (parsed.get("technical_skills") or [])
    ]
    resume_skill_set = {s.lower(): s for s in resume_skills}

    matched = [s for s in job_skills if s.lower() in resume_skill_set]
    missing = [s for s in job_skills if s.lower() not in resume_skill_set]

    skill_overlap = (len(matched) / len(job_skills)) if job_skills else 0.5

    resume_vec = resume.get("embedding")
    if not resume_vec and resume.get("raw_text"):
        resume_vec = embed_document(resume["raw_text"])
    job_vec = job.get("embedding")
    sem_sim = cosine_similarity(resume_vec, job_vec)

    cand_years = float(parsed.get("estimated_years_experience") or 0.0)
    exp_compat = _experience_compatibility(
        cand_years,
        float(job.get("min_experience_years") or 0.0),
        str(job.get("level") or "Mid"),
    )

    final_float = (
        0.55 * sem_sim
        + 0.25 * skill_overlap
        + 0.10 * exp_compat
        + 0.10 * loc_compat
    )
    final_pct = min(100, max(0, round(final_float * 100)))

    loc_label = job.get("city") or job.get("raw_location") or job.get("work_mode")
    explanation = (
        f"Semantic similarity {round(sem_sim * 100)}% (BAAI/bge-small-en-v1.5), "
        f"{len(matched)}/{max(1, len(job_skills))} required skills matched"
        + (f" ({', '.join(matched[:3])})" if matched else "")
        + f", experience fit {round(exp_compat * 100)}%, and location/mode fit {round(loc_compat * 100)}% ({loc_label})."
    )

    return {
        "match_score": final_pct,
        "semantic_similarity": round(sem_sim, 4),
        "skill_overlap": round(skill_overlap, 4),
        "experience_compatibility": round(exp_compat, 4),
        "location_compatibility": round(loc_compat, 4),
        "matched_skills": matched,
        "missing_skills": missing,
        "match_explanation": explanation,
    }


def format_job_response(
    job: Dict[str, Any],
    resume: Optional[Dict[str, Any]],
    settings_doc: Optional[Dict[str, Any]],
    saved_ids: set[str],
) -> Dict[str, Any]:
    scored = score_job_for_candidate(job, resume, settings_doc)
    loc_parts = [p for p in [job.get("city"), job.get("state"), job.get("country_code")] if p]
    location_display = ", ".join(loc_parts) if loc_parts else (job.get("raw_location") or job.get("work_mode") or "Remote")
    return {
        "id": job["id"],
        "company_id": job.get("company_id"),
        "company_name": job["company_name"],
        "title": job["title"],
        "department": job.get("department"),
        "city": job.get("city"),
        "state": job.get("state"),
        "country_code": job.get("country_code", "IN"),
        "location_display": location_display,
        "work_mode": job["work_mode"],
        "remote_country_scope": job.get("remote_country_scope"),
        "level": job["level"],
        "employment_type": job.get("employment_type", "Full-time"),
        "min_experience_years": float(job.get("min_experience_years") or 0.0),
        "max_experience_years": job.get("max_experience_years"),
        "currency": job.get("currency", "INR"),
        "salary_min": job.get("salary_min"),
        "salary_max": job.get("salary_max"),
        "salary_period": job.get("salary_period", "annual"),
        "salary_is_disclosed": bool(job.get("salary_is_disclosed")),
        "description": job["description"],
        "responsibilities": list(job.get("responsibilities") or []),
        "requirements": list(job.get("requirements") or []),
        "all_skills": list(job.get("matched_skills") or []),
        "source": job.get("source", "direct_ats"),
        "source_platform": job.get("source_platform"),
        "apply_url": job["apply_url"],
        "posted_at": job["posted_at"],
        "posted_days_ago": _posted_days_ago(job["posted_at"]),
        "is_saved": job["id"] in saved_ids,
        "score_disclaimer": "Relevance estimate based on semantic and profile overlap — not a probability of receiving an offer.",
        **scored,
    }
