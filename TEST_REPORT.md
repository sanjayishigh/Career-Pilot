# CareerPilot AI — Verification & Test Report

**Environment:** Windows (PowerShell 5.1), Python 3.10.0 (`backend\.venv`, `pytest 8.4.2`), Node.js / Vite `8.1.5`, CPU-only host (`torch.cuda.is_available() == False`)  
**Persistence & Provider Modes Tested:** Local FastAPI SQLite repository (`STORAGE_BACKEND=sqlite`), local cached Hugging Face `BAAI/bge-small-en-v1.5`, live public ATS feeds (Greenhouse, Lever, Ashby, SmartRecruiters). Hosted Supabase project and Google Gemini live API calls are flagged as external blockers (details below).

---

## 1. Automated Verification Summary

| Check | Command | Outcome | Notes |
|---|---|---|---|
| **TypeScript Typecheck** | `npx.cmd tsc --noEmit` | **PASS** (exit `0`) | Zero type errors across `src/` |
| **ESLint (`src`)** | `npx.cmd eslint src --rule "prettier/prettier: off"` | **PASS** (exit `0`) | `0` errors, `13` `react-refresh/only-export-components` warnings |
| **Frontend Unit Tests** | `npm.cmd test -- --run` | **PASS** (`2` files, `6` tests) | `src/test/auth.test.tsx` (2), `src/test/app-routing.test.tsx` (4) |
| **Frontend Production Build** | `npm.cmd run build` | **PASS** (exit `0`, `927ms`) | Outputs `.output/public` & `.output/server` via Nitro/Vite |
| **Backend Test Suite** | `.\backend\.venv\Scripts\pytest.exe backend\tests -v -s` | **PASS** (`12` passed in `11.07s`) | `test_api.py` (6), `test_comprehensive.py` (4), `test_email_and_grpo_qa.py` (2); LLM calls monkeypatched in unit tests |
| **Live Browser E2E Audit** | `.\backend\.venv\Scripts\python.exe -u playwright_e2e_verify.py` | **PASS** (exit `0`, `1m34s`) | Headless Chromium on live Vite (`5181`) + FastAPI (`8011`), `0` page errors, `0` overflow issues |
| **GRPO Checkpoint Status** | `.\backend\.venv\Scripts\python.exe -m ml.grpo.evaluate` | **UNTRAINED** (`status: "untrained"`) | No LoRA checkpoint at `ml/grpo/checkpoints/grpo_lora`; CPU-only host |
| **Live Gemini LLM Calls** | Tested without `GEMINI_API_KEY` | **BLOCKED (External)** | Intentionally returns HTTP `503` instead of fabricating outputs |
| **Hosted Supabase Auth / DB** | Tested against `.env.local` URL | **BLOCKED (External)** | Authoritative DNS returned `NXDOMAIN` (`Status: 3`) for `ephjjgorvzsguvihyijf.supabase.co` |

---

## 2. Backend & AI Module Test Coverage (`backend/tests/`)

1. **`test_api.py` (6/6 passed)**
   - `/api/v1/health` and unauthenticated `401` rejection across private endpoints.
   - Resume DOCX upload, ATS rubric breakdown validation, and target-role reanalysis.
   - Hybrid job matching (`55/25/10/10`) and cross-tenant isolation.
   - Recruitment email analysis (monkeypatched LLM), prompt-injection resistance, SHA-256/`external_message_id` deduplication, and ambiguous match confirmation.
   - GRPO reward monotonicity checks.
   - Dashboard summary, outreach drafting, and contextual interview prep session persistence (monkeypatched LLM).

2. **`test_comprehensive.py` (4/4 passed)**
   - **11-case Resume Document Matrix:** standard PDF, 2-column PDF, DOCX with internships & projects, no-experience fresher resume, resume missing contact info, empty file (`422`), corrupted file (`422`), unsupported `.exe` (`415`), >10 MB payload (`413`), image-only scanned PDF (`422`), password-protected PDF (`422`).
   - **Semantic Job Matching Benchmark (`BAAI/bge-small-en-v1.5`, synthetic N=12 corpus):**
     - `384`-dimensional finite normalized vectors verified.
     - Observed retrieval metrics on synthetic 12-job benchmark: **`Precision@5 = 1.00`**, **`Recall@5 = 1.00`** (`Top5=[('j2', 94, True), ('j1', 93, True), ('j4', 92, True), ('j3', 90, True), ('j5', 88, True)]`).
     - Limitation: Small controlled synthetic benchmark (12 postings); real-world precision depends on live ATS board variance and candidate skill specificity.
   - **Application Tracking Lifecycle:** `Saved → Applied → Assessment → Interviewing → Offer`, duplicate `job_id` / `(company_name, role_title)` `409 Conflict` handling, activity notes/dates, reload persistence.
   - **Multi-User Security & Log Redaction:** Isolated User A vs. User B authorization checks across resumes, files, applications, emails, and interview prep sessions, plus `SecretRedactingFilter` verification.

