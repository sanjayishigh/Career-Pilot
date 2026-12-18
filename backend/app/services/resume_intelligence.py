import io
import re
import unicodedata
import zipfile
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import docx
from fastapi import HTTPException, status
from pdfminer.high_level import extract_pages
from pdfminer.layout import LAParams, LTTextContainer
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfminer.pdfparser import PDFSyntaxError
import spacy

from app.services.embeddings import embed_document
from app.services.skills_taxonomy import (
    compute_skill_coverage,
    extract_experience_years_from_text,
    extract_skill_names,
    extract_soft_skills,
    extract_technical_skills,
)

# Load spaCy model once with safe fallback to blank English pipeline
try:
    _NLP = spacy.load("en_core_web_sm")
except Exception:
    _NLP = spacy.blank("en")


SECTION_ALIASES: Dict[str, List[str]] = {
    "summary": ["summary", "profile", "objective", "about me", "career summary", "professional summary"],
    "experience": ["experience", "work experience", "employment", "professional experience", "work history"],
    "internships": ["internships", "internship experience", "industrial training"],
    "education": ["education", "academic background", "academics", "qualifications", "academic history"],
    "projects": ["projects", "personal projects", "academic projects", "key projects", "selected projects", "technical projects", "research projects"],
    "skills": ["skills", "technical skills", "core competencies", "technologies", "tech stack"],
    "certifications": ["certifications", "certificates", "licenses & certifications", "courses"],
    "achievements": ["achievements", "awards", "honors", "accomplishments", "publications"],
}

ROLE_DEFAULT_KEYWORDS: Dict[str, List[str]] = {
    "software engineer": ["Python", "TypeScript", "JavaScript", "SQL", "PostgreSQL", "Docker", "Git", "REST APIs", "Unit / E2E Testing", "Microservices"],
    "frontend engineer": ["React", "TypeScript", "JavaScript", "Next.js", "Tailwind CSS", "HTML5 / CSS3", "GraphQL", "Playwright", "Vitest / Jest", "Design Systems"],
    "backend engineer": ["Python", "FastAPI", "Node.js", "PostgreSQL", "Redis", "Docker", "Kubernetes", "REST APIs", "Microservices", "SQL"],
    "full-stack engineer": ["React", "TypeScript", "Python", "FastAPI", "Node.js", "PostgreSQL", "Docker", "REST APIs", "AWS", "Git"],
    "ai / ml engineer": ["Python", "PyTorch", "Hugging Face", "Scikit-learn", "LLMs / GenAI", "Pandas", "NumPy", "FastAPI", "Docker", "PostgreSQL"],
    "data engineer": ["Python", "SQL", "PostgreSQL", "Spark", "Kafka", "AWS", "Docker", "Pandas", "NumPy"],
}

ACTION_VERBS = {
    "built", "designed", "implemented", "developed", "architected", "engineered",
    "optimized", "reduced", "increased", "improved", "launched", "deployed",
    "automated", "led", "mentored", "migrated", "integrated", "created",
    "delivered", "scaled", "refactored", "tested", "resolved", "streamlined",
}

DATE_RANGE_RE = re.compile(
    r"\b(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{4})\s*(?:-|–|—|to)\s*(?:Present|Current|Now|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{4})\b",
    re.IGNORECASE,
)

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?91[\s-]?)?[6-9]\d{9}\b|\+?\d{1,3}[\s.-]?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}\b")
URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>()]+|(?:github\.com|linkedin\.com/in)/[A-Za-z0-9_.\-/]+", re.IGNORECASE)
METRIC_RE = re.compile(r"(\d+(?:\.\d+)?\s*%|\d+(?:\.\d+)?x\b|\$\s?\d+|₹\s?\d+|\b\d+(?:\.\d+)?\s*(?:LPA|ms|sec|seconds|k\+|M\+|users|requests|req/s|clinics|engineers|repos|endpoints))", re.IGNORECASE)


