import { supabase } from "./supabase";
import type {
  AppNotification,
  Application,
  ApplicationStatus,
  Company,
  DashboardSummary,
  Email,
  EmailCategory,
  Interview,
  InterviewPrepItem,
  InterviewPrepSession,
  Job,
  JobIngestResult,
  OutreachDraft,
  Priority,
  ResumeAnalysis,
  UserProfile,
  UserSettings,
} from "./types";

export const API_BASE_URL = (import.meta.env["VITE_API_BASE_URL"] || "http://127.0.0.1:8000").replace(/\/$/, "");

async function getAuthHeaders(includeJson = true): Promise<Record<string, string>> {
  const {
    data: { session },
  } = await supabase.auth.getSession();
  const headers: Record<string, string> = {};
  if (includeJson) headers["Content-Type"] = "application/json";
  if (session?.access_token) {
    headers["Authorization"] = `Bearer ${session.access_token}`;
  }
  return headers;
}

async function apiFetch<T>(path: string, init: RequestInit = {}, includeJson = true): Promise<T> {
  const authHeaders = await getAuthHeaders(includeJson);
  const res = await fetch(`${API_BASE_URL}/api/v1${path}`, {
    ...init,
    headers: {
      ...authHeaders,
      ...(init.headers as Record<string, string> | undefined),
    },
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body?.detail) detail = body.detail;
    } catch {
      /* ignore non-JSON errors */
    }
    throw new Error(detail);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

// Profile & Dashboard
export const getProfile = () => apiFetch<UserProfile>("/profile");
export const updateProfile = (patch: Partial<UserProfile>) =>
  apiFetch<UserProfile>("/profile", { method: "PATCH", body: JSON.stringify(patch) });

export const getDashboardSummary = () => apiFetch<DashboardSummary>("/dashboard/summary");

// Settings
export const getSettings = () => apiFetch<UserSettings>("/settings");
export const updateSettings = (patch: Partial<UserSettings>) =>
  apiFetch<UserSettings>("/settings", { method: "PATCH", body: JSON.stringify(patch) });

// Resumes
export async function uploadResume(
  file: File,
  onProgress: (p: number) => void,
  options?: { targetRole?: string; jobDescription?: string },
): Promise<ResumeAnalysis> {
  const ok = /\.(pdf|docx)$/i.test(file.name) && file.size <= 10 * 1024 * 1024;
  if (!ok) {
    throw new Error("Only PDF or DOCX files up to 10 MB are supported.");
  }

  const form = new FormData();
  form.append("file", file);
  if (options?.targetRole?.trim()) form.append("target_role", options.targetRole.trim());
  if (options?.jobDescription?.trim()) form.append("job_description", options.jobDescription.trim());

  onProgress(25);
  const headers = await getAuthHeaders(false);
  onProgress(55);

  const res = await fetch(`${API_BASE_URL}/api/v1/resumes/upload`, {
    method: "POST",
    headers,
    body: form,
  });
  onProgress(90);

  if (!res.ok) {
    let detail = `Upload failed (${res.status})`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body?.detail) detail = body.detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  onProgress(100);
  return (await res.json()) as ResumeAnalysis;
}

export const getResumeAnalysis = () => apiFetch<ResumeAnalysis | null>("/resumes/current");
export const reanalyzeResume = (targetRole?: string, jobDescription?: string) =>
  apiFetch<ResumeAnalysis>("/resumes/reanalyze", {
    method: "POST",
    body: JSON.stringify({ target_role: targetRole || null, job_description: jobDescription || null }),
  });
export const deleteResume = (id: string) =>
  apiFetch<{ deleted: boolean }>(`/resumes/${id}`, { method: "DELETE" });

// Jobs & Companies
export interface JobQuery {
  q?: string | undefined;
  location?: string | undefined;
  modes?: string[] | undefined;
  level?: string | undefined;
  type?: string | undefined;
  minSalary?: number | undefined;
  maxDays?: number | undefined;
  savedOnly?: boolean | undefined;
  sort?: "match" | "newest" | "relevance" | undefined;
}

export function searchJobs(query: JobQuery): Promise<Job[]> {
  const params = new URLSearchParams();
  if (query.q?.trim()) params.set("q", query.q.trim());
  if (query.location && query.location !== "any") params.set("location", query.location);
  if (query.modes?.length) params.set("modes", query.modes.join(","));
  if (query.level && query.level !== "any") params.set("level", query.level);
  if (query.type && query.type !== "any") params.set("type", query.type);
  if (query.minSalary) params.set("min_salary", String(query.minSalary));
  if (query.maxDays) params.set("max_days", String(query.maxDays));
  if (query.savedOnly) params.set("saved_only", "true");
  if (query.sort) params.set("sort", query.sort);
  const qs = params.toString();
  return apiFetch<Job[]>(`/jobs${qs ? `?${qs}` : ""}`);
}

export const getJobDetails = (id: string) => apiFetch<Job>(`/jobs/${id}`);
export const ingestJobs = (maxSources?: number) =>
  apiFetch<JobIngestResult>(`/jobs/ingest${maxSources ? `?max_sources=${maxSources}` : ""}`, { method: "POST" });
export const toggleSavedJob = (id: string) =>
  apiFetch<{ job_id: string; saved: boolean }>(`/jobs/${id}/save`, { method: "POST" });

export const getCompanies = () => apiFetch<Company[]>("/companies");
export const toggleSavedCompany = (id: string) =>
  apiFetch<{ company_id: string; saved: boolean }>(`/companies/${id}/save`, { method: "POST" });

// Applications & Interviews
export const getApplications = () => apiFetch<Application[]>("/applications");
export const createApplication = (body: {
  job_id?: string | null;
  company_id?: string | null;
  role_title: string;
  company_name: string;
  status?: ApplicationStatus;
  match_score?: number;
  application_url?: string | null;
  next_action?: string;
  next_due_date?: string | null;
  notes?: string;
}) => apiFetch<Application>("/applications", { method: "POST", body: JSON.stringify(body) });

export const updateApplication = (id: string, patch: Partial<Application>) =>
  apiFetch<Application>(`/applications/${id}`, { method: "PATCH", body: JSON.stringify(patch) });

export const deleteApplication = (id: string) =>
  apiFetch<{ deleted: boolean }>(`/applications/${id}`, { method: "DELETE" });

export const getInterviews = () => apiFetch<Interview[]>("/interviews");
export const createInterview = (body: {
  application_id: string;
  company_name: string;
  role_title: string;
  round: string;
  interview_date: string;
  interview_time: string;
  time_zone?: string;
  format?: string;
}) => apiFetch<Interview>("/interviews", { method: "POST", body: JSON.stringify(body) });

// Emails & Gmail OAuth
export const getEmails = () => apiFetch<Email[]>("/emails");
export const analyzeEmail = (body: {
  sender_name?: string;
  sender_email?: string;
  subject: string;
  body: string;
  received_at?: string;
}) => apiFetch<Email>("/emails/analyze", { method: "POST", body: JSON.stringify(body) });

export const classifyEmail = (id: string, patch: { priority?: Priority; category?: EmailCategory; unread?: boolean; reviewed?: boolean }) =>
  apiFetch<Email>(`/emails/${id}`, { method: "PATCH", body: JSON.stringify(patch) });

export const confirmEmailProposal = (
  id: string,
  body: {
    application_id?: string | null;
    create_new_application?: boolean;
    apply_stage?: ApplicationStatus | null;
    schedule_interview?: boolean;
    interview_date?: string | null;
    interview_time?: string | null;
    interview_round?: string | null;
    dismiss?: boolean;
  },
) => apiFetch<Email>(`/emails/${id}/confirm`, { method: "POST", body: JSON.stringify(body) });

export const getGmailAuthUrl = () => apiFetch<{ auth_url: string }>("/emails/gmail/auth-url");
export const syncGmail = () => apiFetch<{ synced: number; skipped_duplicates: number }>("/emails/gmail/sync", { method: "POST" });
export const disconnectGmail = () => apiFetch<{ disconnected: boolean }>("/emails/gmail/disconnect", { method: "DELETE" });

// Outreach
export const listOutreachDrafts = () => apiFetch<OutreachDraft[]>("/outreach/drafts");
export const generateOutreachDraft = (input: {
  job_id?: string | undefined;
  application_id?: string | undefined;
  reply_to_email_id?: string | undefined;
  purpose: string;
  tone: string;
  recipient_name?: string | undefined;
}) =>
  apiFetch<{ subject: string; body: string; rationale: string[]; model_used?: string; target_role?: string; target_company?: string }>(
    "/outreach/generate",
    { method: "POST", body: JSON.stringify(input) },
  );
export const saveOutreachDraft = (body: {
  job_id?: string | null;
  recipient_email: string;
  recipient_name?: string | null;
  purpose: string;
  tone: string;
  subject: string;
  body: string;
  rationale: string[];
  status: "Draft" | "Approved";
}) => apiFetch<OutreachDraft>("/outreach/drafts", { method: "POST", body: JSON.stringify(body) });

// Interview Prep
export const listPrepSessions = () => apiFetch<InterviewPrepSession[]>("/interview-prep/sessions");
export const generatePrepSession = (body: {
  application_id?: string | null;
  job_id?: string | null;
  target_role?: string | null;
  company_name?: string | null;
  job_description?: string | null;
  difficulty: "Entry" | "Mid" | "Senior" | "Lead";
  categories: ("technical" | "behavioral" | "coding" | "system_design")[];
}) => apiFetch<InterviewPrepSession>("/interview-prep/generate", { method: "POST", body: JSON.stringify(body) });

export const updatePrepSession = (sessionId: string, patch: { checklist?: Record<string, boolean>; notes?: string }) =>
  apiFetch<InterviewPrepSession>(`/interview-prep/sessions/${sessionId}`, { method: "PATCH", body: JSON.stringify(patch) });

export const updatePrepItem = (itemId: string, patch: { user_answer?: string; completed?: boolean }) =>
  apiFetch<InterviewPrepItem>(`/interview-prep/items/${itemId}`, { method: "PATCH", body: JSON.stringify(patch) });

// Notifications
export const getNotifications = () => apiFetch<AppNotification[]>("/notifications");
export const markNotification = (id: string, read = true) =>
  apiFetch<{ ok: boolean; read: boolean }>(`/notifications/${id}?read=${read}`, { method: "PATCH" });
export const markAllNotifications = () => apiFetch<{ updated: number }>("/notifications/mark-all-read", { method: "POST" });
