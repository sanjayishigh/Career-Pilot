-- ============================================================================
-- CAREERPILOT AI — MIGRATION 004: FULL-STACK EXTENSIONS & SAFE AUTH FIXES
-- Description:
--   1. Enables pgvector for 384-dim BAAI/bge-small-en-v1.5 semantic search
--   2. Hardens public.handle_new_user() against constraint/truncation failures
--   3. Revokes direct client INSERT/DELETE on public.profiles (trigger-managed)
--   4. Updates 'resumes' Storage bucket limit from 5 MB to 10 MB
--   5. Adds ATS breakdown, recommendations, and embeddings to resumes & jobs
--   6. Adds recruiter fields and follow-ups to applications
--   7. Adds email extraction schema, deduplication hashes, and confirmation state
--   8. Creates server-only oauth_tokens table (no client access)
--   9. Creates interview_prep_sessions & interview_prep_items with strict RLS
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. VECTOR EXTENSION (pgvector)
-- ----------------------------------------------------------------------------
CREATE EXTENSION IF NOT EXISTS vector;

-- ----------------------------------------------------------------------------
-- 2. HARDENED USER PROVISIONING TRIGGER
-- ----------------------------------------------------------------------------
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
  v_existing_owner UUID;
BEGIN
  v_email := LOWER(COALESCE(NULLIF(TRIM(NEW.email), ''), NEW.id::text || '@placeholder.careerpilot.internal'));

  v_full_name := LEFT(COALESCE(
    NULLIF(TRIM(NEW.raw_user_meta_data->>'full_name'), ''),
    NULLIF(TRIM(NEW.raw_user_meta_data->>'name'), ''),
    NULLIF(TRIM(split_part(v_email, '@', 1)), ''),
    'CareerPilot User'
  ), 120);

  v_first_name := LEFT(COALESCE(
    NULLIF(TRIM(NEW.raw_user_meta_data->>'first_name'), ''),
    NULLIF(TRIM(split_part(v_full_name, ' ', 1)), ''),
    'User'
  ), 60);

  v_initials := LEFT(COALESCE(
    NULLIF(UPPER(
      SUBSTRING(v_first_name FROM 1 FOR 1) ||
      COALESCE(SUBSTRING(NULLIF(TRIM(split_part(v_full_name, ' ', 2)), '') FROM 1 FOR 1), '')
    ), ''),
    'CP'
  ), 4);

  -- Prevent email unique constraint failure if an orphaned profile without an auth.users parent exists
  SELECT p.id INTO v_existing_owner
  FROM public.profiles p
  WHERE LOWER(p.email) = v_email AND p.id <> NEW.id
  LIMIT 1;

  IF v_existing_owner IS NOT NULL THEN
    IF NOT EXISTS (SELECT 1 FROM auth.users u WHERE u.id = v_existing_owner) THEN
      DELETE FROM public.profiles WHERE id = v_existing_owner;
    ELSE
      v_email := LEFT(NEW.id::text || '+' || v_email, 255);
    END IF;
  END IF;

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
  ON CONFLICT (id) DO UPDATE SET
    email = EXCLUDED.email,
    updated_at = TIMEZONE('utc', NOW());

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
    1200000
  )
  ON CONFLICT (user_id) DO NOTHING;

  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

REVOKE INSERT, DELETE ON public.profiles FROM anon, authenticated;

-- ----------------------------------------------------------------------------
-- 3. UPDATE RESUMES STORAGE BUCKET LIMIT TO 10 MB
-- ----------------------------------------------------------------------------
UPDATE storage.buckets
SET file_size_limit = 10485760
WHERE id = 'resumes';

