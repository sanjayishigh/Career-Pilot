import asyncio
import hashlib
import html
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx
from bs4 import BeautifulSoup

from app.core.config import settings
from app.core.logging import logger
from app.db.repository import Repository
from app.services.embeddings import embed_documents_batch
from app.services.skills_taxonomy import extract_experience_years_from_text, extract_skill_names

# Verified public ATS boards prioritizing India engineering hubs & remote-friendly roles
VERIFIED_ATS_SOURCES: List[Dict[str, str]] = [
    # Greenhouse
    {"platform": "greenhouse", "token": "groww", "company": "Groww", "tier": "Unicorn", "industry": "Fintech", "hq": "Bengaluru", "country": "IN", "website": "https://groww.in", "careers": "https://groww.in/careers"},
    {"platform": "greenhouse", "token": "rubrik", "company": "Rubrik", "tier": "MNC_India_GCC", "industry": "Cloud Data Security", "hq": "Palo Alto / Bengaluru", "country": "US", "website": "https://www.rubrik.com", "careers": "https://www.rubrik.com/company/careers"},
    {"platform": "greenhouse", "token": "mongodb", "company": "MongoDB", "tier": "MNC_India_GCC", "industry": "Databases / Cloud", "hq": "New York / Gurugram", "country": "US", "website": "https://www.mongodb.com", "careers": "https://www.mongodb.com/careers"},
    {"platform": "greenhouse", "token": "stripe", "company": "Stripe", "tier": "Global_Remote", "industry": "Fintech Infrastructure", "hq": "San Francisco / Bengaluru", "country": "US", "website": "https://stripe.com", "careers": "https://stripe.com/jobs"},
    {"platform": "greenhouse", "token": "cloudflare", "company": "Cloudflare", "tier": "Global_Remote", "industry": "Cloud & Security", "hq": "San Francisco / Bengaluru", "country": "US", "website": "https://www.cloudflare.com", "careers": "https://www.cloudflare.com/careers/"},
    {"platform": "greenhouse", "token": "databricks", "company": "Databricks", "tier": "MNC_India_GCC", "industry": "Data & AI", "hq": "San Francisco / Bengaluru", "country": "US", "website": "https://www.databricks.com", "careers": "https://www.databricks.com/company/careers"},
    {"platform": "greenhouse", "token": "coinbase", "company": "Coinbase", "tier": "Global_Remote", "industry": "Fintech / Web3", "hq": "Remote / Bengaluru", "country": "US", "website": "https://www.coinbase.com", "careers": "https://www.coinbase.com/careers"},
    {"platform": "greenhouse", "token": "figma", "company": "Figma", "tier": "Global_Remote", "industry": "Design Software", "hq": "San Francisco", "country": "US", "website": "https://www.figma.com", "careers": "https://www.figma.com/careers/"},
    # Lever
    {"platform": "lever", "token": "meesho", "company": "Meesho", "tier": "Unicorn", "industry": "E-commerce", "hq": "Bengaluru", "country": "IN", "website": "https://www.meesho.io", "careers": "https://www.meesho.io/jobs"},
    {"platform": "lever", "token": "zeta", "company": "Zeta", "tier": "Unicorn", "industry": "Banking Tech", "hq": "Bengaluru", "country": "IN", "website": "https://www.zeta.tech", "careers": "https://careers.zeta.tech/"},
    {"platform": "lever", "token": "hevodata", "company": "Hevo Data", "tier": "Startup", "industry": "Data Pipelines", "hq": "Bengaluru", "country": "IN", "website": "https://hevodata.com", "careers": "https://hevodata.com/careers/"},
    # Ashby
    {"platform": "ashby", "token": "supabase", "company": "Supabase", "tier": "Global_Remote", "industry": "Developer Tools / Postgres", "hq": "Remote", "country": "US", "website": "https://supabase.com", "careers": "https://supabase.com/careers"},
    {"platform": "ashby", "token": "linear", "company": "Linear", "tier": "Global_Remote", "industry": "Developer Tools", "hq": "Remote", "country": "US", "website": "https://linear.app", "careers": "https://linear.app/careers"},
    {"platform": "ashby", "token": "posthog", "company": "PostHog", "tier": "Global_Remote", "industry": "Product Analytics", "hq": "Remote", "country": "US", "website": "https://posthog.com", "careers": "https://posthog.com/careers"},
    {"platform": "ashby", "token": "notion", "company": "Notion", "tier": "Global_Remote", "industry": "Productivity / AI", "hq": "San Francisco / Hyderabad", "country": "US", "website": "https://www.notion.so", "careers": "https://www.notion.so/careers"},
    # SmartRecruiters (India postings)
    {"platform": "smartrecruiters", "token": "WesternDigital", "company": "Western Digital", "tier": "MNC_India_GCC", "industry": "Storage & Semiconductors", "hq": "Bengaluru", "country": "IN", "website": "https://www.westerndigital.com", "careers": "https://jobs.westerndigital.com/"},
    {"platform": "smartrecruiters", "token": "BoschGroup", "company": "Bosch Global Software", "tier": "Enterprise_IN", "industry": "Engineering & Mobility", "hq": "Bengaluru", "country": "IN", "website": "https://www.bosch-softwaretechnologies.com", "careers": "https://www.bosch.in/careers/"},
]

