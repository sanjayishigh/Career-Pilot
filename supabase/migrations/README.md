# CareerPilot AI — Database Migrations Guide

This directory contains the production-grade PostgreSQL migrations for CareerPilot AI, engineered specifically for Supabase with an India-first architecture.

---

## Migration Files & Execution Order

Execute the migration scripts in the exact sequence below in the **Supabase Dashboard SQL Editor** (or via the Supabase CLI):

| Sequence | File | Purpose |
|---|---|---|
| **1** | [`001_initial_schema.sql`](./001_initial_schema.sql) | Creates extensions (`uuid-ossp`, `pgcrypto`, `pg_trgm`), custom ENUM types, 13 core domain tables, automated user provisioning trigger (`handle_new_user()`), backfill for pre-existing users, and performance indexes. |
| **2** | [`002_rls_policies.sql`](./002_rls_policies.sql) | Grants schema and table permissions to `authenticated`, enables Row Level Security (RLS) on all 13 tables, and establishes multi-tenant isolation using `auth.uid()` with strict `USING` and `WITH CHECK` clauses. |
| **3** | [`003_storage_policies.sql`](./003_storage_policies.sql) | Configures the private `resumes` storage bucket with MIME type filters (`pdf`, `docx`, `doc`), a 5 MB file size limit, and per-user folder isolation policies (`resumes/{user_id}/{filename}`). |

---

## How to Apply Migrations in Supabase

### Option A: Using the Supabase Dashboard SQL Editor (Recommended)
1. Open your Supabase Project: [https://supabase.com/dashboard](https://supabase.com/dashboard).
2. Navigate to the **SQL Editor** from the left navigation bar.
3. Open or paste [`001_initial_schema.sql`](./001_initial_schema.sql) and click **Run**.
4. Open or paste [`002_rls_policies.sql`](./002_rls_policies.sql) and click **Run**.
5. Open or paste [`003_storage_policies.sql`](./003_storage_policies.sql) and click **Run**.

### Option B: Using the Supabase CLI
```bash
supabase db push
```

---

## Security & Architectural Guarantees

### 1. Automated User Provisioning Trigger
When a user registers or confirms their email via Supabase Auth, the database trigger `on_auth_user_created` automatically invokes `public.handle_new_user()` as a `SECURITY DEFINER` function:
* Inserts a record into `public.profiles` linked to `auth.users.id`.
* Inserts default preferences into `public.user_settings` with India-first defaults:
  * Default Minimum Salary: ₹12,00,000 (`1200000` INR).
  * Default Locations: Bengaluru, Hyderabad, Pune, Remote.
  * Default Currency: `INR`.
* Strict transactional integrity: any profile or settings creation failure propagates to abort the registration transaction, preventing orphaned auth users without profile records.
* Includes an automatic backfill query ensuring any users registered before the trigger are provisioned with profile and settings rows.

### 2. Tenant Isolation & ID Spoofing Prevention
* **Profiles:** Direct client `INSERT` permissions on `public.profiles` are revoked. Updates are strictly constrained to `auth.uid() = id` with matching `WITH CHECK (auth.uid() = id)`.
* **User Tables:** Every mutation (`INSERT`, `UPDATE`) enforces `WITH CHECK (auth.uid() = user_id)`.
* **Application Timeline:** `application_timeline` validates ownership through the parent application across all operations (`SELECT`, `INSERT`, `UPDATE`, `DELETE`):
  ```sql
  EXISTS (
    SELECT 1 FROM public.applications a
    WHERE a.id = application_timeline.application_id
      AND a.user_id = auth.uid()
  )
  ```

### 3. Read-Only Public Catalog & Backend-Only Ingestion
* **Companies & Jobs:** Browsable by authenticated users (`SELECT` allowed).
* **Write Protection:** Client mutations (`INSERT`, `UPDATE`, `DELETE`) are disallowed at both the table grant and RLS levels. Ingestion writes are reserved exclusively for the backend service role.

### 4. Storage Bucket (`resumes`)
* Bucket visibility: `public = false`.
* Upload limit: `5242880` bytes (5 MB).
* Allowed formats: PDF (`.pdf`), Word (`.docx`, `.doc`).
* Folder isolation pattern: `resumes/{user_id}/{filename}` enforced by `(storage.foldername(name))[1] = auth.uid()::text`.

---

## Post-Migration Verification Queries

Run these queries in the Supabase SQL Editor to verify the installation:

```sql
-- 1. Check all 13 tables are created and RLS is enabled
SELECT tablename, rowsecurity 
FROM pg_tables 
WHERE schemaname = 'public' 
ORDER BY tablename;

-- 2. Verify trigger is attached to auth.users
SELECT tgname, relname 
FROM pg_trigger t 
JOIN pg_class c ON t.tgrelid = c.oid 
WHERE tgname = 'on_auth_user_created';

-- 3. Verify private resumes bucket
SELECT id, name, public, file_size_limit 
FROM storage.buckets 
WHERE id = 'resumes';

-- 4. Check table grants for authenticated role
SELECT table_name, privilege_type 
FROM information_schema.role_table_grants 
WHERE grantee = 'authenticated' AND table_schema = 'public' 
ORDER BY table_name, privilege_type;
```
