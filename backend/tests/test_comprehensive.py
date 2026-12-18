import asyncio
import io
import json
import logging
import math
import sys
from pathlib import Path

import docx
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.core.logging import SecretRedactingFilter  # noqa: E402
from app.core.security import AuthenticatedUser, get_current_user  # noqa: E402
from app.db.repository import reset_repository_for_tests  # noqa: E402
from app.db.sqlite_repo import SQLiteRepository  # noqa: E402
from app.main import app  # noqa: E402
from app.services.embeddings import cosine_similarity, embed_document  # noqa: E402
from app.services.job_matching import score_job_for_candidate  # noqa: E402


def _make_standard_pdf(lines: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    y = 750
    for ln in lines:
        c.drawString(50, y, ln)
        y -= 16
        if y < 60:
            c.showPage()
            y = 750
    c.save()
    return buf.getvalue()


def _make_two_column_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.drawString(40, 760, "Ananya Deshmukh")
    c.drawString(40, 744, "ananya.d@example.in | +91 9811122233")
    left = [
        "Skills",
        "Python, FastAPI, PostgreSQL",
        "React, TypeScript, Docker",
        "Education",
        "B.Tech CS | IIIT Hyderabad",
        "2019 - 2023",
    ]
    right = [
        "Experience",
        "Backend Engineer | Sahyadri Pay | 2023 - Present",
        "- Built REST APIs handling 30k req/s with 35% lower p99 latency.",
        "Projects",
        "QueryLens",
        "- Semantic search with pgvector and PyTorch.",
    ]
    y = 700
    for ln in left:
        c.drawString(40, y, ln)
        y -= 18
    y = 700
    for ln in right:
        c.drawString(320, y, ln)
        y -= 18
    c.save()
    return buf.getvalue()


def _make_image_only_pdf() -> bytes:
    img_buf = io.BytesIO()
    Image.new("RGB", (200, 100), color=(240, 240, 240)).save(img_buf, format="PNG")
    img_buf.seek(0)
    pdf_buf = io.BytesIO()
    c = canvas.Canvas(pdf_buf, pagesize=letter)
    c.drawImage(ImageReader(img_buf), 100, 500, width=200, height=100)
    c.save()
    return pdf_buf.getvalue()


def _make_password_pdf() -> bytes:
    raw = _make_standard_pdf(["Locked Resume", "Python FastAPI Engineer"])
    reader = PdfReader(io.BytesIO(raw))
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.encrypt("secret123")
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _make_docx(paragraphs: list[str]) -> bytes:
    d = docx.Document()
    for p in paragraphs:
        d.add_paragraph(p)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


@pytest.fixture()
def multi_user_client(tmp_path: Path):
    db_file = tmp_path / "qa.db"
    up_dir = tmp_path / "uploads"
    repo = SQLiteRepository(db_path=str(db_file), upload_dir=str(up_dir))
    reset_repository_for_tests(repo)

    state = {"user": AuthenticatedUser(id="user-a", email="usera@example.in", token="tok-a")}

    async def override_user() -> AuthenticatedUser:
        return state["user"]

    app.dependency_overrides[get_current_user] = override_user
    with TestClient(app) as tc:
        yield tc, repo, state, db_file, up_dir
    app.dependency_overrides.clear()
    reset_repository_for_tests(None)


# ---------------------------------------------------------------------------
# Section 4: Comprehensive Resume Intelligence (11+ cases)
# ---------------------------------------------------------------------------
def test_resume_intelligence_all_document_cases(multi_user_client):
    tc, _repo, _state, _db, _up = multi_user_client

    # 1. Standard PDF
    std_pdf = _make_standard_pdf([
        "Vikram Menon",
        "vikram.menon@example.in | +91 9845012345 | github.com/vikramm",
        "Summary",
        "Backend engineer experienced in Python, FastAPI, PostgreSQL, and Docker.",
        "Experience",
        "Software Engineer | Kaveri Systems | Jan 2023 - Present",
        "- Reduced API p95 latency by 45% across 20k requests/day.",
        "Education",
        "B.E. Computer Science | RVCE Bengaluru | 2019 - 2023",
        "Skills",
        "Python, FastAPI, PostgreSQL, Docker, AWS, Git",
    ])
    r1 = tc.post("/api/v1/resumes/upload", files={"file": ("vikram.pdf", std_pdf, "application/pdf")}, data={"target_role": "Backend Engineer"})
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["parsed_data"]["name"] == "Vikram Menon"
    assert d1["parsed_data"]["email"] == "vikram.menon@example.in"
    assert 0 <= d1["ats_score"] <= 100
    assert d1["job_specific_score"] is not None

    # 2. Multi-column PDF
    mc_pdf = _make_two_column_pdf()
    r2 = tc.post("/api/v1/resumes/upload", files={"file": ("multicolumn.pdf", mc_pdf, "application/pdf")})
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["parsed_data"]["name"] == "Ananya Deshmukh"
    skills2 = {s["name"] for s in d2["parsed_data"]["technical_skills"]}
    assert {"Python", "FastAPI", "PostgreSQL", "React", "TypeScript", "Docker"}.issubset(skills2)

    # 3. DOCX with projects and internships
    docx_intern = _make_docx([
        "Meera Iyer",
        "meera@example.in | linkedin.com/in/meera-iyer",
        "Internships",
        "SWE Intern at IndusPay (May 2025 - Aug 2025)",
        "- Built React dashboard components and Pytest API suites reducing bugs by 30%.",
        "Projects",
        "ResumeMatcher",
        "- Built semantic search using Python, Hugging Face, and PostgreSQL.",
        "Education",
        "B.Tech IT | NIT Trichy | 2022 - 2026",
        "Skills",
        "Python, React, TypeScript, PostgreSQL, Pytest",
    ])
    r3 = tc.post("/api/v1/resumes/upload", files={"file": ("meera.docx", docx_intern, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
    assert r3.status_code == 200
    d3 = r3.json()
    assert len(d3["parsed_data"]["internships"]) >= 1
    assert len(d3["parsed_data"]["projects"]) >= 1

    # 4. Resume without work experience
    no_exp = _make_docx([
        "Karthik Rao",
        "karthik@example.in",
        "Education",
        "B.Tech ECE | VIT Vellore | 2022 - 2026",
        "Projects",
        "CampusHub",
        "- Built TypeScript and React portal serving 1500+ students.",
        "Skills",
        "TypeScript, React, Node.js, MongoDB",
    ])
    r4 = tc.post("/api/v1/resumes/upload", files={"file": ("fresher.docx", no_exp, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
    assert r4.status_code == 200
    d4 = r4.json()
    assert len(d4["parsed_data"]["experience"]) == 0
    assert 0 <= d4["ats_score"] <= 100

    # 5. Resume missing contact info (must NOT invent email/phone or treat section headers as name)
    no_contact = _make_docx([
        "Skills",
        "Python, FastAPI, Docker, SQL, Git",
        "Projects",
        "LogStream",
        "- Processed 10k events/sec using Python and Kafka.",
    ])
    r5 = tc.post("/api/v1/resumes/upload", files={"file": ("nocontact.docx", no_contact, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
    assert r5.status_code == 200
    d5 = r5.json()
    assert d5["parsed_data"]["email"] is None
    assert d5["parsed_data"]["phone"] is None
    assert d5["parsed_data"]["name"] is None

    # 6. Empty document
    assert tc.post("/api/v1/resumes/upload", files={"file": ("empty.pdf", b"", "application/pdf")}).status_code == 422

    # 7. Corrupted document
    assert tc.post("/api/v1/resumes/upload", files={"file": ("bad.docx", b"not-a-zip", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}).status_code == 422

    # 8. Unsupported file type
    assert tc.post("/api/v1/resumes/upload", files={"file": ("malware.exe", b"MZ...", "application/octet-stream")}).status_code == 415

    # 9. File exceeding 10 MB upload limit
    too_big = b"x" * (10 * 1024 * 1024 + 1024)
    assert tc.post("/api/v1/resumes/upload", files={"file": ("huge.pdf", too_big, "application/pdf")}).status_code == 413

    # 10. Image-only scanned PDF
    img_pdf = _make_image_only_pdf()
    r_img = tc.post("/api/v1/resumes/upload", files={"file": ("scan.pdf", img_pdf, "application/pdf")})
    assert r_img.status_code == 422
    assert "image-only" in r_img.json()["detail"].lower()

    # 11. Password-protected PDF
    pw_pdf = _make_password_pdf()
    r_pw = tc.post("/api/v1/resumes/upload", files={"file": ("locked.pdf", pw_pdf, "application/pdf")})
    assert r_pw.status_code == 422
    assert "password" in r_pw.json()["detail"].lower()

    # 12. Fresher resume with bulleted Education schools & Title-Case Project names must NOT pollute bullet rewrites
    fresher_bullets_pdf = _make_standard_pdf([
        "Sanjay Kumar",
        "sanjay@example.in | +91 9845000000",
        "Education",
        "- RV College of Engineering",
        "- St. Joseph's High School",
        "Projects",
        "- Automated Speech Recognition for Dysarthria",
        "- Automated acoustic training pipeline using PyTorch and Whisper",
        "- Worked on FastAPI inference server deployed with Docker",
        "Skills",
        "Python, PyTorch, FastAPI, Docker, SQL",
    ])
    r12 = tc.post("/api/v1/resumes/upload", files={"file": ("sanjay.pdf", fresher_bullets_pdf, "application/pdf")})
    assert r12.status_code == 200
    d12 = r12.json()
    rewrites12 = d12["bullet_rewrites"]
    rewrite_befores = [rw["before"] for rw in rewrites12]
    assert not any("College" in b or "School" in b or b == "Automated Speech Recognition for Dysarthria" for b in rewrite_befores)
    assert any("PyTorch" in b or "FastAPI" in b for b in rewrite_befores)
    for rw in rewrites12:
        assert not rw["after"].startswith("Automated Automated")
        assert "rV " not in rw["after"] and "st. " not in rw["after"]

    # Verify job-specific scoring differs across mismatched vs matched target roles and updates in place
    re_backend = tc.post("/api/v1/resumes/reanalyze", json={"target_role": "Backend Engineer", "job_description": "Need Python, Kafka, SQL, Docker"}).json()
    re_frontend = tc.post("/api/v1/resumes/reanalyze", json={"target_role": "Frontend Engineer", "job_description": "Need Angular, GraphQL, Playwright, Design Systems"}).json()
    assert re_backend["ats_score"] > re_frontend["ats_score"]
    assert re_backend["id"] == d12["id"] == re_frontend["id"]

    # Deleting primary resume must clear /resumes/current (must NOT fall back to older non-primary rows)
    del_res = tc.delete(f"/api/v1/resumes/{d12['id']}")
    assert del_res.status_code == 200
    assert tc.get("/api/v1/resumes/current").json() is None


# ---------------------------------------------------------------------------
# Section 5: Semantic Job Matching Benchmark (Precision@5, Recall@5)
# ---------------------------------------------------------------------------
def test_bge_embeddings_formula_and_benchmark():
    # 1. Embedding properties & chunking over long text (>650 words)
    long_head = "Senior Python FastAPI Backend Engineer specializing in PostgreSQL and Docker. " * 25
    long_tail = "Specialized expertise in Kafka distributed event streaming and Kubernetes orchestration."
    v1 = embed_document(long_head + long_tail)
    v2 = embed_document(long_head + long_tail)
    v_tail = embed_document("Kafka distributed event streaming and Kubernetes orchestration")
    assert len(v1) == 384
    assert all(math.isfinite(x) for x in v1)
    assert cosine_similarity(v1, v2) >= 0.999
    # Verify tail was NOT silently truncated away
    assert cosine_similarity(v1, v_tail) > 0.45

    # 2. Labelled 12-job benchmark for Backend/Full-stack Python+React candidate in Bengaluru
    resume_text = (
        "Full-stack Software Engineer with 3 years experience in Python, FastAPI, React, TypeScript, "
        "PostgreSQL, Docker, AWS, and REST APIs. Built microservices and analytics dashboards in Bengaluru."
    )
    resume_doc = {
        "raw_text": resume_text,
        "embedding": embed_document(resume_text),
        "parsed_data": {
            "technical_skills": [{"name": s} for s in ["Python", "FastAPI", "React", "TypeScript", "PostgreSQL", "Docker", "AWS", "REST APIs"]],
            "estimated_years_experience": 3.0,
        },
    }
    settings_doc = {"preferred_locations": ["Bengaluru", "Remote"], "work_modes": ["Hybrid", "Remote"]}

    benchmark_jobs = [
        # 5 relevant jobs (true_rel=True)
        ("j1", "Backend Engineer (Python/FastAPI)", "Bengaluru", "Hybrid", "Mid", 2.0, ["Python", "FastAPI", "PostgreSQL", "Docker"], True),
        ("j2", "Full-stack Engineer (React + Python)", "Bengaluru", "Hybrid", "Mid", 2.0, ["React", "TypeScript", "Python", "PostgreSQL"], True),
        ("j3", "Software Engineer - Platform APIs", "Remote", "Remote", "Mid", 2.0, ["Python", "FastAPI", "AWS", "REST APIs"], True),
        ("j4", "Product Engineer (TypeScript & FastAPI)", "Bengaluru", "Hybrid", "Mid", 3.0, ["TypeScript", "React", "FastAPI", "Docker"], True),
        ("j5", "Python Microservices Engineer", "Remote", "Remote", "Mid", 2.0, ["Python", "PostgreSQL", "Docker", "REST APIs"], True),
        # 7 irrelevant jobs (true_rel=False)
        ("j6", "iOS Swift Mobile Engineer", "Mumbai", "On-site", "Senior", 6.0, ["Swift", "Xcode", "Objective-C"], False),
        ("j7", "SAP ABAP Enterprise Consultant", "Pune", "On-site", "Lead", 8.0, ["SAP", "ABAP", "ERP"], False),
        ("j8", "Embedded C Firmware Engineer", "Chennai", "On-site", "Senior", 5.0, ["C", "RTOS", "CAN"], False),
        ("j9", "Mainframe COBOL Analyst", "Gurugram", "On-site", "Senior", 7.0, ["COBOL", "JCL", "DB2"], False),
        ("j10", "Android Kotlin Developer", "Mumbai", "On-site", "Mid", 3.0, ["Kotlin", "Android", "Jetpack"], False),
        ("j11", "Cybersecurity Penetration Tester", "Delhi", "On-site", "Senior", 5.0, ["Metasploit", "BurpSuite", "Network Security"], False),
        ("j12", "Unity 3D Game Developer", "Pune", "On-site", "Mid", 3.0, ["Unity", "C#", "Shaders"], False),
    ]

    scored = []
    for jid, title, city, mode, lvl, min_y, skills, rel in benchmark_jobs:
        desc = f"{title} in {city} ({mode}). Required skills: {', '.join(skills)}."
        j_doc = {
            "id": jid,
            "title": title,
            "city": city,
            "raw_location": city,
            "country_code": "IN",
            "work_mode": mode,
            "remote_country_scope": "IN",
            "level": lvl,
            "min_experience_years": min_y,
            "matched_skills": skills,
            "embedding": embed_document(desc),
        }
        res = score_job_for_candidate(j_doc, resume_doc, settings_doc)
        # Verify exact 55/25/10/10 formula
        expected_pct = round(
            (0.55 * res["semantic_similarity"] + 0.25 * res["skill_overlap"] + 0.10 * res["experience_compatibility"] + 0.10 * res["location_compatibility"]) * 100
        )
        assert abs(res["match_score"] - expected_pct) <= 1
        assert 0 <= res["match_score"] <= 100
        scored.append((jid, res["match_score"], rel))

    scored.sort(key=lambda x: -x[1])
    top5 = scored[:5]
    hits_at_5 = sum(1 for _, _, rel in top5 if rel)
    precision_at_5 = hits_at_5 / 5.0
    recall_at_5 = hits_at_5 / 5.0
    print(f"\n[BGE Benchmark N=12] Precision@5={precision_at_5:.2f}, Recall@5={recall_at_5:.2f}, Top5={top5}")
    assert precision_at_5 == 1.0
    assert recall_at_5 == 1.0


# ---------------------------------------------------------------------------
# Section 6: Application Lifecycle & Persistence
# ---------------------------------------------------------------------------
def test_application_lifecycle_and_duplicate_handling(multi_user_client):
    tc, _repo, _state, db_file, up_dir = multi_user_client

    # Create
    c1 = tc.post("/api/v1/applications", json={"role_title": "SDE-1", "company_name": "Groww", "status": "Saved"})
    assert c1.status_code == 200
    aid = c1.json()["id"]

    # Duplicate check -> 409 Conflict
    dup = tc.post("/api/v1/applications", json={"role_title": "SDE-1", "company_name": "Groww", "status": "Saved"})
    assert dup.status_code == 409

    # Lifecycle: Saved -> Applied -> Assessment -> Interviewing -> Offer -> Rejected
    for stage in ("Applied", "Assessment", "Interviewing", "Offer", "Rejected"):
        r = tc.patch(f"/api/v1/applications/{aid}", json={"status": stage, "notes": f"Stage {stage}", "recruiter_name": "Priya"})
        assert r.status_code == 200
        assert r.json()["status"] == stage

    # Timeline recorded all transitions (1 create + 5 transitions = 6)
    got = tc.get(f"/api/v1/applications/{aid}").json()
    assert len(got["timeline"]) == 6
    assert got["recruiter_name"] == "Priya"

    # Simulate server restart / page reload against same DB file
    repo2 = SQLiteRepository(db_path=str(db_file), upload_dir=str(up_dir))
    reset_repository_for_tests(repo2)
    persisted = tc.get("/api/v1/applications").json()
    assert len(persisted) == 1 and persisted[0]["id"] == aid

    # Delete
    assert tc.delete(f"/api/v1/applications/{aid}").status_code == 200
    assert tc.get("/api/v1/applications").json() == []


# ---------------------------------------------------------------------------
# Section 10: Security Isolation & Secret Redaction Audit
# ---------------------------------------------------------------------------
def test_two_user_security_isolation_and_secret_redaction(multi_user_client):
    tc, _repo, state, _db, _up = multi_user_client

    # User A creates resume, application, interview, outreach draft
    up = tc.post(
        "/api/v1/resumes/upload",
        files={"file": ("../../evil_name.docx", _make_docx(["User A", "usera@example.in", "Python FastAPI PostgreSQL"]), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert up.status_code == 200
    rid = up.json()["id"]

    app_a = tc.post("/api/v1/applications", json={"role_title": "Backend Engineer", "company_name": "Zeta", "status": "Interviewing"}).json()
    aid = app_a["id"]
    tc.post("/api/v1/interviews", json={"application_id": aid, "company_name": "Zeta", "role_title": "Backend Engineer", "round": "R1", "interview_date": "2026-12-22", "interview_time": "10:00 AM"})
    tc.post("/api/v1/outreach/drafts", json={"recipient_email": "hr@zeta.example", "purpose": "Follow-up", "tone": "Professional", "subject": "Hello", "body": "Hi team", "rationale": [], "status": "Draft"})

    # Switch to User B: verify zero cross-tenant access
    state["user"] = AuthenticatedUser(id="user-b", email="userb@example.in", token="tok-b")
    assert tc.get("/api/v1/resumes/current").json() is None
    assert tc.delete(f"/api/v1/resumes/{rid}").status_code == 404
    assert tc.get("/api/v1/applications").json() == []
    assert tc.get(f"/api/v1/applications/{aid}").status_code == 404
    assert tc.patch(f"/api/v1/applications/{aid}", json={"status": "Offer"}).status_code == 404
    assert tc.delete(f"/api/v1/applications/{aid}").status_code == 404
    assert tc.get("/api/v1/interviews").json() == []
    assert tc.get("/api/v1/emails").json() == []
    assert tc.get("/api/v1/outreach/drafts").json() == []
    assert tc.get("/api/v1/interview-prep/sessions").json() == []

    # Secret redaction filter check
    flt = SecretRedactingFilter()
    rec = logging.LogRecord("test", logging.INFO, "", 0, "Header Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.secret token=AIzaSyDummySecretKey123", None, None)
    flt.filter(rec)
    assert "eyJhbGciOiJIUzI1NiJ9" not in rec.msg
    assert "AIzaSyDummySecretKey123" not in rec.msg
