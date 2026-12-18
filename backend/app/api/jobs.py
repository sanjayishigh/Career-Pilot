from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.security import AuthenticatedUser, get_current_user
from app.db.repository import Repository, get_repository
from app.models.schemas import CompanyResponse, JobIngestResponse, JobResponse
from app.services.job_ingestion import ingest_verified_jobs
from app.services.job_matching import format_job_response

router = APIRouter()


@router.post("/jobs/ingest", response_model=JobIngestResponse, tags=["Jobs"])
async def trigger_job_ingestion(
    max_sources: Optional[int] = Query(default=None, ge=1, le=25),
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    """Ingest and embed live jobs from verified Greenhouse, Lever, Ashby, and SmartRecruiters boards."""
    return await ingest_verified_jobs(repo, max_sources=max_sources, compute_embeddings=True)


@router.get("/jobs", response_model=list[JobResponse], tags=["Jobs"])
async def search_and_match_jobs(
    q: Optional[str] = None,
    location: Optional[str] = None,
    modes: Optional[str] = None,
    level: Optional[str] = None,
    type: Optional[str] = None,
    min_salary: Optional[int] = None,
    max_days: Optional[int] = None,
    saved_only: bool = False,
    sort: str = "match",
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> list[dict[str, Any]]:
    """Search, filter, and rank real ingested jobs using BAAI/bge-small-en-v1.5 hybrid matching."""
    jobs = await repo.list_jobs(active_only=True)
    resume = await repo.get_primary_resume(user.id)
    settings_doc = await repo.get_settings(user.id, user.email)
    saved_ids = set(await repo.list_saved_job_ids(user.id))

    mode_list = [m.strip() for m in modes.split(",") if m.strip()] if modes else []
    q_low = q.lower().strip() if q else None
    loc_low = location.lower().strip() if location and location != "any" else None

    results: list[dict[str, Any]] = []
    for raw in jobs:
        if saved_only and raw["id"] not in saved_ids:
            continue
        if mode_list and raw.get("work_mode") not in mode_list:
            continue
        if level and level != "any" and raw.get("level") != level:
            continue
        if type and type != "any" and raw.get("employment_type") != type:
            continue
        if min_salary and (raw.get("salary_max") or raw.get("salary_min") or 0) < min_salary:
            continue
        if loc_low:
            hay = f"{raw.get('city') or ''} {raw.get('state') or ''} {raw.get('raw_location') or ''} {raw.get('work_mode') or ''}".lower()
            if loc_low not in hay:
                continue
        if q_low:
            skills_txt = " ".join(raw.get("matched_skills") or [])
            hay = f"{raw.get('title') or ''} {raw.get('company_name') or ''} {skills_txt} {raw.get('description') or ''}".lower()
            if q_low not in hay:
                continue

        formatted = format_job_response(raw, resume, settings_doc, saved_ids)
        if max_days and formatted["posted_days_ago"] > max_days:
            continue
        results.append(formatted)

    if sort == "newest":
        results.sort(key=lambda x: x["posted_days_ago"])
    elif sort == "relevance":
        results.sort(key=lambda x: (-x["semantic_similarity"], -x["match_score"], x["posted_days_ago"]))
    else:
        results.sort(key=lambda x: (-x["match_score"], x["posted_days_ago"]))
    return results


@router.get("/jobs/{job_id}", response_model=JobResponse, tags=["Jobs"])
async def get_job_detail(
    job_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    job = await repo.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    resume = await repo.get_primary_resume(user.id)
    settings_doc = await repo.get_settings(user.id, user.email)
    saved_ids = set(await repo.list_saved_job_ids(user.id))
    return format_job_response(job, resume, settings_doc, saved_ids)


@router.post("/jobs/{job_id}/save", tags=["Jobs"])
async def toggle_save_job(
    job_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    job = await repo.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    saved = await repo.toggle_saved_job(user.id, job_id)
    return {"job_id": job_id, "saved": saved}


@router.get("/companies", response_model=list[CompanyResponse], tags=["Companies"])
async def list_verified_companies(
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> list[dict[str, Any]]:
    companies = await repo.list_companies()
    saved_ids = set(await repo.list_saved_company_ids(user.id))
    for c in companies:
        c["is_saved"] = c["id"] in saved_ids
    return companies


@router.post("/companies/{company_id}/save", tags=["Companies"])
async def toggle_save_company(
    company_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    repo: Repository = Depends(get_repository),
) -> dict[str, Any]:
    saved = await repo.toggle_saved_company(user.id, company_id)
    return {"company_id": company_id, "saved": saved}
