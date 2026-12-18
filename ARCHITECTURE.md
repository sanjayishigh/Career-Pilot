# CareerPilot AI — System Architecture

## 1. High-Level Architecture

CareerPilot AI separates presentation, AI/ML processing, and persistent storage cleanly across three layers:

```
┌─────────────────────────────────────────────────────────────────────────┐
│  Frontend (React 19 + TanStack Start/Router + TanStack Query)           │
│  - Auth via Supabase JS (PKCE + session restoration)                    │
│  - All API requests routed through src/lib/api.ts with Bearer JWT       │
│  - Routes under src/routes/app.*.tsx inside shared AppShell             │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ HTTPS / REST + Bearer JWT
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Backend (Python FastAPI + Pydantic v2 — backend/app/)                  │
│  - Security: Supabase JWKS / HS256 / /auth/v1/user JWT verification     │
│  - Resume Intelligence: pdfminer.six + python-docx + spaCy + Rubric     │
│  - Job Discovery & Matching: Greenhouse/Lever/Ashby/SmartRecruiters +   │
│    BAAI/bge-small-en-v1.5 (384-dim chunked embeddings)                  │
│  - Email & Prep LLM: Google Gemini API (server-side key only)           │
│  - Gmail OAuth2: read-only scope + HMAC state + server-only token table │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ PostgREST / Storage REST / SQL
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Persistence (Supabase PostgreSQL + pgvector + Storage | SQLite Dev)    │
│  - Multi-tenant Row-Level Security (auth.uid() = user_id)               │
│  - Private 'resumes' Storage bucket (10 MB limit, per-user folders)     │
│  - Server-only oauth_tokens table (no client grants)                    │
└─────────────────────────────────────────────────────────────────────────┘

Standalone Research Module: ml/grpo/ (TRL GRPOTrainer + PEFT LoRA, optional)
```

---

## 2. Libraries & AI Models Used

| Component | Libraries & Models | Purpose |
|---|---|---|
| **Web Frontend** | React 19, TanStack Router/Start, TanStack Query v5, Tailwind CSS v4, Radix UI, Recharts, Framer Motion | SSR/SPA shell, client routing, optimistic/cached server queries, charts, animations |
| **Auth Client** | `@supabase/supabase-js` (PKCE) | Signup, login, logout, password reset, email verification callback |
| **API Server** | FastAPI, Uvicorn, Pydantic v2, `httpx`, `PyJWT[crypto]`, `python-multipart` | Validated REST endpoints, JWT verification, async HTTP clients |
| **Document Parsing** | `pdfminer.six` (column-aware `LAParams`), `python-docx`, `spacy` (`en_core_web_sm`) | PDF/DOCX extraction, Unicode `NFKC` sanitization, NER, section detection |
| **Semantic Embeddings** | `sentence-transformers` + `BAAI/bge-small-en-v1.5` (`384-dim`) | Chunked overlapping mean-pooled embeddings & cosine similarity |
| **ATS Ingestion** | `httpx`, `beautifulsoup4` | Live public job feeds (Greenhouse, Lever, Ashby, SmartRecruiters) |
| **LLM Extraction & Prep** | Google Gemini REST API (`gemini-2.5-flash`) | Structured email extraction, outreach drafting, contextual interview prep |
| **GRPO Research** | `transformers`, `trl.GRPOTrainer`, `peft` (LoRA), `datasets`, `accelerate` | Offline alignment research for recruitment email extraction |

---

## 3. Resume Extraction & ATS Scoring Methodology

### Document Processing Pipeline
1. Validates `.pdf` / `.docx` extension and ≤ 10 MB payload.
2. **PDF:** Uses `pdfminer.six` `extract_pages` with `LAParams(boxes_flow=None)` and column-aware sorting (`x0`/`y1` heuristics) to keep 2-column resumes in logical reading order; rejects empty, malformed, password-protected (`PDFPasswordIncorrect`), and image-only scans (< 40 alphanumeric chars).
3. **DOCX:** Extracts paragraphs and table cells via `python-docx`.
4. Sanitizes text (`NFKC` Unicode normalization, bullet standardization) and extracts email, phone, URLs, dates, quantified metrics, `spaCy` `PERSON` name hints (excluding section headers/skills), rule-based sections, and canonical skills.

