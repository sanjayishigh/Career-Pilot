-- ============================================================================
-- CAREERPILOT AI — MIGRATION 001: INITIAL SCHEMA (INDIA-FIRST)
-- Description: Sets up extensions, custom enums, 13 domain tables, automated
--              user provisioning trigger on auth.users, backfill, and performance indexes.
-- Target: Fresh PostgreSQL / Supabase project
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. EXTENSIONS
-- ----------------------------------------------------------------------------
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "pg_trgm"; -- Trigram operations for fuzzy job search

-- ----------------------------------------------------------------------------
-- 2. CUSTOM ENUM TYPES (Idempotent)
-- ----------------------------------------------------------------------------
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'work_mode_type') THEN
    CREATE TYPE work_mode_type AS ENUM ('Remote', 'Hybrid', 'On-site');
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'experience_level_type') THEN
    CREATE TYPE experience_level_type AS ENUM (
      'Internship',
      'Fresher',
      'Entry',
      'Mid',
      'Senior',
      'Lead',
      'Executive'
    );
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'employment_type') THEN
    CREATE TYPE employment_type AS ENUM ('Full-time', 'Part-time', 'Contract', 'Internship');
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'salary_period_type') THEN
    CREATE TYPE salary_period_type AS ENUM ('annual', 'monthly', 'hourly');
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'company_tier_type') THEN
    CREATE TYPE company_tier_type AS ENUM (
      'Startup',
      'Mid-market',
      'Unicorn',
      'Enterprise_IN',
      'MNC_India_GCC',
      'Global_Remote'
    );
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'application_status_type') THEN
    CREATE TYPE application_status_type AS ENUM (
      'Saved',
      'Applied',
      'Assessment',
      'Interviewing',
      'Offer',
      'Rejected'
    );
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'email_priority_type') THEN
    CREATE TYPE email_priority_type AS ENUM ('P1', 'P2', 'P3', 'P4', 'P5');
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'email_category_type') THEN
    CREATE TYPE email_category_type AS ENUM (
      'Recruiters',
      'Interview Invitations',
      'Offers',
      'Rejections',
      'Deadlines',
      'General Personal',
      'Other'
    );
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'job_source_type') THEN
    CREATE TYPE job_source_type AS ENUM (
      'direct_ats',
      'company_careers',
      'recruiter_post',
      'job_board_feed',
      'manual_import'
    );
  END IF;
END $$;

-- ----------------------------------------------------------------------------
-- 3. PROFILES TABLE (1:1 extension of auth.users)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.profiles (
  id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  full_name VARCHAR(120) NOT NULL,
  first_name VARCHAR(60) NOT NULL,
  email VARCHAR(255) NOT NULL UNIQUE,
  title VARCHAR(120) DEFAULT 'Software Engineer' NOT NULL,
  phone VARCHAR(20),
  city VARCHAR(80) DEFAULT 'Bengaluru' NOT NULL,
  state VARCHAR(80) DEFAULT 'Karnataka' NOT NULL,
  country_code VARCHAR(2) DEFAULT 'IN' NOT NULL,
  initials VARCHAR(4) DEFAULT 'CP' NOT NULL,
  plan VARCHAR(50) DEFAULT 'Free' NOT NULL,
  avatar_url TEXT,
  preferred_currency VARCHAR(3) DEFAULT 'INR' NOT NULL,
  created_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL,
  updated_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL
);

