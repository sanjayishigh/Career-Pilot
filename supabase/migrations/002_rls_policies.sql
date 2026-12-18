-- ============================================================================
-- CAREERPILOT AI — MIGRATION 002: ROW LEVEL SECURITY (RLS) POLICIES
-- Description: Enables RLS on all 13 domain tables, grants necessary role
--              permissions, and enforces tenant isolation using auth.uid()
--              with strict USING and WITH CHECK clauses.
-- Target: Fresh PostgreSQL / Supabase project
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. SCHEMA & TABLE PERMISSIONS (GRANTS)
-- Ensures authenticated role has table privileges before RLS evaluation.
-- ----------------------------------------------------------------------------
GRANT USAGE ON SCHEMA public TO anon, authenticated;

-- Public tables: read-only for authenticated
GRANT SELECT ON public.companies TO authenticated;
GRANT SELECT ON public.jobs TO authenticated;

-- User-owned tables: full CRUD for authenticated (restricted by RLS)
GRANT ALL ON public.profiles TO authenticated;
GRANT ALL ON public.user_settings TO authenticated;
GRANT ALL ON public.resumes TO authenticated;
GRANT ALL ON public.user_saved_jobs TO authenticated;
GRANT ALL ON public.user_saved_companies TO authenticated;
GRANT ALL ON public.applications TO authenticated;
GRANT ALL ON public.application_timeline TO authenticated;
GRANT ALL ON public.interviews TO authenticated;
GRANT ALL ON public.emails TO authenticated;
GRANT ALL ON public.outreach_drafts TO authenticated;
GRANT ALL ON public.notifications TO authenticated;

-- ----------------------------------------------------------------------------
-- 2. ENABLE ROW LEVEL SECURITY ON ALL DOMAIN TABLES
-- ----------------------------------------------------------------------------
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.companies ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.resumes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_saved_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_saved_companies ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.applications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.application_timeline ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.interviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.emails ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.outreach_drafts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;

-- ----------------------------------------------------------------------------
-- 3. PROFILES POLICIES
-- Creation handled by SECURITY DEFINER trigger. Authenticated users cannot
-- insert arbitrary IDs, and can update only their own profile.
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS "Users can view own profile" ON public.profiles;
CREATE POLICY "Users can view own profile"
  ON public.profiles FOR SELECT
  TO authenticated
  USING (auth.uid() = id);

DROP POLICY IF EXISTS "Users can update own profile" ON public.profiles;
CREATE POLICY "Users can update own profile"
  ON public.profiles FOR UPDATE
  TO authenticated
  USING (auth.uid() = id)
  WITH CHECK (auth.uid() = id);

-- ----------------------------------------------------------------------------
-- 4. USER SETTINGS POLICIES
-- 1:1 user settings table, created by trigger on signup.
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS "Users can view own settings" ON public.user_settings;
CREATE POLICY "Users can view own settings"
  ON public.user_settings FOR SELECT
  TO authenticated
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can insert own settings" ON public.user_settings;
CREATE POLICY "Users can insert own settings"
  ON public.user_settings FOR INSERT
  TO authenticated
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can update own settings" ON public.user_settings;
CREATE POLICY "Users can update own settings"
  ON public.user_settings FOR UPDATE
  TO authenticated
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 5. COMPANIES POLICIES
-- Public read for authenticated users. All writes restricted to backend service_role.
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS "Authenticated users can view verified companies" ON public.companies;
CREATE POLICY "Authenticated users can view verified companies"
  ON public.companies FOR SELECT
  TO authenticated
  USING (true);

-- ----------------------------------------------------------------------------
-- 6. JOBS POLICIES
-- Public read for active vacancies. All writes restricted to backend service_role.
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS "Authenticated users can view active jobs" ON public.jobs;
CREATE POLICY "Authenticated users can view active jobs"
  ON public.jobs FOR SELECT
  TO authenticated
  USING (is_active = true);

