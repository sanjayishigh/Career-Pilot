export type WorkMode = "Remote" | "Hybrid" | "On-site";
export type ExperienceLevel = "Internship" | "Fresher" | "Entry" | "Mid" | "Senior" | "Lead" | "Executive";
export type EmploymentType = "Full-time" | "Part-time" | "Contract" | "Internship";

export interface UserProfile {
  id: string;
  full_name: string;
  first_name: string;
  email: string;
  title: string;
  phone?: string | null;
  city: string;
  state: string;
  country_code: string;
  initials: string;
  plan: string;
  preferred_currency: string;
}

export interface ATSCriterionBreakdown {
  key: string;
  label: string;
  weight: number;
  score: number;
  weighted_contribution: number;
  explanation: string;
  mode: "job_specific" | "generic";
}

export interface ResumeAnalysis {
  id: string;
  file_name: string;
  file_size_bytes: number;
  uploaded_at: string;
  target_role?: string | null;
  headline: string;
  summary: string;
  parsed_data: {
    name?: string | null;
    email?: string | null;
    phone?: string | null;
    links: string[];
    education: { school: string; degree: string; years: string }[];
    experience: { company: string; role: string; years: string; is_internship?: boolean; highlights: string[] }[];
    internships: { company: string; role: string; years: string; is_internship?: boolean; highlights: string[] }[];
    projects: { name: string; description: string; stack: string[] }[];
    technical_skills: { name: string; level: number; category: string }[];
    soft_skills: string[];
    certifications: string[];
    achievements: string[];
    employment_dates: string[];
    estimated_years_experience: number;
    detected_sections: string[];
  };
  ats_score: number;
  generic_quality_score: number;
  job_specific_score?: number | null;
  ats_disclaimer: string;
  ats_breakdown: ATSCriterionBreakdown[];
  compatibility: { label: string; score: number; weight?: number }[];
  coverage: { area: string; score: number }[];
  strengths: string[];
  improvements: string[];
  recommendations: string[];
  recommended_titles: string[];
  bullet_rewrites: { before: string; after: string; reason: string }[];
  analysis_metadata: Record<string, unknown>;
}

export interface Job {
  id: string;
  company_id?: string | null;
  company_name: string;
  title: string;
  department?: string | null;
  city?: string | null;
  state?: string | null;
  country_code: string;
  location_display: string;
  work_mode: WorkMode;
  remote_country_scope?: string | null;
  level: ExperienceLevel;
  employment_type: EmploymentType;
  min_experience_years: number;
  max_experience_years?: number | null;
  currency: string;
  salary_min?: number | null;
  salary_max?: number | null;
  salary_period: string;
  salary_is_disclosed: boolean;
  description: string;
  responsibilities: string[];
  requirements: string[];
  matched_skills: string[];
  missing_skills: string[];
  all_skills: string[];
  source: string;
  source_platform?: string | null;
  apply_url: string;
  posted_at: string;
  posted_days_ago: number;
  match_score: number;
  semantic_similarity: number;
  skill_overlap: number;
  experience_compatibility: number;
  location_compatibility: number;
  match_explanation: string;
  score_disclaimer: string;
  is_saved: boolean;
}

export interface JobIngestResult {
  sources_checked: number;
  jobs_fetched: number;
  jobs_upserted: number;
  jobs_deactivated: number;
  embeddings_generated: number;
  errors: string[];
}

export interface Company {
  id: string;
  slug: string;
  name: string;
  tier: string;
  industry: string;
  size: string;
  headquarters_city: string;
  headquarters_country: string;
  india_locations: string[];
  website_url: string;
  careers_url: string;
  overview: string;
  products: string[];
  role_fit_notes?: string | null;
  interview_stages: string[];
  reported_topics: string[];
  practice_questions: string[];
  is_saved: boolean;
  open_jobs_count: number;
}

export type Priority = "P1" | "P2" | "P3" | "P4" | "P5";
export type EmailCategory =
  | "Recruiters"
  | "Interview Invitations"
  | "Offers"
  | "Rejections"
  | "Deadlines"
  | "General Personal"
  | "Other";