-- ----------------------------------------------------------------------------
-- 4. USER SETTINGS TABLE (1:1 with Profile)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.user_settings (
  user_id UUID PRIMARY KEY REFERENCES public.profiles(id) ON DELETE CASCADE,
  preferred_titles TEXT[] DEFAULT ARRAY['Software Engineer', 'Full-stack Engineer'] NOT NULL,
  preferred_locations TEXT[] DEFAULT ARRAY['Bengaluru', 'Hyderabad', 'Pune', 'Remote'] NOT NULL,
  work_modes work_mode_type[] DEFAULT ARRAY['Remote', 'Hybrid']::work_mode_type[] NOT NULL,
  min_salary BIGINT DEFAULT 1200000 NOT NULL, -- Default ₹12 LPA
  salary_currency VARCHAR(3) DEFAULT 'INR' NOT NULL,
  email_digest VARCHAR(20) DEFAULT 'Daily' NOT NULL,
  notifications JSONB DEFAULT '{
    "recruiterReplies": true,
    "interviews": true,
    "deadlines": true,
    "followUps": true,
    "statusChanges": true,
    "product": false
  }'::jsonb NOT NULL,
  ai_tone VARCHAR(30) DEFAULT 'Professional' NOT NULL,
  ai_creativity INT DEFAULT 50 NOT NULL,
  require_approval_before_send BOOLEAN DEFAULT true NOT NULL,
  share_anonymized_data BOOLEAN DEFAULT false NOT NULL,
  integrations JSONB DEFAULT '{
    "gmail": false,
    "calendar": false
  }'::jsonb NOT NULL,
  updated_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL
);

-- ----------------------------------------------------------------------------
-- 5. COMPANIES TABLE
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.companies (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  slug VARCHAR(120) NOT NULL UNIQUE,
  name VARCHAR(150) NOT NULL,
  tier company_tier_type DEFAULT 'Startup' NOT NULL,
  industry VARCHAR(100) NOT NULL,
  size VARCHAR(60) NOT NULL,
  headquarters_city VARCHAR(80) NOT NULL,
  headquarters_state VARCHAR(80),
  headquarters_country VARCHAR(2) DEFAULT 'IN' NOT NULL,
  india_locations TEXT[] DEFAULT ARRAY['Bengaluru'] NOT NULL,
  website_url TEXT NOT NULL,
  careers_url TEXT NOT NULL,
  logo_url TEXT,
  overview TEXT NOT NULL,
  products TEXT[] DEFAULT ARRAY[]::text[] NOT NULL,
  role_fit_notes TEXT,
  interview_stages TEXT[] DEFAULT ARRAY['Online Assessment', 'Technical Round 1', 'Technical Round 2', 'Hiring Manager']::text[] NOT NULL,
  reported_topics TEXT[] DEFAULT ARRAY[]::text[] NOT NULL,
  practice_questions TEXT[] DEFAULT ARRAY[]::text[] NOT NULL,
  verified_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL,
  updated_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL
);

-- ----------------------------------------------------------------------------
-- 6. JOBS TABLE (India-first, Extensible)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  company_id UUID REFERENCES public.companies(id) ON DELETE SET NULL,
  company_name VARCHAR(150) NOT NULL,
  title VARCHAR(200) NOT NULL,
  
  -- Geographic Location
  city VARCHAR(80),
  state VARCHAR(80),
  country_code VARCHAR(2) DEFAULT 'IN' NOT NULL,
  work_mode work_mode_type NOT NULL,
  remote_country_scope VARCHAR(10) DEFAULT 'IN', -- 'IN' = remote in India, 'GLOBAL' = anywhere
  
  -- Role Taxonomy
  level experience_level_type NOT NULL,
  employment_type employment_type DEFAULT 'Full-time' NOT NULL,
  min_experience_years NUMERIC(3, 1) DEFAULT 0 NOT NULL,
  max_experience_years NUMERIC(3, 1),
  
  -- Compensation (INR standard with period flexibility)
  currency VARCHAR(3) DEFAULT 'INR' NOT NULL,
  salary_min BIGINT,
  salary_max BIGINT,
  salary_period salary_period_type DEFAULT 'annual' NOT NULL,
  salary_is_disclosed BOOLEAN DEFAULT true NOT NULL,
  
  -- Description & Skills
  description TEXT NOT NULL,
  responsibilities TEXT[] DEFAULT ARRAY[]::text[] NOT NULL,
  requirements TEXT[] DEFAULT ARRAY[]::text[] NOT NULL,
  matched_skills TEXT[] DEFAULT ARRAY[]::text[] NOT NULL,
  
  -- Sourcing, Attribution & Liveness
  source job_source_type DEFAULT 'direct_ats' NOT NULL,
  source_platform VARCHAR(60),                 -- Greenhouse, Lever, Ashby, Workday, etc.
  source_job_id VARCHAR(150),                  -- External ID from origin platform
  apply_url TEXT NOT NULL,                     -- Canonical direct apply link
  posted_at TIMESTAMPTZ NOT NULL,
  indexed_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL,
  expires_at TIMESTAMPTZ,
  last_verified_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL,
  is_active BOOLEAN DEFAULT true NOT NULL,
  
  created_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL,
  updated_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL,

  CONSTRAINT uq_jobs_source_platform_id UNIQUE (source_platform, source_job_id)
);