def sanitize_text(raw: str) -> str:
    """Apply Unicode NFKC normalization and sanitize control characters while preserving lines."""
    normalized = unicodedata.normalize("NFKC", raw or "")
    normalized = re.sub(r"[\u200b-\u200d\ufeff\x00-\x08\x0b\x0c\x0e-\x1f]", "", normalized)
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"[•▪◦▸►●■]+", "- ", normalized)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in normalized.split("\n")]
    cleaned: List[str] = []
    blank_streak = 0
    for ln in lines:
        if not ln:
            blank_streak += 1
            if blank_streak <= 1:
                cleaned.append("")
        else:
            blank_streak = 0
            cleaned.append(ln)
    return "\n".join(cleaned).strip()


def extract_document_text(file_bytes: bytes, filename: str) -> Tuple[str, Dict[str, Any]]:
    """Extract text and layout metadata from PDF or DOCX; reject empty, corrupt, locked, or image-only PDFs."""
    if not file_bytes or len(file_bytes) == 0:
        raise HTTPException(status_code=422, detail="Uploaded file is empty.")

    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext not in ("pdf", "docx"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only PDF (.pdf) and Word (.docx) resumes are supported.",
        )

    if ext == "pdf":
        try:
            stream = io.BytesIO(file_bytes)
            pages_count = 0
            text_blocks = 0
            page_texts: List[str] = []
            laparams = LAParams(boxes_flow=None, line_margin=0.4, char_margin=2.0)
            for page_layout in extract_pages(stream, laparams=laparams):
                pages_count += 1
                page_width = getattr(page_layout, "width", 612.0) or 612.0
                containers = [
                    el for el in page_layout
                    if isinstance(el, LTTextContainer) and el.get_text().strip()
                ]
                text_blocks += len(containers)
                # Detect true 2-column layout (narrow left/right blocks) so columns are read sequentially
                left_col = [el for el in containers if el.x1 <= page_width * 0.52]
                right_col = [el for el in containers if el.x0 >= page_width * 0.45 and el not in left_col]
                if len(left_col) >= 2 and len(right_col) >= 2 and len(left_col) + len(right_col) >= len(containers) * 0.75:
                    left_sorted = sorted(left_col, key=lambda b: (-round(b.y1, 1), b.x0))
                    right_sorted = sorted(right_col, key=lambda b: (-round(b.y1, 1), b.x0))
                    remaining = [el for el in containers if el not in left_col and el not in right_col]
                    rem_sorted = sorted(remaining, key=lambda b: (-round(b.y1, 1), b.x0))
                    ordered = rem_sorted + left_sorted + right_sorted
                else:
                    ordered = sorted(containers, key=lambda b: (-round(b.y1, 1), b.x0))
                page_texts.append("\n".join(el.get_text().strip() for el in ordered))
            raw_text = "\n".join(page_texts)
        except PDFPasswordIncorrect:
            raise HTTPException(
                status_code=422,
                detail="This PDF is password-protected. Please remove the password and upload again.",
            )
        except (PDFSyntaxError, Exception) as exc:
            raise HTTPException(
                status_code=422,
                detail=f"Unable to read PDF file ({type(exc).__name__}). Ensure it is a valid, uncorrupted PDF.",
            )

        clean = sanitize_text(raw_text)
        alnum_count = sum(1 for ch in clean if ch.isalnum())
        if pages_count > 0 and alnum_count < 40:
            raise HTTPException(
                status_code=422,
                detail="This PDF appears to be an image-only scan with no extractable text. Please upload a text-selectable PDF or DOCX.",
            )
        if alnum_count < 20:
            raise HTTPException(
                status_code=422,
                detail="No meaningful text could be extracted from the uploaded PDF.",
            )
        return clean, {"format": "pdf", "pages": pages_count, "layout_blocks": text_blocks}

    # DOCX
    try:
        doc = docx.Document(io.BytesIO(file_bytes))
        parts: List[str] = []
        for p in doc.paragraphs:
            if p.text.strip():
                parts.append(p.text.strip())
        for tbl in doc.tables:
            for row in tbl.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    parts.append(" | ".join(dict.fromkeys(cells)))
        clean = sanitize_text("\n".join(parts))
    except (zipfile.BadZipFile, Exception) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Unable to read DOCX file ({type(exc).__name__}). Ensure it is a valid Word document.",
        )

    if sum(1 for ch in clean if ch.isalnum()) < 20:
        raise HTTPException(
            status_code=422,
            detail="The uploaded DOCX file contains no readable resume text.",
        )
    return clean, {"format": "docx", "pages": max(1, len(clean) // 2800), "layout_blocks": len(parts)}


def _detect_sections(text: str) -> Dict[str, str]:
    """Rule-based section splitter mapping resume headings to canonical sections."""
    lines = text.split("\n")
    sections: Dict[str, List[str]] = {"header": []}
    current = "header"

    for line in lines:
        stripped = line.strip(" :|-_•\t").lower()
        matched_section: Optional[str] = None
        if 2 <= len(stripped) <= 42 and len(stripped.split()) <= 5:
            for sec_key, aliases in SECTION_ALIASES.items():
                if stripped in aliases or any(stripped == a for a in aliases):
                    matched_section = sec_key
                    break
        if matched_section:
            current = matched_section
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)

    return {k: "\n".join(v).strip() for k, v in sections.items() if "\n".join(v).strip()}


def _extract_name(text: str, email: Optional[str]) -> Optional[str]:
    section_words = {a for aliases in SECTION_ALIASES.values() for a in aliases} | {
        "resume", "curriculum", "vitae", "engineer", "developer", "summary", "profile",
        "technical", "skills", "projects", "education", "experience", "internships",
        "certifications", "achievements", "objective", "contact",
    }
    top_lines = [ln.strip() for ln in text.split("\n")[:8] if ln.strip()]
    for ln in top_lines[:4]:
        if EMAIL_RE.search(ln) or PHONE_RE.search(ln) or URL_RE.search(ln):
            continue
        low = ln.lower().strip(" :|-_")
        if low in section_words or any(w in section_words for w in low.split()):
            continue
        if 2 <= len(ln.split()) <= 4 and re.match(r"^[A-Za-z][A-Za-z .'-]{2,50}$", ln):
            return ln
    doc = _NLP("\n".join(top_lines[:4]))
    for ent in doc.ents:
        cand = ent.text.strip()
        if "\n" in cand or "," in cand:
            continue
        ent_low = cand.lower()
        if ent.label_ == "PERSON" and 2 <= len(cand.split()) <= 4:
            if ent_low in section_words or any(w in section_words for w in ent_low.split()):
                continue
            if extract_skill_names(cand):
                continue
            return cand
    if email:
        local = email.split("@")[0].replace(".", " ").replace("_", " ").strip()
        if local:
            return local.title()
    return None


def _parse_experience_block(block: str, is_internship: bool = False) -> List[Dict[str, Any]]:
    if not block:
        return []
    entries: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None
    for raw_ln in block.split("\n"):
        ln = raw_ln.strip()
        if not ln:
            continue
        is_bullet = ln.startswith(("-", "*"))
        date_match = DATE_RANGE_RE.search(ln)
        if not is_bullet and (date_match or "|" in ln or " at " in ln.lower() or " — " in ln or " - " in ln):
            if current:
                entries.append(current)
            years = date_match.group(0) if date_match else ""
            header = DATE_RANGE_RE.sub("", ln)
            header = re.sub(r"\(\s*\)", "", header).strip(" |,-–—()")
            parts = [p.strip(" ()") for p in re.split(r"\s*[|—]\s*|\s+at\s+", header, maxsplit=1) if p.strip()]
            role = parts[0] if parts else header or ("Intern" if is_internship else "Role")
            company = parts[1] if len(parts) > 1 else "Company not specified"
            current = {
                "company": company[:120],
                "role": role[:120],
                "years": years,
                "is_internship": is_internship or ("intern" in role.lower()),
                "highlights": [],
            }
        elif current is not None:
            bullet_txt = ln.lstrip("-* ").strip()
            if bullet_txt:
                current["highlights"].append(bullet_txt)
        else:
            current = {
                "company": "Experience entry",
                "role": ln[:120],
                "years": "",
                "is_internship": is_internship,
                "highlights": [],
            }
    if current:
        entries.append(current)
    return entries[:8]


def _parse_education_block(block: str) -> List[Dict[str, str]]:
    if not block:
        return []
    entries: List[Dict[str, str]] = []
    lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
    i = 0
    while i < len(lines) and len(entries) < 5:
        ln = lines[i].lstrip("-* ")
        years_m = DATE_RANGE_RE.search(ln) or re.search(r"\b(19|20)\d{2}\b", ln)
        years = years_m.group(0) if years_m else ""
        cleaned = DATE_RANGE_RE.sub("", ln).strip(" |,-–")
        if "|" in cleaned:
            p = [x.strip() for x in cleaned.split("|", 1)]
            entries.append({"degree": p[0], "school": p[1], "years": years})
        elif i + 1 < len(lines) and not DATE_RANGE_RE.search(lines[i + 1]):
            entries.append({"school": cleaned, "degree": lines[i + 1].lstrip("-* "), "years": years})
            i += 1
        else:
            entries.append({"school": cleaned, "degree": cleaned, "years": years})
        i += 1
    return entries


def _parse_projects_block(block: str) -> List[Dict[str, Any]]:
    if not block:
        return []
    projects: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None
    for raw_ln in block.split("\n"):
        ln = raw_ln.strip()
        if not ln:
            continue
        is_bullet = ln.startswith(("-", "*"))
        if not is_bullet and len(ln.split()) <= 10:
            if current:
                projects.append(current)
            name = re.split(r"\s*[|:]\s*", ln, maxsplit=1)[0].strip()
            current = {"name": name[:100], "description": ln, "stack": extract_skill_names(ln)}
        elif current is not None:
            txt = ln.lstrip("-* ").strip()
            if current["description"] == current["name"]:
                current["description"] = txt
            else:
                current["description"] = f"{current['description']} {txt}".strip()
            for sk in extract_skill_names(txt):
                if sk not in current["stack"]:
                    current["stack"].append(sk)
        else:
            projects.append({"name": ln[:60], "description": ln, "stack": extract_skill_names(ln)})
    if current:
        projects.append(current)
    return projects[:6]


def _estimate_years_from_dates(dates: List[str], full_text: str) -> float:
    stated = extract_experience_years_from_text(full_text)
    if stated is not None:
        return stated
    now_year = datetime.now().year
    total_months = 0
    for dr in dates:
        yrs = re.findall(r"\b(19\d{2}|20\d{2})\b", dr)
        if not yrs:
            continue
        start_y = int(yrs[0])
        end_y = now_year if re.search(r"present|current|now", dr, re.I) else (int(yrs[1]) if len(yrs) > 1 else start_y)
        if 1990 <= start_y <= now_year and start_y <= end_y <= now_year + 1:
            total_months += max(3, (end_y - start_y) * 12)
    return round(min(25.0, total_months / 12.0), 1)


_NON_BULLET_INSTITUTION_RE = re.compile(
    r"\b(?:college|university|high\s+school|secondary\s+school|school\s+of|institute\s+of\s+technology|polytechnic|b\.?\s?tech|b\.?\s?e\.?|m\.?\s?tech|bachelor|master|cgpa|sgpa|gpa|sslc|puc|cbse|icse)\b",
    re.IGNORECASE,
)


def _is_accomplishment_bullet(text: str, project_titles: Optional[set[str]] = None) -> bool:
    cleaned = text.strip().rstrip(".")
    if not cleaned or EMAIL_RE.search(cleaned) or PHONE_RE.search(cleaned):
        return False
    if project_titles and cleaned.lower() in project_titles:
        return False
    words = cleaned.split()
    if len(words) < 5:
        return False
    if _NON_BULLET_INSTITUTION_RE.search(cleaned):
        first_word = words[0].lower().strip(",.")
        if first_word not in ACTION_VERBS or len(words) < 8:
            return False
    # Filter out Title-Case project headings / subheadings without a predicate (e.g. "Automated Speech Recognition for Dysarthria")
    long_words = [w for w in words if len(w) > 3]
    if len(words) <= 7 and long_words and not METRIC_RE.search(cleaned):
        cap_long = sum(1 for w in long_words if w[0].isupper())
        if cap_long >= len(long_words) * 0.8:
            return False
    return True


def _safe_lower_first(text: str) -> str:
    if not text or len(text) < 2:
        return text
    if re.match(r"^(?:St|Dr|Mr|Ms|Prof)\.", text):
        return text
    if text[0].isupper() and text[1].islower():
        return text[0].lower() + text[1:]
    return text


def _collect_accomplishment_bullets(
    sections: Dict[str, str],
    exp_entries: List[Dict[str, Any]],
    intern_entries: List[Dict[str, Any]],
    projects: List[Dict[str, Any]],
) -> List[str]:
    project_titles = {str(p.get("name") or "").strip().lower() for p in projects if p.get("name")}
    candidates: List[str] = []
    for item in exp_entries + intern_entries:
        candidates.extend(item.get("highlights", []))
    for sec_key in ("experience", "internships", "projects", "achievements"):
        sec_block = sections.get(sec_key, "")
        if not sec_block:
            continue
        for ln in sec_block.split("\n"):
            stripped = ln.strip()
            if stripped.startswith(("-", "*")):
                candidates.append(stripped.lstrip("-* ").strip())
    seen: set[str] = set()
    result: List[str] = []
    for cand in candidates:
        norm = cand.strip()
        low = norm.lower()
        if not norm or low in seen:
            continue
        if _is_accomplishment_bullet(norm, project_titles):
            seen.add(low)
            result.append(norm)
    return result


def _generate_bullet_rewrites(bullets: List[str], project_titles: Optional[set[str]] = None) -> List[Dict[str, str]]:
    rewrites: List[Dict[str, str]] = []
    for b in bullets:
        if len(rewrites) >= 3:
            break
        if not _is_accomplishment_bullet(b, project_titles):
            continue
        words = b.split()
        has_metric = bool(METRIC_RE.search(b))
        first_word = words[0].lower().strip(",.")
        weak_start = first_word not in ACTION_VERBS
        if not has_metric or weak_start:
            cleaned = re.sub(
                r"^(worked on|responsible for|helped with|assisted in|was involved in|participated in|did)\s+",
                "",
                b,
                flags=re.I,
            ).strip().rstrip(".")
            if weak_start:
                after_body = f"Engineered and delivered {_safe_lower_first(cleaned)}"
            else:
                # Keep original leading action verb without duplicating words[0]
                after_body = cleaned
            after = (
                f"{after_body}, "
                f"quantifying measurable impact (e.g., latency reduction, throughput, or user adoption)."
            )
            reasons = []
            if weak_start:
                reasons.append("Starts with a strong action verb instead of a passive duty phrase.")
            if not has_metric:
                reasons.append("Prompts adding a concrete metric (%, time saved, or scale) for higher ATS & recruiter impact.")
            rewrites.append({"before": b, "after": after, "reason": " ".join(reasons)})
    return rewrites


def _target_keywords(target_role: Optional[str], job_description: Optional[str]) -> Tuple[List[str], str]:
    if job_description and job_description.strip():
        jd_skills = extract_skill_names(job_description)
        jd_words = [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9+#.\-/]{2,}", job_description)]
        freq: Dict[str, int] = {}
        stop = {"with", "and", "for", "the", "you", "will", "our", "are", "that", "this", "have", "from", "your", "team", "work", "experience", "years"}
        for w in jd_words:
            if w not in stop:
                freq[w] = freq.get(w, 0) + 1
        top_terms = [k for k, _ in sorted(freq.items(), key=lambda kv: -kv[1])[:12]]
        combined = list(dict.fromkeys(jd_skills + top_terms))
        return combined[:16], "job_specific"

    if target_role and target_role.strip():
        low = target_role.lower()
        for role_key, kws in ROLE_DEFAULT_KEYWORDS.items():
            if any(part in low for part in role_key.split()):
                return kws, "job_specific"
        return ROLE_DEFAULT_KEYWORDS["software engineer"], "job_specific"

    return ROLE_DEFAULT_KEYWORDS["software engineer"], "generic"


def analyze_extracted_resume_text(
    raw_text: str,
    layout_meta: Dict[str, Any],
    filename: str,
    file_size_bytes: int,
    storage_path: str,
    target_role: Optional[str] = None,
    job_description: Optional[str] = None,
    existing_embedding: Optional[List[float]] = None,
) -> Dict[str, Any]:
    """Run parsing, 6-part ATS rubric, bullet rewrites, and optional embedding over extracted text."""
    sections = _detect_sections(raw_text)

    email_m = EMAIL_RE.search(raw_text)
    phone_m = PHONE_RE.search(raw_text)
    links = list(dict.fromkeys(URL_RE.findall(raw_text)))[:8]
    email = email_m.group(0) if email_m else None
    phone = phone_m.group(0).strip() if phone_m else None
    name = _extract_name(raw_text, email)

    exp_entries = _parse_experience_block(sections.get("experience", ""), is_internship=False)
    intern_entries = _parse_experience_block(sections.get("internships", ""), is_internship=True)
    education = _parse_education_block(sections.get("education", ""))
    projects = _parse_projects_block(sections.get("projects", ""))

    certifications = [
        ln.lstrip("-* ").strip()
        for ln in sections.get("certifications", "").split("\n")
        if ln.strip()
    ][:10]
    achievements = [
        ln.lstrip("-* ").strip()
        for ln in sections.get("achievements", "").split("\n")
        if ln.strip()
    ][:10]

    tech_skills = extract_technical_skills(raw_text)
    soft_skills = extract_soft_skills(raw_text)
    skill_names = [str(s["name"]) for s in tech_skills]
    employment_dates = list(dict.fromkeys(DATE_RANGE_RE.findall(raw_text)))[:12]
    years_exp = _estimate_years_from_dates(employment_dates, raw_text)

    all_bullets = _collect_accomplishment_bullets(sections, exp_entries, intern_entries, projects)
    project_titles = {str(p.get("name") or "").strip().lower() for p in projects if p.get("name")}

    # --- Explainable Weighted ATS Rubric ---
    keywords, kw_mode = _target_keywords(target_role, job_description)
    lower_text = raw_text.lower()
    matched_kw = [kw for kw in keywords if kw.lower() in lower_text or kw in skill_names]
    missing_kw = [kw for kw in keywords if kw not in matched_kw]

    # 1. Keyword coverage (25%)
    kw_score = round(min(100, (len(matched_kw) / max(1, len(keywords))) * 100))
    kw_exp = (
        f"Matched {len(matched_kw)} of {len(keywords)} {'target' if kw_mode == 'job_specific' else 'core engineering'} keywords"
        + (f". Missing: {', '.join(missing_kw[:5])}." if missing_kw else ".")
    )

    # 2. Technical skills (20%)
    skill_score = round(min(100, len(tech_skills) * 9 + (15 if len({s['category'] for s in tech_skills}) >= 3 else 0)))
    skill_exp = f"Detected {len(tech_skills)} canonical technical skills across {len({s['category'] for s in tech_skills})} domains."

    # 3. Readability and layout (15%)
    word_count = len(raw_text.split())
    wc_score = 40 if 250 <= word_count <= 1050 else (25 if 150 <= word_count <= 1400 else 15)
    bullet_bonus = min(30, len(all_bullets) * 4)
    contact_bonus = (15 if email else 0) + (15 if phone or links else 0)
    readability_score = min(100, wc_score + bullet_bonus + contact_bonus)
    readability_exp = f"{word_count} words across {layout_meta.get('pages', 1)} page(s), {len(all_bullets)} structured bullets, and {'complete' if email and (phone or links) else 'partial'} contact metadata."

    # 4. Section completeness (15%)
    core_checks = {
        "Contact info": bool(email or phone),
        "Summary": "summary" in sections,
        "Experience / Internships": bool(exp_entries or intern_entries),
        "Education": bool(education),
        "Projects": bool(projects),
        "Skills": "skills" in sections or len(tech_skills) >= 3,
    }
    present_core = sum(1 for v in core_checks.values() if v)
    missing_sections = [k for k, v in core_checks.items() if not v]
    section_score = round((present_core / len(core_checks)) * 90 + (10 if (certifications or achievements) else 0))
    section_exp = (
        f"{present_core}/{len(core_checks)} core sections detected"
        + (f". Consider adding: {', '.join(missing_sections)}." if missing_sections else " with strong structural completeness.")
    )

    # 5. Experience relevance (15%)
    exp_count = len(exp_entries) + len(intern_entries)
    role_match_hits = 0
    if target_role:
        role_tokens = [t.lower() for t in target_role.split() if len(t) > 2]
        role_match_hits = sum(1 for e in (exp_entries + intern_entries) if any(t in e["role"].lower() for t in role_tokens))
    exp_score = min(100, 25 + exp_count * 20 + min(25, round(years_exp * 6)) + (15 if role_match_hits > 0 else 0))
    exp_exp = (
        f"{len(exp_entries)} work experience and {len(intern_entries)} internship entries (~{years_exp} yrs estimated)"
        + (f", with direct title alignment for '{target_role}'." if target_role and role_match_hits else ".")
    )

    # 6. Quantified achievements (10%)
    quantified_bullets = [b for b in all_bullets if METRIC_RE.search(b)]
    if all_bullets:
        quant_ratio = len(quantified_bullets) / len(all_bullets)
        quant_score = min(100, round(quant_ratio * 130))
    else:
        quant_score = 15 if METRIC_RE.search(raw_text) else 0
    quant_exp = f"{len(quantified_bullets)} of {max(1, len(all_bullets))} bullets include measurable metrics (%, latency, scale, or revenue)."

    breakdown = [
        {
            "key": "keyword_coverage",
            "label": "Keyword coverage",
            "weight": 0.25,
            "score": kw_score,
            "weighted_contribution": round(kw_score * 0.25, 2),
            "explanation": kw_exp,
            "mode": kw_mode,
        },
        {
            "key": "technical_skills",
            "label": "Technical skills",
            "weight": 0.20,
            "score": skill_score,
            "weighted_contribution": round(skill_score * 0.20, 2),
            "explanation": skill_exp,
            "mode": "generic",
        },
        {
            "key": "readability_layout",
            "label": "Readability and layout",
            "weight": 0.15,
            "score": readability_score,
            "weighted_contribution": round(readability_score * 0.15, 2),
            "explanation": readability_exp,
            "mode": "generic",
        },
        {
            "key": "section_completeness",
            "label": "Section completeness",
            "weight": 0.15,
            "score": section_score,
            "weighted_contribution": round(section_score * 0.15, 2),
            "explanation": section_exp,
            "mode": "generic",
        },
        {
            "key": "experience_relevance",
            "label": "Experience relevance",
            "weight": 0.15,
            "score": exp_score,
            "weighted_contribution": round(exp_score * 0.15, 2),
            "explanation": exp_exp,
            "mode": kw_mode,
        },
        {
            "key": "quantified_achievements",
            "label": "Quantified achievements",
            "weight": 0.10,
            "score": quant_score,
            "weighted_contribution": round(quant_score * 0.10, 2),
            "explanation": quant_exp,
            "mode": "generic",
        },
    ]

    ats_score = min(100, max(0, round(sum(c["weighted_contribution"] for c in breakdown))))
    generic_quality_score = round(
        (skill_score * 0.25 + readability_score * 0.25 + section_score * 0.25 + quant_score * 0.25)
    )
    job_specific_score = ats_score if kw_mode == "job_specific" else None

    # Actionable, evidence-backed strengths & improvements
    strengths: List[str] = []
    if len(tech_skills) >= 6:
        strengths.append(f"Strong technical breadth ({len(tech_skills)} recognized skills, led by {', '.join(skill_names[:4])}).")
    if len(quantified_bullets) >= 2:
        strengths.append(f"Uses measurable impact in {len(quantified_bullets)} resume bullets.")
    if present_core >= 5:
        strengths.append("Clear, ATS-parseable section structure covering core candidate sections.")
    if not strengths:
        strengths.append("Cleanly extractable text without image-scan or encoding barriers.")

    improvements: List[str] = []
    if missing_kw:
        improvements.append(f"Incorporate missing role keywords if accurate to your background: {', '.join(missing_kw[:5])}.")
    if len(quantified_bullets) < max(2, len(all_bullets) // 3):
        improvements.append("Add concrete metrics (%, ms latency, users, or scale) to more experience and project bullets.")
    if missing_sections:
        improvements.append(f"Add or clearly label missing sections: {', '.join(missing_sections)}.")
    if not links:
        improvements.append("Include clickable GitHub or LinkedIn links so recruiters can inspect your work.")

    recommended_titles: List[str] = []
    cats = {s["category"] for s in tech_skills}
    if "Frontend" in cats and "Backend" in cats:
        recommended_titles.append("Full-stack Engineer")
    if "Frontend" in cats:
        recommended_titles.append("Frontend Engineer")
    if "Backend" in cats:
        recommended_titles.append("Backend Engineer")
    if "Data & AI" in cats:
        recommended_titles.append("AI / ML Engineer")
    if not recommended_titles:
        recommended_titles = ["Software Engineer"]

    summary_text = sections.get("summary") or (
        f"Candidate with {len(tech_skills)} detected technical skills"
        + (f" and ~{years_exp} years of experience" if years_exp > 0 else "")
        + "."
    )
    headline = (
        f"{recommended_titles[0]} · {years_exp} yrs · {', '.join(skill_names[:3])}"
        if years_exp > 0 and skill_names
        else f"{recommended_titles[0]} · {', '.join(skill_names[:4]) or 'Parsed Resume'}"
    )

    parsed_data = {
        "name": name,
        "email": email,
        "phone": phone,
        "links": links,
        "education": education,
        "experience": exp_entries,
        "internships": intern_entries,
        "projects": projects,
        "technical_skills": tech_skills,
        "soft_skills": soft_skills,
        "certifications": certifications,
        "achievements": achievements,
        "employment_dates": employment_dates,
        "estimated_years_experience": years_exp,
        "detected_sections": list(sections.keys()),
    }

    embedding = existing_embedding if existing_embedding else embed_document(raw_text)

    return {
        "file_name": filename,
        "file_size_bytes": file_size_bytes,
        "storage_path": storage_path,
        "target_role": target_role,
        "headline": headline[:255],
        "summary": summary_text[:1200],
        "raw_text": raw_text,
        "parsed_data": parsed_data,
        "ats_score": ats_score,
        "ats_breakdown": breakdown,
        "compatibility": [
            {"label": c["label"], "score": c["score"], "weight": int(c["weight"] * 100)}
            for c in breakdown
        ],
        "coverage": compute_skill_coverage(tech_skills),
        "strengths": strengths,
        "improvements": improvements,
        "recommendations": improvements,
        "recommended_titles": recommended_titles,
        "bullet_rewrites": _generate_bullet_rewrites(all_bullets, project_titles),
        "analysis_metadata": {
            **layout_meta,
            "word_count": word_count,
            "generic_quality_score": generic_quality_score,
            "job_specific_score": job_specific_score,
            "scoring_mode": kw_mode,
            "ats_disclaimer": "This is an explainable heuristic readiness estimate based on your extracted resume content, not a score from any employer's proprietary ATS.",
        },
        "embedding": embedding,
    }


def analyze_resume_content(
    file_bytes: bytes,
    filename: str,
    storage_path: str,
    target_role: Optional[str] = None,
    job_description: Optional[str] = None,
) -> Dict[str, Any]:
    """Full Resume Intelligence pipeline: extract, parse, score with explainable 6-part ATS rubric, and embed."""
    raw_text, layout_meta = extract_document_text(file_bytes, filename)
    return analyze_extracted_resume_text(
        raw_text=raw_text,
        layout_meta=layout_meta,
        filename=filename,
        file_size_bytes=len(file_bytes),
        storage_path=storage_path,
        target_role=target_role,
        job_description=job_description,
    )
