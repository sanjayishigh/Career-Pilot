# CareerPilot AI — Demonstration Guide

This guide provides a reproducible walkthrough using synthetic candidate resumes and recruiter emails alongside live ATS job feeds.

> **Fixture vs. Live Data Distinction:**
> - **Live Data:** Job listings ingested from verified public ATS boards (Greenhouse, Lever, Ashby, SmartRecruiters) and `BAAI/bge-small-en-v1.5` semantic similarity scores.
> - **Synthetic Test Fixtures:** Sample DOCX/PDF resumes and synthetic recruiter emails used for repeatable classroom/academic evaluation.

---

## 1. Prerequisites & External Keys

1. Copy `.env.example` → `.env.local` and configure an active Supabase project (`VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`).
2. Copy `backend\.env.example` → `backend\.env` and configure:
   - `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SERVICE_ROLE_KEY` (or `STORAGE_BACKEND=sqlite` + `SUPABASE_JWT_SECRET` for isolated local demo)
   - `GEMINI_API_KEY` (required for live Email Intelligence, Outreach generation, and Interview Prep generation)
3. Apply `supabase/migrations/001` through `004` in Supabase SQL Editor.

---

## 2. Startup Commands (Windows PowerShell)

**Terminal 1 — Backend:**
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — Frontend:**
```powershell
npm.cmd run dev
```

Verify health & diagnostics:
- Frontend: `http://localhost:5173`
- Backend Health: `http://127.0.0.1:8000/api/v1/health`
- Supabase DNS/Auth Check: `http://127.0.0.1:8000/api/v1/diagnostics/supabase`

---

## 3. Reproducible Demo Walkthrough

1. **Authentication (`/signup` & `/login`):**
   - Register a new test user with Full Name, Email, and Password (≥ 8 chars + 1 digit).
   - Automatic provisioning creates `public.profiles` and `public.user_settings` via `handle_new_user()`.
2. **Resume Intelligence (`/app/resume`):**
   - Enter Target Role: `Backend Engineer`.
   - Upload a synthetic PDF or DOCX resume (≤ 10 MB).
   - Inspect parsed contact info, sections, canonical technical skills, skill radar, and the 6-criterion weighted ATS rubric breakdown.
3. **Intelligent Job Discovery (`/app/jobs`):**
   - Click **Sync Live Jobs** to ingest real postings from Greenhouse, Lever, Ashby, and SmartRecruiters and compute `BAAI/bge-small-en-v1.5` embeddings.
   - Filter by `Bengaluru` or `Remote` and inspect a job's 55/25/10/10 hybrid breakdown, matched skills, missing skills, and direct ATS application link.
   - Bookmark a job (**Save**) and click **Add to Tracker**.
4. **Application Tracker (`/app/applications`):**
   - Drag the application card from **Saved** → **Applied** → **Assessment** → **Interviewing**.
   - Open the detail sheet to record recruiter details, notes, and follow-up dates; refresh the browser (`F5`) to confirm persistence.
5. **Recruitment Email Intelligence (`/app/inbox`):**
   - Click **Analyze Email** and paste a synthetic assessment or interview invitation email (including a relative date like *"tomorrow at 11:00 AM IST"*).
   - Review the validated JSON extraction, confirm the proposed stage transition (`Assessment` / `Interviewing`) and interview date, and verify the tracker & upcoming interviews update.
6. **Interview Prep & Unified Dashboard (`/app/interview-prep` & `/app`):**
   - Select the tracked application and difficulty (`Mid`), click **Generate Question Bank**, mark practiced questions, and save notes.
   - Return to `/app` to review live resume ATS score, top job matches, pipeline bar, upcoming interviews, and interview prep progress.
7. **Sign Out & Session Verification:**
   - Sign out from the header account menu and sign back in to confirm full state persistence.

---

## 4. Known Limitations
- **Supabase Project & ISP DNS:** If `VITE_SUPABASE_URL` points to a deleted/NXDOMAIN project or your ISP intercepts `*.supabase.co` UDP DNS, authentication fails with a network diagnostic banner until updated and DNS-over-HTTPS is enabled.
- **Gemini & Gmail OAuth:** Without `GEMINI_API_KEY`, Email Intelligence, Outreach generation, and Interview Prep return `503 Service Unavailable` with setup guidance rather than fabricated outputs. Gmail sync additionally requires Google OAuth Desktop/Web client credentials.
- **GRPO Model Status:** The standalone `ml/grpo/` pipeline is implemented and reward-verified, but its LoRA checkpoint is **untrained** (`ml/grpo/checkpoints/` is empty until `train_grpo.py` is run).