-- ----------------------------------------------------------------------------
-- 7. RESUMES POLICIES
-- Complete tenant ownership checks for resume documents.
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS "Users can view own resumes" ON public.resumes;
CREATE POLICY "Users can view own resumes"
  ON public.resumes FOR SELECT
  TO authenticated
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can insert own resumes" ON public.resumes;
CREATE POLICY "Users can insert own resumes"
  ON public.resumes FOR INSERT
  TO authenticated
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can update own resumes" ON public.resumes;
CREATE POLICY "Users can update own resumes"
  ON public.resumes FOR UPDATE
  TO authenticated
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can delete own resumes" ON public.resumes;
CREATE POLICY "Users can delete own resumes"
  ON public.resumes FOR DELETE
  TO authenticated
  USING (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 8. USER SAVED JOBS POLICIES
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS "Users can view own saved jobs" ON public.user_saved_jobs;
CREATE POLICY "Users can view own saved jobs"
  ON public.user_saved_jobs FOR SELECT
  TO authenticated
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can save jobs" ON public.user_saved_jobs;
CREATE POLICY "Users can save jobs"
  ON public.user_saved_jobs FOR INSERT
  TO authenticated
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can remove saved jobs" ON public.user_saved_jobs;
CREATE POLICY "Users can remove saved jobs"
  ON public.user_saved_jobs FOR DELETE
  TO authenticated
  USING (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 9. USER SAVED COMPANIES POLICIES
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS "Users can view own saved companies" ON public.user_saved_companies;
CREATE POLICY "Users can view own saved companies"
  ON public.user_saved_companies FOR SELECT
  TO authenticated
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can save companies" ON public.user_saved_companies;
CREATE POLICY "Users can save companies"
  ON public.user_saved_companies FOR INSERT
  TO authenticated
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can remove saved companies" ON public.user_saved_companies;
CREATE POLICY "Users can remove saved companies"
  ON public.user_saved_companies FOR DELETE
  TO authenticated
  USING (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 10. APPLICATIONS POLICIES (Kanban Tracker)
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS "Users can view own applications" ON public.applications;
CREATE POLICY "Users can view own applications"
  ON public.applications FOR SELECT
  TO authenticated
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can insert own applications" ON public.applications;
CREATE POLICY "Users can insert own applications"
  ON public.applications FOR INSERT
  TO authenticated
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can update own applications" ON public.applications;
CREATE POLICY "Users can update own applications"
  ON public.applications FOR UPDATE
  TO authenticated
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can delete own applications" ON public.applications;
CREATE POLICY "Users can delete own applications"
  ON public.applications FOR DELETE
  TO authenticated
  USING (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 11. APPLICATION TIMELINE POLICIES
-- Enforces ownership strictly through the parent application's user_id.
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS "Users can view own application timeline" ON public.application_timeline;
CREATE POLICY "Users can view own application timeline"
  ON public.application_timeline FOR SELECT
  TO authenticated
  USING (
    EXISTS (
      SELECT 1 FROM public.applications a
      WHERE a.id = application_timeline.application_id
        AND a.user_id = auth.uid()
    )
  );

DROP POLICY IF EXISTS "Users can insert into own application timeline" ON public.application_timeline;
CREATE POLICY "Users can insert into own application timeline"
  ON public.application_timeline FOR INSERT
  TO authenticated
  WITH CHECK (
    EXISTS (
      SELECT 1 FROM public.applications a
      WHERE a.id = application_timeline.application_id
        AND a.user_id = auth.uid()
    )
  );

DROP POLICY IF EXISTS "Users can update own application timeline" ON public.application_timeline;
CREATE POLICY "Users can update own application timeline"
  ON public.application_timeline FOR UPDATE
  TO authenticated
  USING (
    EXISTS (
      SELECT 1 FROM public.applications a
      WHERE a.id = application_timeline.application_id
        AND a.user_id = auth.uid()
    )
  )
  WITH CHECK (
    EXISTS (
      SELECT 1 FROM public.applications a
      WHERE a.id = application_timeline.application_id
        AND a.user_id = auth.uid()
    )
  );

DROP POLICY IF EXISTS "Users can delete own application timeline" ON public.application_timeline;
CREATE POLICY "Users can delete own application timeline"
  ON public.application_timeline FOR DELETE
  TO authenticated
  USING (
    EXISTS (
      SELECT 1 FROM public.applications a
      WHERE a.id = application_timeline.application_id
        AND a.user_id = auth.uid()
    )
  );

-- ----------------------------------------------------------------------------
-- 12. INTERVIEWS POLICIES
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS "Users can view own interviews" ON public.interviews;
CREATE POLICY "Users can view own interviews"
  ON public.interviews FOR SELECT
  TO authenticated
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can insert own interviews" ON public.interviews;
CREATE POLICY "Users can insert own interviews"
  ON public.interviews FOR INSERT
  TO authenticated
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can update own interviews" ON public.interviews;
CREATE POLICY "Users can update own interviews"
  ON public.interviews FOR UPDATE
  TO authenticated
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can delete own interviews" ON public.interviews;
CREATE POLICY "Users can delete own interviews"
  ON public.interviews FOR DELETE
  TO authenticated
  USING (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 13. EMAILS POLICIES (Synced & AI Classified)
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS "Users can view own emails" ON public.emails;
CREATE POLICY "Users can view own emails"
  ON public.emails FOR SELECT
  TO authenticated
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can insert own emails" ON public.emails;
CREATE POLICY "Users can insert own emails"
  ON public.emails FOR INSERT
  TO authenticated
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can update own emails" ON public.emails;
CREATE POLICY "Users can update own emails"
  ON public.emails FOR UPDATE
  TO authenticated
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can delete own emails" ON public.emails;
CREATE POLICY "Users can delete own emails"
  ON public.emails FOR DELETE
  TO authenticated
  USING (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 14. OUTREACH DRAFTS POLICIES
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS "Users can view own outreach drafts" ON public.outreach_drafts;
CREATE POLICY "Users can view own outreach drafts"
  ON public.outreach_drafts FOR SELECT
  TO authenticated
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can insert own outreach drafts" ON public.outreach_drafts;
CREATE POLICY "Users can insert own outreach drafts"
  ON public.outreach_drafts FOR INSERT
  TO authenticated
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can update own outreach drafts" ON public.outreach_drafts;
CREATE POLICY "Users can update own outreach drafts"
  ON public.outreach_drafts FOR UPDATE
  TO authenticated
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can delete own outreach drafts" ON public.outreach_drafts;
CREATE POLICY "Users can delete own outreach drafts"
  ON public.outreach_drafts FOR DELETE
  TO authenticated
  USING (auth.uid() = user_id);

-- ----------------------------------------------------------------------------
-- 15. NOTIFICATIONS POLICIES
-- ----------------------------------------------------------------------------
DROP POLICY IF EXISTS "Users can view own notifications" ON public.notifications;
CREATE POLICY "Users can view own notifications"
  ON public.notifications FOR SELECT
  TO authenticated
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can insert own notifications" ON public.notifications;
CREATE POLICY "Users can insert own notifications"
  ON public.notifications FOR INSERT
  TO authenticated
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can update own notifications" ON public.notifications;
CREATE POLICY "Users can update own notifications"
  ON public.notifications FOR UPDATE
  TO authenticated
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can delete own notifications" ON public.notifications;
CREATE POLICY "Users can delete own notifications"
  ON public.notifications FOR DELETE
  TO authenticated
  USING (auth.uid() = user_id);