INDIA_CITY_STATES: Dict[str, Tuple[str, str]] = {
    "bengaluru": ("Bengaluru", "Karnataka"),
    "bangalore": ("Bengaluru", "Karnataka"),
    "hyderabad": ("Hyderabad", "Telangana"),
    "pune": ("Pune", "Maharashtra"),
    "chennai": ("Chennai", "Tamil Nadu"),
    "mumbai": ("Mumbai", "Maharashtra"),
    "gurugram": ("Gurugram", "Haryana"),
    "gurgaon": ("Gurugram", "Haryana"),
    "noida": ("Noida", "Uttar Pradesh"),
    "new delhi": ("New Delhi", "Delhi"),
    "delhi": ("Delhi NCR", "Delhi"),
    "coimbatore": ("Coimbatore", "Tamil Nadu"),
    "kochi": ("Kochi", "Kerala"),
    "ahmedabad": ("Ahmedabad", "Gujarat"),
    "kolkata": ("Kolkata", "West Bengal"),
}


def _strip_html(raw: str) -> str:
    if not raw:
        return ""
    unescaped = html.unescape(raw)
    soup = BeautifulSoup(unescaped, "html.parser")
    text = soup.get_text(separator="\n")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
    return "\n".join(ln for ln in lines if ln)


def _extract_bullets(text: str, keywords: Tuple[str, ...]) -> List[str]:
    lines = text.split("\n")
    capture = False
    items: List[str] = []
    for ln in lines:
        low = ln.lower().strip(" :")
        if len(low) < 48 and any(k in low for k in keywords):
            capture = True
            continue
        if capture:
            if len(low) < 35 and low.endswith(":"):
                break
            if len(ln) >= 18:
                items.append(ln.lstrip("-*• ").strip())
            if len(items) >= 6:
                break
    return items


def _classify_location(raw_loc: str, remote_flag: bool = False, workplace_type: str = "") -> Dict[str, Any]:
    loc = (raw_loc or "").strip()
    low = loc.lower()
    wp = (workplace_type or "").lower()

    city: Optional[str] = None
    state: Optional[str] = None
    country = "GLOBAL"

    for key, (canon_city, canon_state) in INDIA_CITY_STATES.items():
        if key in low:
            city = canon_city
            state = canon_state
            country = "IN"
            break

    if "india" in low or ", in" in low or "apac" in low:
        country = "IN" if "india" in low or ", in" in low else country

    if "hybrid" in wp or "hybrid" in low:
        work_mode = "Hybrid"
    elif remote_flag or "remote" in wp or "remote" in low or "anywhere" in low:
        work_mode = "Remote"
    else:
        work_mode = "On-site"

    remote_scope = "IN" if country == "IN" else ("GLOBAL" if work_mode == "Remote" else country)
    is_india_relevant = (
        country == "IN"
        or (work_mode == "Remote" and any(k in low for k in ("global", "anywhere", "worldwide", "india", "apac", "remote")))
        or (work_mode == "Remote" and not any(k in low for k in ("us only", "usa only", "amer", "emea", "europe", "uk only", "canada only")))
    )

    return {
        "city": city or (loc.split(",")[0].strip()[:80] if loc else None),
        "state": state,
        "country_code": country,
        "work_mode": work_mode,
        "remote_country_scope": remote_scope,
        "is_india_relevant": is_india_relevant,
    }