export interface Email {
  id: string;
  user_id: string;
  sender_name: string;
  sender_email: string;
  organization: string;
  subject: string;
  body: string;
  summary: string;
  received_at: string;
  priority: Priority;
  category: EmailCategory;
  reply_required: boolean;
  deadline_date?: string | null;
  detected_intent?: string | null;
  suggested_next_action?: string | null;
  extracted_dates: string[];
  extracted_json: {
    category?: string;
    company?: string | null;
    job_role?: string | null;
    interview_date?: string | null;
    interview_time?: string | null;
    timezone?: string | null;
    meeting_link?: string | null;
    deadline?: string | null;
    next_action?: string | null;
  };
  related_company_id?: string | null;
  related_application_id?: string | null;
  proposed_application_id?: string | null;
  proposed_stage?: ApplicationStatus | null;
  proposed_interview_date?: string | null;
  proposed_interview_time?: string | null;
  confirmation_status: string;
  source: string;
  unread: boolean;
  reviewed: boolean;
}

export type ApplicationStatus =
  | "Saved"
  | "Applied"
  | "Assessment"
  | "Interviewing"
  | "Offer"
  | "Rejected";

export interface Application {
  id: string;
  user_id: string;
  job_id?: string | null;
  company_id?: string | null;
  role_title: string;
  company_name: string;
  status: ApplicationStatus;
  match_score: number;
  applied_date?: string | null;
  last_contact_date?: string | null;
  next_action: string;
  next_due_date?: string | null;
  application_url?: string | null;
  resume_used_id?: string | null;
  resume_version_name?: string | null;
  notes: string;
  recruiter_name?: string | null;
  recruiter_email?: string | null;
  assessment_deadline?: string | null;
  interview_scheduled_at?: string | null;
  follow_up_date?: string | null;
  salary_offered?: number | null;
  salary_currency: string;
  timeline: { id?: string; date: string; label: string; from_status?: string | null; to_status?: string | null }[];
  created_at: string;
  updated_at: string;
}

export interface Interview {
  id: string;
  user_id: string;
  application_id: string;
  company_name: string;
  role_title: string;
  round: string;
  interview_date: string;
  interview_time: string;
  time_zone: string;
  format: string;
  status: "Upcoming" | "Completed" | "Cancelled" | string;
  prep_notes?: string | null;
}

export type NotificationType =
  | "Recruiter reply"
  | "Interview"
  | "Deadline"
  | "Follow-up"
  | "Status change"
  | "System";

export interface AppNotification {
  id: string;
  user_id: string;
  type: NotificationType;
  title: string;
  description: string;
  link: string;
  read: boolean;
  created_at: string;
}

export interface UserSettings {
  user_id: string;
  preferred_titles: string[];
  preferred_locations: string[];
  work_modes: WorkMode[];
  min_salary: number;
  salary_currency: string;
  email_digest: "Daily" | "Weekly" | "Off";
  notifications: Record<string, boolean>;
  ai_tone: "Professional" | "Concise" | "Warm" | "Confident";
  ai_creativity: number;
  require_approval_before_send: boolean;
  share_anonymized_data: boolean;
  integrations: { gmail?: boolean; gmail_email?: string | null; calendar?: boolean };
}

export interface OutreachDraft {
  id: string;
  user_id: string;
  job_id?: string | null;
  recipient_email: string;
  recipient_name?: string | null;
  purpose: string;
  tone: string;
  subject: string;
  body: string;
  rationale: string[];
  status: string;
  model_used?: string | null;
  created_at: string;
}

export interface InterviewPrepItem {
  id: string;
  session_id: string;
  category: "technical" | "behavioral" | "coding" | "system_design";
  difficulty: string;
  question: string;
  suggested_answer: string;
  key_points: string[];
  user_answer: string;
  completed: boolean;
  sort_order: number;
}

export interface InterviewPrepSession {
  id: string;
  user_id: string;
  application_id?: string | null;
  job_id?: string | null;
  target_role: string;
  company_name?: string | null;
  difficulty: string;
  missing_skills: string[];
  checklist: Record<string, boolean>;
  notes: string;
  model_used?: string | null;
  items: InterviewPrepItem[];
  completed_count: number;
  total_count: number;
  created_at: string;
  updated_at: string;
}

export interface DashboardSummary {
  latest_resume: ResumeAnalysis | null;
  top_jobs: Job[];
  total_jobs_matched: number;
  active_applications_count: number;
  applications_sent_count: number;
  pipeline_counts: Record<string, number>;
  upcoming_interviews: Interview[];
  pending_assessments: Application[];
  follow_up_deadlines: Application[];
  recent_emails: Email[];
  recruiter_replies_count: number;
  reply_needed_count: number;
  interview_prep_progress: {
    sessions_count: number;
    total_items: number;
    completed_items: number;
    completion_pct: number;
  };
  activity_30d: { date: string; applied: number; replies: number }[];
  unread_notifications_count: number;
}