3. **`test_email_and_grpo_qa.py` (2/2 passed)**
   - **32 synthetic recruitment email cases:** covers all 8 schema categories, relative dates, ambiguous dates, multiple dates, timezones, missing links, non-recruitment emails, prompt injections, and unsafe `javascript:`/`data:` URL stripping; verifies HTTP `503` when `GEMINI_API_KEY` is unset. (Note: schema/sanitization/guard tests validate deterministic post-processing and error guards; live Gemini accuracy cannot be measured until `GEMINI_API_KEY` is supplied.)
   - **GRPO Dataset & Reward Verification:** confirms disjoint `train.jsonl` (80) / `val.jsonl` (20) / `test.jsonl` (20) splits and strict deterministic reward ordering: `exact=5.60 > incomplete=3.60 > hallucinated=0.05 > invalid=-2.25`.

---

## 3. Live Playwright E2E Browser Verification (`task-544`)

Executed against live FastAPI (`127.0.0.1:8011`) and live Vite dev server (`localhost:5181`) in Playwright Chromium:
- **Public & Auth Guard Checks:** `/`, `/product`, `/privacy`, `/about`, `/login`, `/signup` rendered cleanly (`overflow: false` on all); unauthenticated `/app` redirected to `/login`.
- **Supabase Live Diagnostic Check:** Submitting `/signup` surfaced the real backend/DoH diagnostic (`Authoritative DNS returned NXDOMAIN (Status 3) for 'ephjjgorvzsguvihyijf.supabase.co'`).
- **Authenticated User Journey (HS256 test JWT against live backend):**
  1. `/app` loaded live overview (`h1: "Good morning, Aarav"`).
  2. `/app/resume` uploaded a synthetic `.docx` resume and rendered parsed candidate email & ATS breakdown.
  3. `/app/jobs` ran live ATS sync (`visible_jobs: 88`), bookmarked a live posting (**Save**), and added it to the tracker (**Add to Tracker**).
  4. `/app/applications` verified database persistence across full browser reload (`apps: 1`).
  5. Navigated across `/app/companies`, `/app/inbox`, `/app/outreach`, `/app/interview-prep`, `/app/notifications`, and `/app/settings` (`overflow: false` on all).
  6. Signed out cleanly back to `/`.
- **Observed Errors:** `0` uncaught `page_errors`, `0` horizontal `overflow_issues`.

---

## 4. Known Defects Resolved During Verification

- Fixed `vite.config.ts` (`optimizeDeps.include: ["use-sync-external-store/shim/with-selector"]`) to eliminate a Vite 8 dev hydration `SyntaxError`.
- Fixed Windows path split-module `AuthContext` identity in `src/lib/auth.tsx` (`Symbol.for("careerpilot.auth.context")`) and `src/routes/__root.tsx` (`@/lib/auth`) so `useAuth()` never disconnects across `/src/...` vs `/@fs/...` imports.
- Replaced deprecated `status.HTTP_413_REQUEST_ENTITY_TOO_LARGE` in `backend/app/api/resumes.py` with `413` and added HTTP `409 Conflict` duplicate application handling in `backend/app/api/applications.py`.
- Added client-side `"Saved only"` filter state and `409` feedback in `src/routes/app.jobs.tsx`.
- Hardened `_extract_name` in `backend/app/services/resume_intelligence.py` so section headings/skills are never misclassified as candidate names.
- Updated `eslint.config.js` ignores (`backend`, `ml`, `.wrangler`, `.tanstack`, `src/routeTree.gen.ts`) and refactored `useParallaxLayer` in `src/routes/index.tsx` to satisfy React hooks rules.