def _classify_level_and_type(title: str, commitment: str = "", exp_years: Optional[float] = None) -> Tuple[str, str, float]:
    t = title.lower()
    c = (commitment or "").lower()

    if "intern" in t or "intern" in c:
        emp_type = "Internship"
    elif "contract" in t or "contract" in c:
        emp_type = "Contract"
    elif "part-time" in t or "part time" in c:
        emp_type = "Part-time"
    else:
        emp_type = "Full-time"

    if "intern" in t or "intern" in c:
        level = "Internship"
        yrs = 0.0
    elif any(k in t for k in ("fresher", "new grad", "graduate", "trainee")):
        level = "Fresher"
        yrs = 0.0
    elif any(k in t for k in ("principal", "staff", "distinguished", "director", "vp ", "head of")):
        level = "Lead"
        yrs = exp_years if exp_years is not None else 7.0
    elif any(k in t for k in ("senior", "sr.", "sr ", "iii", "lead")):
        level = "Senior"
        yrs = exp_years if exp_years is not None else 5.0
    elif any(k in t for k in ("junior", "jr.", "jr ", "associate", "entry", "i ")):
        level = "Entry"
        yrs = exp_years if exp_years is not None else 1.0
    else:
        if exp_years is not None:
            if exp_years <= 1:
                level = "Entry"
            elif exp_years <= 4:
                level = "Mid"
            elif exp_years <= 7:
                level = "Senior"
            else:
                level = "Lead"
            yrs = exp_years
        else:
            level = "Mid"
            yrs = 2.0
    return level, emp_type, yrs


def _parse_salary_only_if_present(text: str, comp: Any = None) -> Tuple[Optional[int], Optional[int], str, str, bool]:
    """Never fabricate salaries. Extract only explicitly disclosed figures."""
    if isinstance(comp, dict):
        smin = comp.get("min") or comp.get("minValue")
        smax = comp.get("max") or comp.get("maxValue")
        curr = comp.get("currency") or "USD"
        if smin or smax:
            return (int(smin) if smin else None, int(smax) if smax else None, str(curr)[:3].upper(), "annual", True)

    inr_m = re.search(r"₹\s?(\d{1,2}(?:\.\d)?)\s*(?:-|to|–)\s*₹?\s?(\d{1,2}(?:\.\d)?)\s*LPA", text, re.I)
    if inr_m:
        return int(float(inr_m.group(1)) * 100000), int(float(inr_m.group(2)) * 100000), "INR", "annual", True

    usd_m = re.search(r"\$\s?(\d{2,3})[,.]?(\d{3})?\s*(?:-|to|–)\s*\$\s?(\d{2,3})[,.]?(\d{3})?", text)
    if usd_m:
        lo = int(usd_m.group(1)) * (1000 if not usd_m.group(2) else 1) + (int(usd_m.group(2)) if usd_m.group(2) else 0)
        hi = int(usd_m.group(3)) * (1000 if not usd_m.group(4) else 1) + (int(usd_m.group(4)) if usd_m.group(4) else 0)
        if 30000 <= lo <= 600000 and lo <= hi:
            return lo, hi, "USD", "annual", True

    return None, None, "INR", "annual", False


def _job_hash(company: str, title: str, city: Optional[str]) -> str:
    norm = f"{company.strip().lower()}|{title.strip().lower()}|{(city or '').strip().lower()}"
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:32]


def _normalize_iso(raw_dt: Any) -> str:
    if isinstance(raw_dt, (int, float)):
        return datetime.fromtimestamp(raw_dt / 1000.0, tz=timezone.utc).isoformat()
    if isinstance(raw_dt, str) and raw_dt.strip():
        try:
            return datetime.fromisoformat(raw_dt.replace("Z", "+00:00")).isoformat()
        except Exception:
            pass
    return datetime.now(timezone.utc).isoformat()


