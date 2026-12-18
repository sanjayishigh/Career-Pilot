# CareerPilot AI

**CareerPilot AI** is an end-to-end, full-stack career management platform that unifies **Resume Intelligence**, **Live ATS Job Discovery & Hybrid Semantic Matching**, **Kanban Application Tracking**, **Recruitment Email Intelligence**, **Contextual Interview Preparation**, and a standalone **GRPO Reinforcement Learning Research Module** (`ml/grpo/`).

---

## How the Project Works (End-to-End Flow)

1. **Authentication & Multi-Tenant Security (`src/lib/auth.tsx` → `backend/app/core/security.py`):**
   - Users sign up or log in via **Supabase Auth (PKCE + JWT)** (`@supabase/supabase-js`).
   - Creating a user triggers `public.handle_new_user()` in PostgreSQL (`supabase/migrations/001` & `004`), automatically creating `public.profiles` and `public.user_settings`.
   - Every frontend API request goes through `src/lib/api.ts`, attaching `Authorization: Bearer <jwt>`. FastAPI validates tokens using Supabase JWKS / HS256 / `/auth/v1/user` and scopes all reads/writes strictly to `user.id` (backed by PostgreSQL Row-Level Security policies in `002_rls_policies.sql`).

2. **Resume Intelligence Pipeline (`backend/app/services/resume_intelligence.py`):**
   - Accepts **PDF** and **DOCX** files up to **10 MB**. Rejects unsupported MIME types (`415`), oversized payloads (`413`), and empty/corrupt/password-protected/image-only files (`422`).
   - **Document Extraction:** Column-aware `pdfminer.six` (`LAParams(boxes_flow=None)`) preserves multi-column reading order; `python-docx` extracts paragraphs and tables; `unicodedata.normalize("NFKC")` sanitizes text.
   - **Structured Parsing & NER:** Regex patterns + `spaCy` (`en_core_web_sm`) + rule-based section headers extract name, email, phone, URLs, education, work experience, internships, projects, certifications, achievements, employment dates, and canonical skills (`skills_taxonomy.py`).
   - **Explainable ATS Heuristic Rubric (`0–100`):**
     $$\text{ATS Score} = 0.25\,K_{\text{keywords}} + 0.20\,T_{\text{skills}} + 0.15\,R_{\text{readability}} + 0.15\,S_{\text{sections}} + 0.15\,E_{\text{experience}} + 0.10\,Q_{\text{quantified}}$$
     Clearly separates **Generic Quality Score** from **Target-Role / Job-Description Compatibility**, and generates evidence-grounded bullet rewrites strictly from accomplishment sections.

3. **Live ATS Job Ingestion & Hybrid Semantic Matching (`job_ingestion.py`, `embeddings.py`, `job_matching.py`):**
   - **Authorized Feeds:** Pulls live open roles from **Greenhouse**, **Lever**, **Ashby**, and **SmartRecruiters** public APIs, strips HTML (`BeautifulSoup4`), extracts canonical skills and disclosed salaries, normalizes India hubs (`Bengaluru`, `Hyderabad`, `Pune`, `Chennai`, `Mumbai`, `Delhi NCR`, `Remote`), and deduplicates via `(source_platform, source_job_id)` and `external_hash`.
   - **Long-Text Chunked Embeddings (`BAAI/bge-small-en-v1.5`):** Splits long resumes/JDs into overlapping **280-word windows (60-word overlap)**, encodes via `sentence-transformers` into 384-dim unit vectors, mean-pools, and L2-normalizes so trailing resume details are never truncated. Job vectors are cached in the database (`vector(384)` / SQLite JSON).
   - **Hybrid Ranking Formula:**
     $$\text{Match Score} = 0.55 \cdot \text{CosineSim}(\mathbf{v}_R, \mathbf{v}_J) + 0.25 \cdot \frac{|K_R \cap K_J|}{|K_J|} + 0.10 \cdot C_{\text{exp}} + 0.10 \cdot C_{\text{loc}}$$
     Returns `match_score`, component sub-scores, `matched_skills`, `missing_skills`, and an explanation (explicitly labeled as a relevance estimate, not hiring odds).

4. **Application Tracking Kanban (`src/routes/app.applications.tsx` → `backend/app/api/applications.py`):**
   - Supports **Saved → Applied → Assessment → Interviewing → Offer** and **Rejected** stages with drag-and-drop transitions, recruiter details, assessment deadlines, interview schedules, follow-up dates, notes, resume linkage, activity logs, and HTTP `409 Conflict` duplicate prevention.

5. **Recruitment Email Intelligence & Contextual Interview Prep (`email_intelligence.py`, `interview_prep.py`):**
   - Wraps untrusted emails in `<untrusted_email>` delimiters to block prompt injections, passes `received_at` for relative date resolution, calls **Google Gemini (`gemini-3.5-flash-lite`)** via server-side `GEMINI_API_KEY` with strict JSON `responseSchema`, strips unsafe `javascript:`/`data:` links, deduplicates via SHA-256/`external_message_id`, and gates ambiguous stage/date updates behind explicit user confirmation.
   - Also supports optional **read-only Gmail OAuth2** (with HMAC state and server-only `oauth_tokens`) and **Contextual Interview Prep** (Technical, Behavioral, Coding, System Design Q&A grounded in your resume, missing skills, and target JD).
   - If `GEMINI_API_KEY` is absent, endpoints fail cleanly with **HTTP 503** instead of fabricating AI outputs.