-- ----------------------------------------------------------------------------
-- 7. RESUMES TABLE
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.resumes (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  file_name VARCHAR(255) NOT NULL,
  file_size_bytes BIGINT NOT NULL,
  storage_path TEXT NOT NULL,
  headline VARCHAR(255),
  summary TEXT,
  parsed_data JSONB NOT NULL,
  ats_score INT CHECK (ats_score >= 0 AND ats_score <= 100),
  strengths TEXT[] DEFAULT ARRAY[]::text[] NOT NULL,
  improvements TEXT[] DEFAULT ARRAY[]::text[] NOT NULL,
  bullet_rewrites JSONB DEFAULT '[]'::jsonb NOT NULL,
  compatibility JSONB DEFAULT '[]'::jsonb NOT NULL,
  coverage JSONB DEFAULT '[]'::jsonb NOT NULL,
  is_primary BOOLEAN DEFAULT true NOT NULL,
  created_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL,
  updated_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL
);

-- ----------------------------------------------------------------------------
-- 8. USER SAVED JOBS & SAVED COMPANIES
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.user_saved_jobs (
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  job_id UUID NOT NULL REFERENCES public.jobs(id) ON DELETE CASCADE,
  saved_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL,
  PRIMARY KEY (user_id, job_id)
);

CREATE TABLE IF NOT EXISTS public.user_saved_companies (
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  company_id UUID NOT NULL REFERENCES public.companies(id) ON DELETE CASCADE,
  saved_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL,
  PRIMARY KEY (user_id, company_id)
);

-- ----------------------------------------------------------------------------
-- 9. APPLICATIONS TABLE & TIMELINE (Kanban Tracker)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.applications (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  job_id UUID REFERENCES public.jobs(id) ON DELETE SET NULL,
  company_id UUID REFERENCES public.companies(id) ON DELETE SET NULL,
  role_title VARCHAR(200) NOT NULL,
  company_name VARCHAR(150) NOT NULL,
  status application_status_type DEFAULT 'Saved' NOT NULL,
  match_score INT DEFAULT 0 NOT NULL,
  applied_date DATE,
  last_contact_date DATE,
  next_action VARCHAR(255) DEFAULT 'Tailor resume and apply' NOT NULL,
  next_due_date DATE,
  application_url TEXT,
  resume_used_id UUID REFERENCES public.resumes(id) ON DELETE SET NULL,
  notes TEXT DEFAULT '' NOT NULL,
  salary_offered BIGINT,
  salary_currency VARCHAR(3) DEFAULT 'INR' NOT NULL,
  created_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL,
  updated_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL
);

CREATE TABLE IF NOT EXISTS public.application_timeline (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  application_id UUID NOT NULL REFERENCES public.applications(id) ON DELETE CASCADE,
  label VARCHAR(255) NOT NULL,
  from_status application_status_type,
  to_status application_status_type,
  event_date DATE DEFAULT CURRENT_DATE NOT NULL,
  created_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL
);

