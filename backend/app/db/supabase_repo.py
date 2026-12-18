import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import httpx
from fastapi import HTTPException, status

from app.core.config import settings
from app.core.logging import logger


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _today_iso() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _vec_str(vec: Optional[list[float]]) -> Optional[str]:
    if vec is None:
        return None
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"


def _parse_vec(val: Any) -> Optional[list[float]]:
    if val is None:
        return None
    if isinstance(val, list):
        return [float(x) for x in val]
    if isinstance(val, str):
        s = val.strip().strip("[]")
        if not s:
            return None
        return [float(x) for x in s.split(",")]
    return None


class SupabaseRepository:
    """Supabase PostgREST & Storage repository using server-side service role with strict user_id filtering."""

    def __init__(self) -> None:
        self.base_url = settings.SUPABASE_URL.rstrip("/")
        self.service_key = settings.SUPABASE_SERVICE_ROLE_KEY

    def _headers(self, prefer: Optional[str] = None, content_type: str = "application/json") -> dict[str, str]:
        h = {
            "apikey": self.service_key,
            "Authorization": f"Bearer {self.service_key}",
            "Content-Type": content_type,
        }
        if prefer:
            h["Prefer"] = prefer
        return h

    async def _req(
        self,
        method: str,
        path: str,
        params: Optional[dict[str, str]] = None,
        json_body: Any = None,
        prefer: Optional[str] = "return=representation",
    ) -> Any:
        url = f"{self.base_url}/rest/v1/{path.lstrip('/')}"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.request(
                    method,
                    url,
                    params=params,
                    json=json_body,
                    headers=self._headers(prefer=prefer),
                )
            if resp.status_code >= 400:
                logger.warning("Supabase REST %s %s failed (%s)", method, path, resp.status_code)
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Database error on {path} (HTTP {resp.status_code}).",
                )
            if not resp.content:
                return None
            return resp.json()
        except httpx.HTTPError as exc:
            logger.error("Supabase HTTP error on %s %s: %s", method, path, type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Cannot reach Supabase database endpoint.",
            )

    # -- Profiles & Settings -------------------------------------------------
    async def ensure_profile(self, user_id: str, email: Optional[str]) -> dict[str, Any]:
        rows = await self._req("GET", "profiles", params={"id": f"eq.{user_id}", "select": "*"})
        if rows:
            return rows[0]
        safe_email = (email or f"{user_id}@placeholder.careerpilot.internal").lower()
        name_part = safe_email.split("@")[0].replace(".", " ").title() or "CareerPilot User"
        first_name = name_part.split(" ")[0][:60]
        initials = (first_name[:1] + (name_part.split(" ")[1][:1] if len(name_part.split(" ")) > 1 else "")).upper() or "CP"
        created = await self._req(
            "POST",
            "profiles",
            json_body={
                "id": user_id,
                "email": safe_email,
                "full_name": name_part[:120],
                "first_name": first_name,
                "initials": initials[:4],
                "city": "Bengaluru",
                "state": "Karnataka",
                "country_code": "IN",
                "preferred_currency": "INR",
            },
            prefer="resolution=merge-duplicates,return=representation",
        )
        await self._req(
            "POST",
            "user_settings",
            json_body={"user_id": user_id},
            prefer="resolution=ignore-duplicates,return=representation",
        )
        return created[0] if isinstance(created, list) and created else created

    async def get_profile(self, user_id: str, email: Optional[str] = None) -> dict[str, Any]:
        return await self.ensure_profile(user_id, email)

    async def update_profile(self, user_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        allowed = {"full_name", "title", "phone", "city", "state", "country_code"}
        updates = {k: v for k, v in patch.items() if k in allowed and v is not None}
        if "full_name" in updates:
            fn = str(updates["full_name"]).strip()
            parts = fn.split()
            updates["first_name"] = (parts[0] if parts else fn)[:60]
            updates["initials"] = ((parts[0][:1] + (parts[1][:1] if len(parts) > 1 else "")) if parts else "CP").upper()[:4]
        if not updates:
            return await self.get_profile(user_id)
        updates["updated_at"] = _utc_now()
        rows = await self._req("PATCH", "profiles", params={"id": f"eq.{user_id}"}, json_body=updates)
        return rows[0]

    async def get_settings(self, user_id: str, email: Optional[str] = None) -> dict[str, Any]:
        await self.ensure_profile(user_id, email)
        rows = await self._req("GET", "user_settings", params={"user_id": f"eq.{user_id}", "select": "*"})
        if not rows:
            rows = await self._req("POST", "user_settings", json_body={"user_id": user_id})
        return rows[0]

    async def update_settings(self, user_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        allowed = {
            "preferred_titles", "preferred_locations", "work_modes", "min_salary",
            "salary_currency", "email_digest", "notifications", "ai_tone",
            "ai_creativity", "require_approval_before_send", "share_anonymized_data", "integrations",
        }
        updates = {k: v for k, v in patch.items() if k in allowed and v is not None}
        if not updates:
            return await self.get_settings(user_id)
        updates["updated_at"] = _utc_now()
        rows = await self._req("PATCH", "user_settings", params={"user_id": f"eq.{user_id}"}, json_body=updates)
        return rows[0]

    # -- Storage & Resumes ---------------------------------------------------
    async def store_resume_file(self, user_id: str, filename: str, content: bytes, content_type: str) -> str:
        safe_name = Path(filename).name.replace(" ", "_")
        storage_path = f"{user_id}/{uuid.uuid4().hex}_{safe_name}"
        url = f"{self.base_url}/storage/v1/object/resumes/{storage_path}"
        headers = self._headers(content_type=content_type)
        headers["x-upsert"] = "true"
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(url, content=content, headers=headers)
        if resp.status_code >= 400:
            logger.warning("Supabase Storage upload failed (%s)", resp.status_code)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Failed to upload resume to Supabase Storage (HTTP {resp.status_code}).",
            )
        return storage_path

    async def delete_resume_file(self, storage_path: str) -> None:
        url = f"{self.base_url}/storage/v1/object/resumes/{storage_path}"
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.delete(url, headers=self._headers())

    async def save_resume(self, user_id: str, record: dict[str, Any]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        await self._req("PATCH", "resumes", params={"user_id": f"eq.{user_id}"}, json_body={"is_primary": False})
        payload = {
            "user_id": user_id,
            "file_name": record["file_name"],
            "file_size_bytes": record["file_size_bytes"],
            "storage_path": record["storage_path"],
            "target_role": record.get("target_role"),
            "headline": record.get("headline", ""),
            "summary": record.get("summary", ""),
            "raw_text": record.get("raw_text", ""),
            "parsed_data": record["parsed_data"],
            "ats_score": int(record["ats_score"]),
            "ats_breakdown": record["ats_breakdown"],
            "strengths": record.get("strengths", []),
            "improvements": record.get("improvements", []),
            "recommendations": record.get("recommendations", []),
            "recommended_titles": record.get("recommended_titles", []),
            "bullet_rewrites": record.get("bullet_rewrites", []),
            "compatibility": record.get("compatibility", []),
            "coverage": record.get("coverage", []),
            "analysis_metadata": record.get("analysis_metadata", {}),
            "embedding": _vec_str(record.get("embedding")),
            "is_primary": True,
        }
        rows = await self._req("POST", "resumes", json_body=payload)
        row = rows[0]
        row["embedding"] = _parse_vec(row.get("embedding"))
        return row

    async def update_resume(self, user_id: str, resume_id: str, record: dict[str, Any]) -> dict[str, Any]:
        payload = {
            "target_role": record.get("target_role"),
            "headline": record.get("headline", ""),
            "summary": record.get("summary", ""),
            "raw_text": record.get("raw_text", ""),
            "parsed_data": record["parsed_data"],
            "ats_score": int(record["ats_score"]),
            "ats_breakdown": record["ats_breakdown"],
            "strengths": record.get("strengths", []),
            "improvements": record.get("improvements", []),
            "recommendations": record.get("recommendations", []),
            "recommended_titles": record.get("recommended_titles", []),
            "bullet_rewrites": record.get("bullet_rewrites", []),
            "compatibility": record.get("compatibility", []),
            "coverage": record.get("coverage", []),
            "analysis_metadata": record.get("analysis_metadata", {}),
            "embedding": _vec_str(record.get("embedding")),
        }
        rows = await self._req(
            "PATCH",
            "resumes",
            params={"id": f"eq.{resume_id}", "user_id": f"eq.{user_id}"},
            json_body=payload,
        )
        row = rows[0]
        row["embedding"] = _parse_vec(row.get("embedding"))
        return row

    async def get_primary_resume(self, user_id: str) -> Optional[dict[str, Any]]:
        rows = await self._req(
            "GET",
            "resumes",
            params={"user_id": f"eq.{user_id}", "is_primary": "eq.true", "order": "updated_at.desc", "limit": "1"},
        )
        if not rows:
            return None
        row = rows[0]
        row["embedding"] = _parse_vec(row.get("embedding"))
        return row

    async def list_resumes(self, user_id: str) -> list[dict[str, Any]]:
        rows = await self._req(
            "GET",
            "resumes",
            params={"user_id": f"eq.{user_id}", "order": "created_at.desc"},
        )
        for r in rows:
            r["embedding"] = _parse_vec(r.get("embedding"))
        return rows

    async def delete_resume(self, user_id: str, resume_id: str) -> bool:
        rows = await self._req(
            "GET",
            "resumes",
            params={"id": f"eq.{resume_id}", "user_id": f"eq.{user_id}", "select": "id,storage_path"},
        )
        if not rows:
            return False
        await self.delete_resume_file(rows[0]["storage_path"])
        await self._req("DELETE", "resumes", params={"id": f"eq.{resume_id}", "user_id": f"eq.{user_id}"})
        return True

    # -- Companies & Jobs ----------------------------------------------------
    async def upsert_company(self, company: dict[str, Any]) -> str:
        payload = {
            "slug": company["slug"],
            "name": company["name"],
            "tier": company.get("tier", "Startup"),
            "industry": company.get("industry", "Technology"),
            "size": company.get("size", "Not disclosed"),
            "headquarters_city": company.get("headquarters_city", "Bengaluru"),
            "headquarters_country": company.get("headquarters_country", "IN"),
            "india_locations": company.get("india_locations", []),
            "website_url": company["website_url"],
            "careers_url": company["careers_url"],
            "overview": company["overview"],
            "products": company.get("products", []),
        }
        rows = await self._req(
            "POST",
            "companies",
            params={"on_conflict": "slug"},
            json_body=payload,
            prefer="resolution=merge-duplicates,return=representation",
        )
        return rows[0]["id"]

    async def list_companies(self) -> list[dict[str, Any]]:
        companies = await self._req("GET", "companies", params={"select": "*", "order": "name.asc"})
        jobs = await self._req("GET", "jobs", params={"is_active": "eq.true", "select": "company_id"})
        counts: dict[str, int] = {}
        for j in jobs:
            cid = j.get("company_id")
            if cid:
                counts[cid] = counts.get(cid, 0) + 1
        for c in companies:
            c["open_jobs_count"] = counts.get(c["id"], 0)
        return sorted(companies, key=lambda x: (-x["open_jobs_count"], x["name"]))

    async def toggle_saved_company(self, user_id: str, company_id: str) -> bool:
        await self.ensure_profile(user_id, None)
        rows = await self._req(
            "GET",
            "user_saved_companies",
            params={"user_id": f"eq.{user_id}", "company_id": f"eq.{company_id}", "select": "company_id"},
        )
        if rows:
            await self._req(
                "DELETE",
                "user_saved_companies",
                params={"user_id": f"eq.{user_id}", "company_id": f"eq.{company_id}"},
            )
            return False
        await self._req("POST", "user_saved_companies", json_body={"user_id": user_id, "company_id": company_id})
        return True

    async def list_saved_company_ids(self, user_id: str) -> list[str]:
        rows = await self._req(
            "GET",
            "user_saved_companies",
            params={"user_id": f"eq.{user_id}", "select": "company_id"},
        )
        return [r["company_id"] for r in rows]

    async def upsert_jobs(self, jobs: list[dict[str, Any]]) -> int:
        if not jobs:
            return 0
        now = _utc_now()
        payloads = []
        for j in jobs:
            payloads.append(
                {
                    "company_id": j.get("company_id"),
                    "company_name": j["company_name"],
                    "title": j["title"],
                    "department": j.get("department"),
                    "city": j.get("city"),
                    "state": j.get("state"),
                    "country_code": j.get("country_code", "IN"),
                    "raw_location": j.get("raw_location"),
                    "work_mode": j["work_mode"],
                    "remote_country_scope": j.get("remote_country_scope", "IN"),
                    "level": j["level"],
                    "employment_type": j.get("employment_type", "Full-time"),
                    "min_experience_years": j.get("min_experience_years", 0.0),
                    "max_experience_years": j.get("max_experience_years"),
                    "currency": j.get("currency", "INR"),
                    "salary_min": j.get("salary_min"),
                    "salary_max": j.get("salary_max"),
                    "salary_period": j.get("salary_period", "annual"),
                    "salary_is_disclosed": bool(j.get("salary_is_disclosed", False)),
                    "description": j["description"],
                    "responsibilities": j.get("responsibilities", []),
                    "requirements": j.get("requirements", []),
                    "matched_skills": j.get("matched_skills", []),
                    "source": j.get("source", "direct_ats"),
                    "source_platform": j.get("source_platform"),
                    "source_job_id": j.get("source_job_id"),
                    "external_hash": j.get("external_hash"),
                    "apply_url": j["apply_url"],
                    "posted_at": j["posted_at"],
                    "last_verified_at": now,
                    "is_active": True,
                }
            )
        await self._req(
            "POST",
            "jobs",
            params={"on_conflict": "source_platform,source_job_id"},
            json_body=payloads,
            prefer="resolution=merge-duplicates,return=minimal",
        )
        return len(payloads)

    async def deactivate_missing_board_jobs(self, source_platform: str, company_name: str, active_ids: set[str]) -> int:
        rows = await self._req(
            "GET",
            "jobs",
            params={
                "source_platform": f"eq.{source_platform}",
                "company_name": f"eq.{company_name}",
                "is_active": "eq.true",
                "select": "id,source_job_id",
            },
        )
        stale_ids = [r["id"] for r in rows if r.get("source_job_id") not in active_ids]
        if not stale_ids:
            return 0
        await self._req(
            "PATCH",
            "jobs",
            params={"id": f"in.({','.join(stale_ids)})"},
            json_body={"is_active": False},
            prefer="return=minimal",
        )
        return len(stale_ids)

    async def list_jobs(self, active_only: bool = True) -> list[dict[str, Any]]:
        params = {"select": "*", "order": "posted_at.desc", "limit": "500"}
        if active_only:
            params["is_active"] = "eq.true"
        rows = await self._req("GET", "jobs", params=params)
        for r in rows:
            r["embedding"] = _parse_vec(r.get("embedding"))
        return rows

    async def get_job(self, job_id: str) -> Optional[dict[str, Any]]:
        rows = await self._req("GET", "jobs", params={"id": f"eq.{job_id}", "select": "*"})
        if not rows:
            return None
        rows[0]["embedding"] = _parse_vec(rows[0].get("embedding"))
        return rows[0]

    async def update_job_embedding(self, job_id: str, embedding: list[float], model_name: str) -> None:
        await self._req(
            "PATCH",
            "jobs",
            params={"id": f"eq.{job_id}"},
            json_body={
                "embedding": _vec_str(embedding),
                "embedding_model": model_name,
                "embedding_updated_at": _utc_now(),
            },
            prefer="return=minimal",
        )

    async def toggle_saved_job(self, user_id: str, job_id: str) -> bool:
        await self.ensure_profile(user_id, None)
        rows = await self._req(
            "GET",
            "user_saved_jobs",
            params={"user_id": f"eq.{user_id}", "job_id": f"eq.{job_id}", "select": "job_id"},
        )
        if rows:
            await self._req(
                "DELETE",
                "user_saved_jobs",
                params={"user_id": f"eq.{user_id}", "job_id": f"eq.{job_id}"},
            )
            return False
        await self._req("POST", "user_saved_jobs", json_body={"user_id": user_id, "job_id": job_id})
        return True

    async def list_saved_job_ids(self, user_id: str) -> list[str]:
        rows = await self._req(
            "GET",
            "user_saved_jobs",
            params={"user_id": f"eq.{user_id}", "select": "job_id"},
        )
        return [r["job_id"] for r in rows]

    # -- Applications & Timeline ---------------------------------------------
    async def list_applications(self, user_id: str) -> list[dict[str, Any]]:
        apps = await self._req(
            "GET",
            "applications",
            params={"user_id": f"eq.{user_id}", "select": "*,application_timeline(id,event_date,label,from_status,to_status)", "order": "updated_at.desc"},
        )
        for a in apps:
            raw_tl = a.pop("application_timeline", []) or []
            a["timeline"] = [
                {
                    "id": t["id"],
                    "date": t["event_date"],
                    "label": t["label"],
                    "from_status": t.get("from_status"),
                    "to_status": t.get("to_status"),
                }
                for t in raw_tl
            ]
        return apps

    async def get_application(self, user_id: str, app_id: str) -> Optional[dict[str, Any]]:
        rows = await self._req(
            "GET",
            "applications",
            params={
                "id": f"eq.{app_id}",
                "user_id": f"eq.{user_id}",
                "select": "*,application_timeline(id,event_date,label,from_status,to_status)",
            },
        )
        if not rows:
            return None
        a = rows[0]
        raw_tl = a.pop("application_timeline", []) or []
        a["timeline"] = [
            {
                "id": t["id"],
                "date": t["event_date"],
                "label": t["label"],
                "from_status": t.get("from_status"),
                "to_status": t.get("to_status"),
            }
            for t in raw_tl
        ]
        return a

    async def create_application(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        today = _today_iso()
        status_val = data.get("status", "Saved")
        payload = {
            "user_id": user_id,
            "job_id": data.get("job_id"),
            "company_id": data.get("company_id"),
            "role_title": data["role_title"],
            "company_name": data["company_name"],
            "status": status_val,
            "match_score": int(data.get("match_score", 0)),
            "applied_date": data.get("applied_date") or (today if status_val != "Saved" else None),
            "last_contact_date": data.get("last_contact_date"),
            "next_action": data.get("next_action") or "Tailor resume and apply",
            "next_due_date": data.get("next_due_date") or today,
            "application_url": data.get("application_url"),
            "resume_used_id": data.get("resume_used_id"),
            "resume_version_name": data.get("resume_version_name"),
            "notes": data.get("notes", ""),
            "recruiter_name": data.get("recruiter_name"),
            "recruiter_email": data.get("recruiter_email"),
            "assessment_deadline": data.get("assessment_deadline"),
            "interview_scheduled_at": data.get("interview_scheduled_at"),
            "follow_up_date": data.get("follow_up_date"),
        }
        rows = await self._req("POST", "applications", json_body=payload)
        app_id = rows[0]["id"]
        await self._req(
            "POST",
            "application_timeline",
            json_body={
                "application_id": app_id,
                "label": f"Added as {status_val}",
                "to_status": status_val,
                "event_date": today,
            },
        )
        return (await self.get_application(user_id, app_id))  # type: ignore[return-value]

    async def update_application(self, user_id: str, app_id: str, patch: dict[str, Any]) -> Optional[dict[str, Any]]:
        current = await self.get_application(user_id, app_id)
        if not current:
            return None
        allowed = {
            "role_title", "company_name", "status", "applied_date", "last_contact_date",
            "next_action", "next_due_date", "application_url", "resume_used_id",
            "resume_version_name", "notes", "recruiter_name", "recruiter_email",
            "assessment_deadline", "interview_scheduled_at", "follow_up_date", "salary_offered",
        }
        updates = {k: v for k, v in patch.items() if k in allowed and v is not None}
        if not updates:
            return current
        updates["updated_at"] = _utc_now()
        await self._req(
            "PATCH",
            "applications",
            params={"id": f"eq.{app_id}", "user_id": f"eq.{user_id}"},
            json_body=updates,
        )
        if "status" in updates and updates["status"] != current["status"]:
            await self._req(
                "POST",
                "application_timeline",
                json_body={
                    "application_id": app_id,
                    "label": f"Moved to {updates['status']}",
                    "from_status": current["status"],
                    "to_status": updates["status"],
                    "event_date": _today_iso(),
                },
            )
        return await self.get_application(user_id, app_id)

    async def delete_application(self, user_id: str, app_id: str) -> bool:
        rows = await self._req(
            "DELETE",
            "applications",
            params={"id": f"eq.{app_id}", "user_id": f"eq.{user_id}"},
        )
        return bool(rows)

    # -- Interviews ----------------------------------------------------------
    async def list_interviews(self, user_id: str) -> list[dict[str, Any]]:
        return await self._req(
            "GET",
            "interviews",
            params={"user_id": f"eq.{user_id}", "order": "interview_date.asc"},
        )

    async def create_interview(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        rows = await self._req(
            "POST",
            "interviews",
            json_body={
                "user_id": user_id,
                "application_id": data["application_id"],
                "company_name": data["company_name"],
                "role_title": data["role_title"],
                "round": data["round"],
                "interview_date": data["interview_date"],
                "interview_time": data["interview_time"],
                "time_zone": data.get("time_zone", "Asia/Kolkata"),
                "format": data.get("format", "Google Meet"),
                "status": data.get("status", "Upcoming"),
                "prep_notes": data.get("prep_notes"),
            },
        )
        return rows[0]

    # -- Emails & OAuth Tokens -----------------------------------------------
    async def list_emails(self, user_id: str) -> list[dict[str, Any]]:
        return await self._req(
            "GET",
            "emails",
            params={"user_id": f"eq.{user_id}", "order": "received_at.desc"},
        )

    async def get_email(self, user_id: str, email_id: str) -> Optional[dict[str, Any]]:
        rows = await self._req(
            "GET",
            "emails",
            params={"id": f"eq.{email_id}", "user_id": f"eq.{user_id}"},
        )
        return rows[0] if rows else None

    async def find_duplicate_email(self, user_id: str, content_hash: Optional[str], external_message_id: Optional[str]) -> Optional[dict[str, Any]]:
        if external_message_id:
            rows = await self._req(
                "GET",
                "emails",
                params={"user_id": f"eq.{user_id}", "external_message_id": f"eq.{external_message_id}", "limit": "1"},
            )
            if rows:
                return rows[0]
        if content_hash:
            rows = await self._req(
                "GET",
                "emails",
                params={"user_id": f"eq.{user_id}", "content_hash": f"eq.{content_hash}", "limit": "1"},
            )
            if rows:
                return rows[0]
        return None

    async def create_email(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        payload = {**data, "user_id": user_id}
        rows = await self._req("POST", "emails", json_body=payload)
        return rows[0]

    async def update_email(self, user_id: str, email_id: str, patch: dict[str, Any]) -> Optional[dict[str, Any]]:
        allowed = {
            "priority", "category", "unread", "reviewed",
            "related_application_id", "proposed_application_id", "confirmation_status",
        }
        updates = {k: v for k, v in patch.items() if k in allowed and v is not None}
        if not updates:
            return await self.get_email(user_id, email_id)
        rows = await self._req(
            "PATCH",
            "emails",
            params={"id": f"eq.{email_id}", "user_id": f"eq.{user_id}"},
            json_body=updates,
        )
        return rows[0] if rows else None

    async def upsert_oauth_token(self, user_id: str, token_data: dict[str, Any]) -> None:
        await self.ensure_profile(user_id, None)
        await self._req(
            "POST",
            "oauth_tokens",
            params={"on_conflict": "user_id"},
            json_body={**token_data, "user_id": user_id, "updated_at": _utc_now()},
            prefer="resolution=merge-duplicates,return=minimal",
        )

    async def get_oauth_token(self, user_id: str) -> Optional[dict[str, Any]]:
        rows = await self._req("GET", "oauth_tokens", params={"user_id": f"eq.{user_id}"})
        return rows[0] if rows else None

    async def delete_oauth_token(self, user_id: str) -> None:
        await self._req("DELETE", "oauth_tokens", params={"user_id": f"eq.{user_id}"})

    # -- Outreach Drafts -----------------------------------------------------
    async def list_outreach_drafts(self, user_id: str) -> list[dict[str, Any]]:
        return await self._req(
            "GET",
            "outreach_drafts",
            params={"user_id": f"eq.{user_id}", "order": "created_at.desc"},
        )

    async def create_outreach_draft(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        rows = await self._req("POST", "outreach_drafts", json_body={**data, "user_id": user_id})
        return rows[0]

    # -- Interview Prep ------------------------------------------------------
    async def create_prep_session(self, user_id: str, session_data: dict[str, Any], items: list[dict[str, Any]]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        s_rows = await self._req(
            "POST",
            "interview_prep_sessions",
            json_body={**session_data, "user_id": user_id},
        )
        sid = s_rows[0]["id"]
        if items:
            item_payloads = [
                {
                    "session_id": sid,
                    "user_id": user_id,
                    "category": it["category"],
                    "difficulty": it.get("difficulty", session_data.get("difficulty", "Mid")),
                    "question": it["question"],
                    "suggested_answer": it["suggested_answer"],
                    "key_points": it.get("key_points", []),
                    "sort_order": idx,
                }
                for idx, it in enumerate(items)
            ]
            await self._req("POST", "interview_prep_items", json_body=item_payloads)
        return (await self.get_prep_session(user_id, sid))  # type: ignore[return-value]

    async def list_prep_sessions(self, user_id: str) -> list[dict[str, Any]]:
        sessions = await self._req(
            "GET",
            "interview_prep_sessions",
            params={"user_id": f"eq.{user_id}", "select": "*,interview_prep_items(*)", "order": "updated_at.desc"},
        )
        for s in sessions:
            items = sorted(s.pop("interview_prep_items", []) or [], key=lambda x: x.get("sort_order", 0))
            s["items"] = items
            s["total_count"] = len(items)
            s["completed_count"] = sum(1 for x in items if x.get("completed"))
        return sessions

    async def get_prep_session(self, user_id: str, session_id: str) -> Optional[dict[str, Any]]:
        rows = await self._req(
            "GET",
            "interview_prep_sessions",
            params={"id": f"eq.{session_id}", "user_id": f"eq.{user_id}", "select": "*,interview_prep_items(*)"},
        )
        if not rows:
            return None
        s = rows[0]
        items = sorted(s.pop("interview_prep_items", []) or [], key=lambda x: x.get("sort_order", 0))
        s["items"] = items
        s["total_count"] = len(items)
        s["completed_count"] = sum(1 for x in items if x.get("completed"))
        return s

    async def update_prep_session(self, user_id: str, session_id: str, patch: dict[str, Any]) -> Optional[dict[str, Any]]:
        updates = {k: v for k, v in patch.items() if k in ("checklist", "notes") and v is not None}
        if updates:
            updates["updated_at"] = _utc_now()
            await self._req(
                "PATCH",
                "interview_prep_sessions",
                params={"id": f"eq.{session_id}", "user_id": f"eq.{user_id}"},
                json_body=updates,
            )
        return await self.get_prep_session(user_id, session_id)

    async def update_prep_item(self, user_id: str, item_id: str, patch: dict[str, Any]) -> Optional[dict[str, Any]]:
        updates = {k: v for k, v in patch.items() if k in ("user_answer", "completed") and v is not None}
        if not updates:
            return None
        updates["updated_at"] = _utc_now()
        rows = await self._req(
            "PATCH",
            "interview_prep_items",
            params={"id": f"eq.{item_id}", "user_id": f"eq.{user_id}"},
            json_body=updates,
        )
        return rows[0] if rows else None

    # -- Notifications -------------------------------------------------------
    async def list_notifications(self, user_id: str) -> list[dict[str, Any]]:
        return await self._req(
            "GET",
            "notifications",
            params={"user_id": f"eq.{user_id}", "order": "created_at.desc"},
        )

    async def create_notification(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        await self.ensure_profile(user_id, None)
        rows = await self._req("POST", "notifications", json_body={**data, "user_id": user_id})
        return rows[0]

    async def mark_notification(self, user_id: str, notif_id: str, read: bool) -> bool:
        rows = await self._req(
            "PATCH",
            "notifications",
            params={"id": f"eq.{notif_id}", "user_id": f"eq.{user_id}"},
            json_body={"read": read},
        )
        return bool(rows)

    async def mark_all_notifications(self, user_id: str) -> int:
        rows = await self._req(
            "PATCH",
            "notifications",
            params={"user_id": f"eq.{user_id}", "read": "eq.false"},
            json_body={"read": True},
        )
        return len(rows or [])