-- ----------------------------------------------------------------------------
-- 4. EXTEND RESUMES TABLE FOR ATS RUBRIC & EMBEDDINGS
-- ----------------------------------------------------------------------------
ALTER TABLE public.resumes
  ADD COLUMN IF NOT EXISTS target_role VARCHAR(200),
  ADD COLUMN IF NOT EXISTS raw_text TEXT,
  ADD COLUMN IF NOT EXISTS ats_breakdown JSONB DEFAULT '{}'::jsonb NOT NULL,
  ADD COLUMN IF NOT EXISTS recommendations TEXT[] DEFAULT ARRAY[]::text[] NOT NULL,
  ADD COLUMN IF NOT EXISTS recommended_titles TEXT[] DEFAULT ARRAY[]::text[] NOT NULL,
  ADD COLUMN IF NOT EXISTS analysis_metadata JSONB DEFAULT '{}'::jsonb NOT NULL,
  ADD COLUMN IF NOT EXISTS embedding vector(384);

-- ----------------------------------------------------------------------------
-- 5. EXTEND JOBS TABLE FOR INGESTION METADATA & BGE EMBEDDINGS
-- ----------------------------------------------------------------------------
ALTER TABLE public.jobs
  ADD COLUMN IF NOT EXISTS external_hash VARCHAR(64),
  ADD COLUMN IF NOT EXISTS department VARCHAR(150),
  ADD COLUMN IF NOT EXISTS raw_location VARCHAR(255),
  ADD COLUMN IF NOT EXISTS embedding vector(384),
  ADD COLUMN IF NOT EXISTS embedding_model VARCHAR(120),
  ADD COLUMN IF NOT EXISTS embedding_updated_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_jobs_embedding_hnsw
  ON public.jobs USING hnsw (embedding vector_cosine_ops);

CREATE OR REPLACE FUNCTION public.match_jobs_by_embedding(
  query_embedding vector(384),
  match_count INT DEFAULT 50
)
RETURNS TABLE (
  job_id UUID,
  cosine_similarity DOUBLE PRECISION
)
LANGUAGE sql
STABLE
AS $$
  SELECT
    j.id AS job_id,
    1 - (j.embedding <=> query_embedding) AS cosine_similarity
  FROM public.jobs j
  WHERE j.is_active = true AND j.embedding IS NOT NULL
  ORDER BY j.embedding <=> query_embedding
  LIMIT match_count;
$$;

-- ----------------------------------------------------------------------------
-- 6. EXTEND APPLICATIONS TABLE FOR RECRUITER & DEADLINE DETAILS
-- ----------------------------------------------------------------------------
ALTER TABLE public.applications
  ADD COLUMN IF NOT EXISTS recruiter_name VARCHAR(150),
  ADD COLUMN IF NOT EXISTS recruiter_email VARCHAR(255),
  ADD COLUMN IF NOT EXISTS assessment_deadline TIMESTAMPTZ,
  ADD COLUMN IF NOT EXISTS interview_scheduled_at TIMESTAMPTZ,
  ADD COLUMN IF NOT EXISTS follow_up_date DATE,
  ADD COLUMN IF NOT EXISTS resume_version_name VARCHAR(255);

-- ----------------------------------------------------------------------------
-- 7. EXTEND EMAILS TABLE FOR STRUCTURED EXTRACTION & DEDUPLICATION
-- ----------------------------------------------------------------------------
ALTER TABLE public.emails
  ADD COLUMN IF NOT EXISTS external_message_id VARCHAR(255),
  ADD COLUMN IF NOT EXISTS content_hash VARCHAR(64),
  ADD COLUMN IF NOT EXISTS source VARCHAR(30) DEFAULT 'manual' NOT NULL,
  ADD COLUMN IF NOT EXISTS extracted_json JSONB DEFAULT '{}'::jsonb NOT NULL,
  ADD COLUMN IF NOT EXISTS proposed_application_id UUID REFERENCES public.applications(id) ON DELETE SET NULL,
  ADD COLUMN IF NOT EXISTS proposed_stage application_status_type,
  ADD COLUMN IF NOT EXISTS proposed_interview_date DATE,
  ADD COLUMN IF NOT EXISTS proposed_interview_time VARCHAR(50),
  ADD COLUMN IF NOT EXISTS confirmation_status VARCHAR(30) DEFAULT 'none' NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS uq_emails_user_external_id
  ON public.emails (user_id, external_message_id)
  WHERE external_message_id IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS uq_emails_user_content_hash
  ON public.emails (user_id, content_hash)
  WHERE content_hash IS NOT NULL;