async def _fetch_greenhouse(client: httpx.AsyncClient, src: Dict[str, str], company_id: str) -> List[Dict[str, Any]]:
    url = f"https://boards-api.greenhouse.io/v1/boards/{src['token']}/jobs?content=true"
    resp = await client.get(url)
    resp.raise_for_status()
    items = resp.json().get("jobs", [])
    out: List[Dict[str, Any]] = []
    for item in items:
        loc_raw = (item.get("location") or {}).get("name") or ""
        loc = _classify_location(loc_raw)
        if not loc["is_india_relevant"]:
            continue
        desc = _strip_html(item.get("content") or "") or f"{item['title']} at {src['company']} ({loc_raw})."
        exp_yrs = extract_experience_years_from_text(desc)
        level, emp_type, min_yrs = _classify_level_and_type(item["title"], "", exp_yrs)
        smin, smax, curr, period, disclosed = _parse_salary_only_if_present(desc)
        depts = [d.get("name") for d in (item.get("departments") or []) if d.get("name")]
        out.append({
            "company_id": company_id,
            "company_name": src["company"],
            "title": item["title"][:200],
            "department": depts[0][:150] if depts else None,
            "city": loc["city"],
            "state": loc["state"],
            "country_code": loc["country_code"],
            "raw_location": loc_raw[:255],
            "work_mode": loc["work_mode"],
            "remote_country_scope": loc["remote_country_scope"],
            "level": level,
            "employment_type": emp_type,
            "min_experience_years": min_yrs,
            "currency": curr,
            "salary_min": smin,
            "salary_max": smax,
            "salary_period": period,
            "salary_is_disclosed": disclosed,
            "description": desc[:12000],
            "responsibilities": _extract_bullets(desc, ("responsibilities", "what you'll do", "what you will do")),
            "requirements": _extract_bullets(desc, ("requirements", "qualifications", "what we're looking for", "skills")),
            "matched_skills": extract_skill_names(f"{item['title']}\n{desc}"),
            "source": "direct_ats",
            "source_platform": "Greenhouse",
            "source_job_id": str(item["id"]),
            "external_hash": _job_hash(src["company"], item["title"], loc["city"]),
            "apply_url": item["absolute_url"],
            "posted_at": _normalize_iso(item.get("updated_at")),
        })
    return out


async def _fetch_lever(client: httpx.AsyncClient, src: Dict[str, str], company_id: str) -> List[Dict[str, Any]]:
    url = f"https://api.lever.co/v0/postings/{src['token']}?mode=json"
    resp = await client.get(url)
    resp.raise_for_status()
    items = resp.json()
    if not isinstance(items, list):
        return []
    out: List[Dict[str, Any]] = []
    for item in items:
        cats = item.get("categories") or {}
        loc_raw = cats.get("location") or ""
        loc = _classify_location(loc_raw, workplace_type=item.get("workplaceType") or "")
        if not loc["is_india_relevant"]:
            continue
        lists_txt = "\n".join(
            f"{lst.get('text', '')}:\n{_strip_html(lst.get('content', ''))}"
            for lst in (item.get("lists") or [])
        )
        desc = (item.get("descriptionPlain") or "") + ("\n\n" + lists_txt if lists_txt else "")
        desc = desc.strip() or f"{item['text']} at {src['company']}."
        exp_yrs = extract_experience_years_from_text(desc)
        level, emp_type, min_yrs = _classify_level_and_type(item["text"], cats.get("commitment") or "", exp_yrs)
        smin, smax, curr, period, disclosed = _parse_salary_only_if_present(desc, item.get("salaryRange"))
        out.append({
            "company_id": company_id,
            "company_name": src["company"],
            "title": item["text"][:200],
            "department": (cats.get("department") or cats.get("team") or "")[:150] or None,
            "city": loc["city"],
            "state": loc["state"],
            "country_code": loc["country_code"],
            "raw_location": loc_raw[:255],
            "work_mode": loc["work_mode"],
            "remote_country_scope": loc["remote_country_scope"],
            "level": level,
            "employment_type": emp_type,
            "min_experience_years": min_yrs,
            "currency": curr,
            "salary_min": smin,
            "salary_max": smax,
            "salary_period": period,
            "salary_is_disclosed": disclosed,
            "description": desc[:12000],
            "responsibilities": _extract_bullets(desc, ("responsibilities", "what you'll do", "role")),
            "requirements": _extract_bullets(desc, ("requirements", "qualifications", "what you bring", "must have")),
            "matched_skills": extract_skill_names(f"{item['text']}\n{desc}"),
            "source": "direct_ats",
            "source_platform": "Lever",
            "source_job_id": str(item["id"]),
            "external_hash": _job_hash(src["company"], item["text"], loc["city"]),
            "apply_url": item.get("hostedUrl") or item.get("applyUrl") or src["careers"],
            "posted_at": _normalize_iso(item.get("createdAt")),
        })
    return out