-- ----------------------------------------------------------------------------
-- 10. INTERVIEWS TABLE
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.interviews (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  application_id UUID NOT NULL REFERENCES public.applications(id) ON DELETE CASCADE,
  company_name VARCHAR(150) NOT NULL,
  role_title VARCHAR(200) NOT NULL,
  round VARCHAR(120) NOT NULL,
  interview_date DATE NOT NULL,
  interview_time VARCHAR(50) NOT NULL,
  time_zone VARCHAR(50) DEFAULT 'Asia/Kolkata' NOT NULL,
  format VARCHAR(80) DEFAULT 'Google Meet' NOT NULL,
  status VARCHAR(20) DEFAULT 'Upcoming' NOT NULL,
  prep_notes TEXT,
  created_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL,
  updated_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL
);

-- ----------------------------------------------------------------------------
-- 11. EMAILS TABLE (AI Triage & Classification)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.emails (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  sender_name VARCHAR(150) NOT NULL,
  sender_email VARCHAR(255) NOT NULL,
  organization VARCHAR(150) DEFAULT '' NOT NULL,
  subject TEXT NOT NULL,
  body TEXT NOT NULL,
  summary TEXT NOT NULL,
  received_at TIMESTAMPTZ NOT NULL,
  priority email_priority_type DEFAULT 'P3' NOT NULL,
  category email_category_type DEFAULT 'Other' NOT NULL,
  reply_required BOOLEAN DEFAULT false NOT NULL,
  deadline_date TIMESTAMPTZ,
  detected_intent VARCHAR(255),
  suggested_next_action VARCHAR(255),
  extracted_dates TEXT[] DEFAULT ARRAY[]::text[] NOT NULL,
  related_company_id UUID REFERENCES public.companies(id) ON DELETE SET NULL,
  related_application_id UUID REFERENCES public.applications(id) ON DELETE SET NULL,
  unread BOOLEAN DEFAULT true NOT NULL,
  reviewed BOOLEAN DEFAULT false NOT NULL,
  created_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL
);

-- ----------------------------------------------------------------------------
-- 12. OUTREACH DRAFTS TABLE
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.outreach_drafts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  job_id UUID REFERENCES public.jobs(id) ON DELETE SET NULL,
  recipient_email VARCHAR(255) NOT NULL,
  recipient_name VARCHAR(120),
  purpose VARCHAR(80) NOT NULL,
  tone VARCHAR(40) NOT NULL,
  subject TEXT NOT NULL,
  body TEXT NOT NULL,
  rationale TEXT[] DEFAULT ARRAY[]::text[] NOT NULL,
  status VARCHAR(20) DEFAULT 'Draft' NOT NULL, -- Draft, Approved, Sent
  sent_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL,
  updated_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL
);

-- ----------------------------------------------------------------------------
-- 13. NOTIFICATIONS TABLE
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.notifications (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  type VARCHAR(50) NOT NULL,
  title VARCHAR(255) NOT NULL,
  description TEXT NOT NULL,
  link TEXT NOT NULL,
  read BOOLEAN DEFAULT false NOT NULL,
  created_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL
);

-- ============================================================================
-- AUTOMATED USER PROVISIONING TRIGGER (auth.users -> profiles + user_settings)
-- ============================================================================
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_full_name TEXT;
  v_first_name TEXT;
  v_initials TEXT;
  v_email TEXT;
BEGIN
  v_email := COALESCE(NEW.email, NEW.id::text || '@placeholder.careerpilot.internal');

  -- Extract full name from raw metadata or derive from email
  v_full_name := COALESCE(
    NULLIF(TRIM(NEW.raw_user_meta_data->>'full_name'), ''),
    NULLIF(TRIM(NEW.raw_user_meta_data->>'name'), ''),
    NULLIF(TRIM(split_part(v_email, '@', 1)), ''),
    'CareerPilot User'
  );

  -- Extract first name
  v_first_name := COALESCE(
    NULLIF(TRIM(NEW.raw_user_meta_data->>'first_name'), ''),
    NULLIF(TRIM(split_part(v_full_name, ' ', 1)), ''),
    'User'
  );

  v_initials := COALESCE(NULLIF(UPPER(SUBSTRING(v_first_name FROM 1 FOR 1)), ''), 'U');

  -- 1. Insert Profile
  INSERT INTO public.profiles (
    id,
    email,
    full_name,
    first_name,
    initials,
    city,
    state,
    country_code,
    preferred_currency
  )
  VALUES (
    NEW.id,
    v_email,
    v_full_name,
    v_first_name,
    v_initials,
    'Bengaluru',
    'Karnataka',
    'IN',
    'INR'
  )
  ON CONFLICT (id) DO NOTHING;

  -- 2. Insert Default Settings with India-First defaults
  INSERT INTO public.user_settings (
    user_id,
    preferred_titles,
    preferred_locations,
    salary_currency,
    min_salary
  )
  VALUES (
    NEW.id,
    ARRAY['Software Engineer', 'Full-stack Engineer'],
    ARRAY['Bengaluru', 'Hyderabad', 'Pune', 'Remote'],
    'INR',
    1200000 -- ₹12 LPA default
  )
  ON CONFLICT (user_id) DO NOTHING;

  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- ----------------------------------------------------------------------------