### Explainable Weighted ATS Rubric (`0–100`)
\[\text{ATS Score} = 0.25 \cdot S_{\text{keywords}} + 0.20 \cdot S_{\text{skills}} + 0.15 \cdot S_{\text{readability}} + 0.15 \cdot S_{\text{sections}} + 0.15 \cdot S_{\text{experience}} + 0.10 \cdot S_{\text{metrics}}\]
- Clearly separates **Generic Quality Score** from **Job-Specific Compatibility Score** (when `target_role` or `job_description` is provided).
- Explicitly labeled as a transparent heuristic readiness estimate, not a proprietary employer ATS score.

---

## 4. Job Ingestion & Hybrid Semantic Matching

### Ingestion
Fetches verified public boards from Greenhouse, Lever, Ashby, and SmartRecruiters (`country=in`), strips HTML, classifies India-first locations (`Bengaluru`, `Hyderabad`, `Pune`, `Chennai`, `Mumbai`, `Delhi NCR`, `Remote`), normalizes levels/employment types, parses disclosed-only salaries, deduplicates via `(source_platform, source_job_id)` and `external_hash`, deactivates missing board postings, and caches 384-dim `BAAI/bge-small-en-v1.5` embeddings in the database.

### Long-Text Embedding & Hybrid Formula
- Long resumes/JDs are split into overlapping 280-word windows (60-word overlap), encoded individually with `normalize_embeddings=True`, mean-pooled, and L2-normalized to 384 dimensions so trailing content is never silently truncated.
- **Hybrid Score:**
  \[\text{Final Score} = 0.55 \cdot \text{CosineSim}(r, j) + 0.25 \cdot \text{SkillOverlap} + 0.10 \cdot \text{ExpCompat} + 0.10 \cdot \text{LocationCompat}\]
- Returned with component breakdown, matched/missing skills, and relevance estimate disclaimer.

---

## 5. Recruitment Email Extraction Pipeline

1. **Untrusted Input Isolation:** Email sender/subject/body are wrapped in `<untrusted_email>` delimiters with explicit instructions to ignore any embedded prompt overrides.
2. **Temporal Grounding:** `received_at` ISO timestamp is passed so relative phrases resolve deterministically.
3. **Validation:** Gemini JSON schema output is validated by Pydantic (`ExtractedEmailSchema`), rejecting unsafe `meeting_link` schemes (`javascript:`, `data:`) and invalid dates.
4. **Deduplication & Confirmation:** Prevents duplicate ingestion via `external_message_id` and SHA-256 `content_hash`. Ambiguous application matches and stage/interview updates enter `confirmation_status = "pending"` for explicit user review.

---

## 6. GRPO Research Component (`ml/grpo/`)

- **Status:** Infrastructure, synthetic dataset (`80 train / 20 val / 20 test`), 5 deterministic reward functions, baseline evaluator, and 6 GB VRAM `TRL GRPOTrainer` + LoRA training script implemented. **Model checkpoint status: Untrained.**
- Reward functions enforce JSON validity, 8-class classification accuracy, entity accuracy, temporal/link accuracy, and explicit penalties for hallucinated non-null values or prompt-injection compliance.

---

## 7. Database Schema & API Summary

- **Migrations:** `001_initial_schema.sql`, `002_rls_policies.sql`, `003_storage_policies.sql`, `004_full_stack_extensions.sql`.
- **Tables (16):** `profiles`, `user_settings`, `companies`, `jobs` (`vector(384)`), `resumes` (`vector(384)`), `user_saved_jobs`, `user_saved_companies`, `applications`, `application_timeline`, `interviews`, `emails`, `oauth_tokens` (server-only), `outreach_drafts`, `notifications`, `interview_prep_sessions`, `interview_prep_items`.
- **API Groups (`/api/v1`):** `/health`, `/diagnostics/supabase`, `/profile`, `/settings`, `/dashboard/summary`, `/resumes/*`, `/jobs/*`, `/companies/*`, `/applications/*`, `/interviews`, `/emails/*`, `/outreach/*`, `/interview-prep/*`, `/notifications/*`.