async def _fetch_ashby(client: httpx.AsyncClient, src: Dict[str, str], company_id: str) -> List[Dict[str, Any]]:
    url = f"https://api.ashbyhq.com/posting-api/job-board/{src['token']}?includeCompensation=true"
    resp = await client.get(url)
    resp.raise_for_status()
    items = resp.json().get("jobs", [])
    out: List[Dict[str, Any]] = []
    for item in items:
        loc_raw = item.get("location") or ""
        loc = _classify_location(
            loc_raw,
            remote_flag=bool(item.get("isRemote")),
            workplace_type=item.get("workplaceType") or "",
        )
        if not loc["is_india_relevant"]:
            continue
        desc = item.get("descriptionPlain") or _strip_html(item.get("descriptionHtml") or "")
        desc = (desc or f"{item['title']} at {src['company']}").strip()
        exp_yrs = extract_experience_years_from_text(desc)
        level, emp_type, min_yrs = _classify_level_and_type(item["title"], item.get("employmentType") or "", exp_yrs)
        comp = item.get("compensation") or {}
        tiers = comp.get("compensationTiers") or []
        smin, smax, curr, period, disclosed = _parse_salary_only_if_present(desc, tiers[0] if tiers else None)
        out.append({
            "company_id": company_id,
            "company_name": src["company"],
            "title": item["title"][:200],
            "department": (item.get("department") or "")[:150] or None,
            "city": loc["city"],
            "state": loc["state"],
            "country_code": loc["country_code"],
            "raw_location": loc_raw[:255],
            "work_mode": loc["work_mode"],
            "remote_country_scope": loc["remote_country_scope"],
            "level": level,
            "employment_type": emp_type,
            "min_experience_years": min_yrs,
            "currency": curr,
            "salary_min": smin,
            "salary_max": smax,
            "salary_period": period,
            "salary_is_disclosed": disclosed,
            "description": desc[:12000],
            "responsibilities": _extract_bullets(desc, ("responsibilities", "what you'll do", "about the role")),
            "requirements": _extract_bullets(desc, ("requirements", "qualifications", "who you are", "skills")),
            "matched_skills": extract_skill_names(f"{item['title']}\n{desc}"),
            "source": "direct_ats",
            "source_platform": "Ashby",
            "source_job_id": str(item["id"]),
            "external_hash": _job_hash(src["company"], item["title"], loc["city"]),
            "apply_url": item.get("jobUrl") or item.get("applyUrl") or src["careers"],
            "posted_at": _normalize_iso(item.get("publishedAt")),
        })
    return out


async def _fetch_smartrecruiters(client: httpx.AsyncClient, src: Dict[str, str], company_id: str) -> List[Dict[str, Any]]:
    url = f"https://api.smartrecruiters.com/v1/companies/{src['token']}/postings?country=in&limit=25"
    resp = await client.get(url)
    resp.raise_for_status()
    items = resp.json().get("content", [])
    out: List[Dict[str, Any]] = []
    for item in items[:20]:
        loc_obj = item.get("location") or {}
        loc_raw = loc_obj.get("fullLocation") or f"{loc_obj.get('city', '')}, India".strip(", ")
        loc = _classify_location(
            loc_raw,
            remote_flag=bool(loc_obj.get("remote")),
            workplace_type="Hybrid" if loc_obj.get("hybrid") else ("Remote" if loc_obj.get("remote") else "On-site"),
        )
        desc = f"{item['name']} at {src['company']} ({loc_raw})."
        apply_url = f"https://jobs.smartrecruiters.com/{src['token']}/{item['id']}"
        try:
            detail_resp = await client.get(item["ref"], timeout=6.0)
            if detail_resp.status_code == 200:
                detail = detail_resp.json()
                apply_url = detail.get("postingUrl") or apply_url
                sections = ((detail.get("jobAd") or {}).get("sections") or {})
                parts = [
                    _strip_html((sections.get(sec) or {}).get("text") or "")
                    for sec in ("companyDescription", "jobDescription", "qualifications", "additionalInformation")
                ]
                combined = "\n\n".join(p for p in parts if p)
                if combined:
                    desc = combined
        except Exception:
            pass

        exp_yrs = extract_experience_years_from_text(desc)
        emp_label = (item.get("typeOfEmployment") or {}).get("label") or ""
        level, emp_type, min_yrs = _classify_level_and_type(item["name"], emp_label, exp_yrs)
        out.append({
            "company_id": company_id,
            "company_name": src["company"],
            "title": item["name"][:200],
            "department": ((item.get("department") or {}).get("label") or "")[:150] or None,
            "city": loc["city"] or loc_obj.get("city"),
            "state": loc["state"],
            "country_code": "IN",
            "raw_location": loc_raw[:255],
            "work_mode": loc["work_mode"],
            "remote_country_scope": "IN",
            "level": level,
            "employment_type": emp_type,
            "min_experience_years": min_yrs,
            "currency": "INR",
            "salary_min": None,
            "salary_max": None,
            "salary_period": "annual",
            "salary_is_disclosed": False,
            "description": desc[:12000],
            "responsibilities": _extract_bullets(desc, ("responsibilities", "job description")),
            "requirements": _extract_bullets(desc, ("qualifications", "requirements", "skills")),
            "matched_skills": extract_skill_names(f"{item['name']}\n{desc}"),
            "source": "direct_ats",
            "source_platform": "SmartRecruiters",
            "source_job_id": str(item["id"]),
            "external_hash": _job_hash(src["company"], item["name"], loc["city"]),
            "apply_url": apply_url,
            "posted_at": _normalize_iso(item.get("releasedDate")),
        })
    return out