-- ----------------------------------------------------------------------------
-- 8. SERVER-ONLY OAUTH TOKENS TABLE (NO CLIENT ACCESS)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.oauth_tokens (
  user_id UUID PRIMARY KEY REFERENCES public.profiles(id) ON DELETE CASCADE,
  provider VARCHAR(40) DEFAULT 'google_gmail' NOT NULL,
  provider_email VARCHAR(255),
  access_token TEXT NOT NULL,
  refresh_token TEXT,
  scope TEXT,
  expires_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL,
  updated_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL
);

ALTER TABLE public.oauth_tokens ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.oauth_tokens FROM anon, authenticated;

-- ----------------------------------------------------------------------------
-- 9. INTERVIEW PREPARATION SESSIONS & ITEMS
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.interview_prep_sessions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  application_id UUID REFERENCES public.applications(id) ON DELETE SET NULL,
  job_id UUID REFERENCES public.jobs(id) ON DELETE SET NULL,
  target_role VARCHAR(200) NOT NULL,
  company_name VARCHAR(150),
  difficulty VARCHAR(30) DEFAULT 'Mid' NOT NULL,
  missing_skills TEXT[] DEFAULT ARRAY[]::text[] NOT NULL,
  checklist JSONB DEFAULT '{}'::jsonb NOT NULL,
  notes TEXT DEFAULT '' NOT NULL,
  model_used VARCHAR(100),
  created_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL,
  updated_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL
);

CREATE TABLE IF NOT EXISTS public.interview_prep_items (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id UUID NOT NULL REFERENCES public.interview_prep_sessions(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  category VARCHAR(40) NOT NULL,
  difficulty VARCHAR(30) DEFAULT 'Mid' NOT NULL,
  question TEXT NOT NULL,
  suggested_answer TEXT NOT NULL,
  key_points TEXT[] DEFAULT ARRAY[]::text[] NOT NULL,
  user_answer TEXT DEFAULT '' NOT NULL,
  completed BOOLEAN DEFAULT false NOT NULL,
  sort_order INT DEFAULT 0 NOT NULL,
  created_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL,
  updated_at TIMESTAMPTZ DEFAULT TIMEZONE('utc', NOW()) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_prep_sessions_user
  ON public.interview_prep_sessions (user_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_prep_items_session
  ON public.interview_prep_items (session_id, sort_order);

GRANT ALL ON public.interview_prep_sessions TO authenticated;
GRANT ALL ON public.interview_prep_items TO authenticated;

ALTER TABLE public.interview_prep_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.interview_prep_items ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can view own prep sessions" ON public.interview_prep_sessions;
CREATE POLICY "Users can view own prep sessions"
  ON public.interview_prep_sessions FOR SELECT
  TO authenticated
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can insert own prep sessions" ON public.interview_prep_sessions;
CREATE POLICY "Users can insert own prep sessions"
  ON public.interview_prep_sessions FOR INSERT
  TO authenticated
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can update own prep sessions" ON public.interview_prep_sessions;
CREATE POLICY "Users can update own prep sessions"
  ON public.interview_prep_sessions FOR UPDATE
  TO authenticated
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can delete own prep sessions" ON public.interview_prep_sessions;
CREATE POLICY "Users can delete own prep sessions"
  ON public.interview_prep_sessions FOR DELETE
  TO authenticated
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can view own prep items" ON public.interview_prep_items;
CREATE POLICY "Users can view own prep items"
  ON public.interview_prep_items FOR SELECT
  TO authenticated
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can insert own prep items" ON public.interview_prep_items;
CREATE POLICY "Users can insert own prep items"
  ON public.interview_prep_items FOR INSERT
  TO authenticated
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can update own prep items" ON public.interview_prep_items;
CREATE POLICY "Users can update own prep items"
  ON public.interview_prep_items FOR UPDATE
  TO authenticated
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can delete own prep items" ON public.interview_prep_items;
CREATE POLICY "Users can delete own prep items"
  ON public.interview_prep_items FOR DELETE
  TO authenticated
  USING (auth.uid() = user_id);