6. **GRPO Alignment Research Component (`ml/grpo/`):**
   - Offline reinforcement learning pipeline (`Qwen/Qwen2.5-0.5B-Instruct` + PEFT LoRA `r=8` + Hugging Face `TRL GRPOTrainer`) designed to fit 6 GB VRAM.
   - Evaluates 5 deterministic verifiable rewards (`json_validity_reward`, `classification_reward`, `entity_accuracy_reward`, `temporal_and_link_reward`, `hallucination_and_injection_penalty`) over synthetic `train` (80) / `val` (20) / `test` (20) splits. **Checkpoint status: Untrained** (research module is decoupled from runtime).

---

## AI & ML Models Used

| Model / Library | Type & Specs | File Location | Role in CareerPilot AI |
|---|---|---|---|
| `BAAI/bge-small-en-v1.5` | 384-dim Dense Bi-Encoder (`sentence-transformers`) | `backend/app/services/embeddings.py` | Semantic vector encoding & cosine similarity for resumes and jobs |
| `en_core_web_sm` (`spaCy`) | Statistical NER + `pdfminer.six` & `python-docx` | `backend/app/services/resume_intelligence.py` | Layout-aware column extraction, candidate entity parsing & taxonomy matching |
| `gemini-3.5-flash-lite` | Cloud Instruction LLM (`x-goog-api-key` REST) | `backend/app/services/llm_client.py` | Email schema classification/extraction, outreach drafting, contextual interview Q&A |
| `Qwen/Qwen2.5-0.5B-Instruct` + LoRA | Open-Weight SLM + `TRL GRPOTrainer` (`peft`) | `ml/grpo/train_grpo.py`, `ml/grpo/rewards.py` | Research-only RLVR training for structured email JSON *(Untrained)* |

---

## Repository Structure

```text
├── src/                        # React 19 + TanStack Start/Router frontend
│   ├── lib/api.ts              # Central REST client (Bearer JWT -> FastAPI)
│   ├── lib/auth.tsx            # Supabase PKCE AuthProvider & session state
│   └── routes/app.*.tsx        # Authenticated dashboard views inside AppShell
├── backend/                    # FastAPI AI/ML & API server
│   ├── app/api/                # 37 OpenAPI paths across health, resumes, jobs, apps, emails, prep
│   ├── app/services/           # Resume intelligence, BGE embeddings, ATS ingestion, Gemini, interview prep
│   ├── app/db/                 # Dual SupabaseRepository (Postgres/pgvector) & SQLiteRepository fallback
│   └── tests/                  # Pytest API, security, BGE benchmark, 32-email schema & GRPO tests
├── ml/grpo/                    # Standalone GRPO research module (dataset, rewards, baselines, train/eval)
├── supabase/migrations/        # 001_initial_schema .. 004_full_stack_extensions SQL migrations
├── papers/                     # Downloaded 2024-2026 arXiv PDFs referenced in the survey
├── LITERATURE_SURVEY.txt       # Algorithm-to-code mapping + literature review
├── ARCHITECTURE.md             # Technical architecture & formulas
├── TEST_REPORT.md              # Verified build, test & Playwright E2E metrics
└── DEMO_GUIDE.md               # Step-by-step live demo walkthrough
```

---

## Windows Setup & Exact Startup Commands

### 1. Environment Configuration
1. **Frontend (`.env.local`):** Copy `.env.example` → `.env.local` and set `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`, and `VITE_API_BASE_URL=http://127.0.0.1:8000`.
2. **Backend (`backend/.env`):** Copy `backend/.env.example` → `backend/.env` and set `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `GEMINI_API_KEY` (`GEMINI_MODEL="gemini-3.5-flash-lite"`), `FRONTEND_URL="http://localhost:8080"` (or `5173`), and optional `GOOGLE_OAUTH_*`.
   - When `STORAGE_BACKEND="auto"` and `SUPABASE_SERVICE_ROLE_KEY` is empty, the backend automatically persists to local parameterized SQLite (`backend/data/careerpilot.db`) while using Supabase Auth for login/signup.
3. **Database Migrations:** Run `supabase/migrations/001` through `004` in exact order in **Supabase Dashboard → SQL Editor**, and add `http://localhost:8080/auth/callback` and `http://localhost:8080/reset-password` to **Authentication → URL Configuration → Redirect URLs**.

### 2. Install Dependencies

```powershell
# Frontend
npm.cmd install

# Backend
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m spacy download en_core_web_sm
cd ..
```

### 3. Start the Application

**Terminal 1 — Backend (FastAPI):**
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — Frontend (Vite / TanStack Start):**
```powershell
npm.cmd run dev
```

### 4. Tests & Production Build
```powershell
.\backend\.venv\Scripts\pytest.exe backend\tests -v
npx.cmd tsc --noEmit
npm.cmd test -- --run
npm.cmd run build
```

*(For Vercel deployment, set `NITRO_PRESET=vercel` and `VITE_API_BASE_URL` in Vercel project environment variables, host `backend/` separately on a Python host, and add the Vercel URL to `CORS_ORIGINS` and Supabase Redirect URLs.)*
"# Career-Pilot" 