async def ingest_verified_jobs(
    repo: Repository,
    max_sources: Optional[int] = None,
    compute_embeddings: bool = True,
    max_jobs_per_board: int = 20,
) -> Dict[str, Any]:
    """Fetch, normalize, deduplicate, persist, and batch-embed real jobs from verified ATS boards."""
    sources = VERIFIED_ATS_SOURCES[:max_sources] if max_sources else VERIFIED_ATS_SOURCES
    fetched_total = 0
    upserted_total = 0
    deactivated_total = 0
    errors: List[str] = []
    seen_hashes: set[str] = set()

    async with httpx.AsyncClient(timeout=12.0, headers={"User-Agent": "CareerPilotAI/1.0"}) as client:
        for src in sources:
            try:
                company_id = await repo.upsert_company(
                    {
                        "slug": re.sub(r"[^a-z0-9]+", "-", src["company"].lower()).strip("-"),
                        "name": src["company"],
                        "tier": src["tier"],
                        "industry": src["industry"],
                        "size": "Verified ATS employer",
                        "headquarters_city": src["hq"].split("/")[0].strip(),
                        "headquarters_country": src["country"],
                        "india_locations": ["Bengaluru", "Hyderabad", "Pune", "Remote"] if src["country"] == "IN" else ["India / Remote"],
                        "website_url": src["website"],
                        "careers_url": src["careers"],
                        "overview": f"Live job listings sourced directly from {src['company']}'s {src['platform'].title()} ATS board.",
                        "products": [src["industry"]],
                    }
                )
                platform = src["platform"]
                if platform == "greenhouse":
                    jobs = await _fetch_greenhouse(client, src, company_id)
                elif platform == "lever":
                    jobs = await _fetch_lever(client, src, company_id)
                elif platform == "ashby":
                    jobs = await _fetch_ashby(client, src, company_id)
                else:
                    jobs = await _fetch_smartrecruiters(client, src, company_id)

                # Prioritize India-located roles before global remote and cap per-board volume for responsive ingestion
                jobs.sort(key=lambda j: (0 if j.get("country_code") == "IN" else 1, j.get("title", "")))
                jobs = jobs[:max_jobs_per_board]

                fetched_total += len(jobs)
                deduped: List[Dict[str, Any]] = []
                active_ids: set[str] = set()
                for j in jobs:
                    active_ids.add(str(j["source_job_id"]))
                    h = j.get("external_hash") or ""
                    if h and h in seen_hashes:
                        continue
                    seen_hashes.add(h)
                    deduped.append(j)

                if deduped:
                    upserted_total += await repo.upsert_jobs(deduped)
                deactivated_total += await repo.deactivate_missing_board_jobs(
                    platform.title() if platform != "smartrecruiters" else "SmartRecruiters",
                    src["company"],
                    active_ids,
                )
            except Exception as exc:
                msg = f"{src['platform']}:{src['token']} -> {type(exc).__name__}"
                logger.warning("Job ingestion failed for %s", msg)
                errors.append(msg)

    embedded_count = 0
    if compute_embeddings:
        all_jobs = await repo.list_jobs(active_only=True)
        missing_emb = [j for j in all_jobs if not j.get("embedding")]
        if missing_emb:
            texts = [
                f"{j['title']} at {j['company_name']}. Skills: {', '.join(j.get('matched_skills', []))}. {j['description']}"
                for j in missing_emb
            ]
            vectors = await asyncio.to_thread(embed_documents_batch, texts)
            for j, vec in zip(missing_emb, vectors):
                await repo.update_job_embedding(j["id"], vec, settings.EMBEDDING_MODEL)
                embedded_count += 1

    return {
        "sources_checked": len(sources),
        "jobs_fetched": fetched_total,
        "jobs_upserted": upserted_total,
        "jobs_deactivated": deactivated_total,
        "embeddings_generated": embedded_count,
        "errors": errors,
    }
