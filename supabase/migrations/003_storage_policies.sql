-- ============================================================================
-- CAREERPILOT AI — MIGRATION 003: STORAGE POLICIES
-- Description: Configures the private 'resumes' bucket in Supabase Storage with
--              MIME type filters, 5 MB file size limit, and user folder isolation.
-- Target: Fresh PostgreSQL / Supabase project
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. CREATE OR CONFIGURE PRIVATE 'resumes' BUCKET
-- ----------------------------------------------------------------------------
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
  'resumes',
  'resumes',
  false,
  5242880, -- 5 MB limit
  ARRAY[
    'application/pdf',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'application/msword'
  ]
)
ON CONFLICT (id) DO UPDATE SET
  public = false,
  file_size_limit = 5242880,
  allowed_mime_types = ARRAY[
    'application/pdf',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'application/msword'
  ];

-- ----------------------------------------------------------------------------
-- 2. USER FOLDER ISOLATION POLICIES ON storage.objects
-- Path Convention: resumes/{user_id}/{filename}
-- Enforced via: (storage.foldername(name))[1] = auth.uid()::text
-- ----------------------------------------------------------------------------

DROP POLICY IF EXISTS "Users can view own resumes in storage" ON storage.objects;
CREATE POLICY "Users can view own resumes in storage"
  ON storage.objects FOR SELECT
  TO authenticated
  USING (
    bucket_id = 'resumes' AND
    (storage.foldername(name))[1] = auth.uid()::text
  );

DROP POLICY IF EXISTS "Users can upload own resumes to storage" ON storage.objects;
CREATE POLICY "Users can upload own resumes to storage"
  ON storage.objects FOR INSERT
  TO authenticated
  WITH CHECK (
    bucket_id = 'resumes' AND
    (storage.foldername(name))[1] = auth.uid()::text AND
    (LOWER(storage.extension(name)) IN ('pdf', 'docx', 'doc'))
  );

DROP POLICY IF EXISTS "Users can update own resumes in storage" ON storage.objects;
CREATE POLICY "Users can update own resumes in storage"
  ON storage.objects FOR UPDATE
  TO authenticated
  USING (
    bucket_id = 'resumes' AND
    (storage.foldername(name))[1] = auth.uid()::text
  )
  WITH CHECK (
    bucket_id = 'resumes' AND
    (storage.foldername(name))[1] = auth.uid()::text
  );

DROP POLICY IF EXISTS "Users can delete own resumes from storage" ON storage.objects;
CREATE POLICY "Users can delete own resumes from storage"
  ON storage.objects FOR DELETE
  TO authenticated
  USING (
    bucket_id = 'resumes' AND
    (storage.foldername(name))[1] = auth.uid()::text
  );