-- BACKFILL EXISTING AUTH USERS (Ensures pre-existing users receive profiles)
-- ----------------------------------------------------------------------------
INSERT INTO public.profiles (
  id,
  email,
  full_name,
  first_name,
  initials,
  city,
  state,
  country_code,
  preferred_currency
)
SELECT
  u.id,
  COALESCE(u.email, u.id::text || '@placeholder.careerpilot.internal'),
  COALESCE(
    NULLIF(TRIM(u.raw_user_meta_data->>'full_name'), ''),
    NULLIF(TRIM(u.raw_user_meta_data->>'name'), ''),
    split_part(u.email, '@', 1),
    'CareerPilot User'
  ),
  COALESCE(
    NULLIF(TRIM(u.raw_user_meta_data->>'first_name'), ''),
    split_part(COALESCE(u.raw_user_meta_data->>'full_name', u.raw_user_meta_data->>'name', split_part(u.email, '@', 1), 'User'), ' ', 1),
    'User'
  ),
  'U',
  'Bengaluru',
  'Karnataka',
  'IN',
  'INR'
FROM auth.users u
ON CONFLICT (id) DO NOTHING;

INSERT INTO public.user_settings (user_id)
SELECT id FROM public.profiles
ON CONFLICT (user_id) DO NOTHING;

-- ============================================================================
-- PERFORMANCE & FILTERING INDEXES
-- ============================================================================
CREATE INDEX IF NOT EXISTS idx_jobs_location_active ON public.jobs (country_code, state, city) WHERE is_active = true;
CREATE INDEX IF NOT EXISTS idx_jobs_mode_active ON public.jobs (work_mode, remote_country_scope) WHERE is_active = true;
CREATE INDEX IF NOT EXISTS idx_jobs_level_exp ON public.jobs (level, min_experience_years, max_experience_years) WHERE is_active = true;
CREATE INDEX IF NOT EXISTS idx_jobs_salary_inr ON public.jobs (currency, salary_min, salary_max) WHERE is_active = true;
CREATE INDEX IF NOT EXISTS idx_jobs_title_trgm ON public.jobs USING gin (title gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_jobs_skills_gin ON public.jobs USING gin (matched_skills);

CREATE INDEX IF NOT EXISTS idx_resumes_user ON public.resumes (user_id);
CREATE INDEX IF NOT EXISTS idx_applications_user_status ON public.applications (user_id, status);
CREATE INDEX IF NOT EXISTS idx_application_timeline_app ON public.application_timeline (application_id);
CREATE INDEX IF NOT EXISTS idx_emails_user_priority ON public.emails (user_id, priority, unread);
CREATE INDEX IF NOT EXISTS idx_interviews_user_date ON public.interviews (user_id, interview_date);
CREATE INDEX IF NOT EXISTS idx_notifications_user_unread ON public.notifications (user_id, read);
CREATE INDEX IF NOT EXISTS idx_saved_jobs_user ON public.user_saved_jobs (user_id);
CREATE INDEX IF NOT EXISTS idx_saved_companies_user ON public.user_saved_companies (user_id);
