from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# User Profile & Settings
# ---------------------------------------------------------------------------
class ProfileResponse(BaseModel):
    id: str
    full_name: str
    first_name: str
    email: str
    title: str
    phone: Optional[str] = None
    city: str
    state: str
    country_code: str
    initials: str
    plan: str
    preferred_currency: str


class ProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=120)
    title: Optional[str] = Field(default=None, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=20)
    city: Optional[str] = Field(default=None, max_length=80)
    state: Optional[str] = Field(default=None, max_length=80)
    country_code: Optional[str] = Field(default=None, max_length=2)


class UserSettingsResponse(BaseModel):
    user_id: str
    preferred_titles: list[str]
    preferred_locations: list[str]
    work_modes: list[str]
    min_salary: int
    salary_currency: str
    email_digest: str
    notifications: dict[str, bool]
    ai_tone: str
    ai_creativity: int
    require_approval_before_send: bool
    share_anonymized_data: bool
    integrations: dict[str, Any]


class UserSettingsUpdate(BaseModel):
    preferred_titles: Optional[list[str]] = None
    preferred_locations: Optional[list[str]] = None
    work_modes: Optional[list[Literal["Remote", "Hybrid", "On-site"]]] = None
    min_salary: Optional[int] = Field(default=None, ge=0)
    salary_currency: Optional[str] = Field(default=None, max_length=3)
    email_digest: Optional[Literal["Daily", "Weekly", "Off"]] = None
    notifications: Optional[dict[str, bool]] = None
    ai_tone: Optional[Literal["Professional", "Concise", "Warm", "Confident"]] = None
    ai_creativity: Optional[int] = Field(default=None, ge=0, le=100)
    require_approval_before_send: Optional[bool] = None
    share_anonymized_data: Optional[bool] = None


# ---------------------------------------------------------------------------
# Resume Intelligence
# ---------------------------------------------------------------------------
class EducationEntry(BaseModel):
    school: str
    degree: str
    years: str = ""


class ExperienceEntry(BaseModel):
    company: str
    role: str
    years: str = ""
    is_internship: bool = False
    highlights: list[str] = Field(default_factory=list)


class ProjectEntry(BaseModel):
    name: str
    description: str
    stack: list[str] = Field(default_factory=list)


class SkillScore(BaseModel):
    name: str
    level: int
    category: str = "General"


class ATSCriterionBreakdown(BaseModel):
    key: str
    label: str
    weight: float
    score: int
    weighted_contribution: float
    explanation: str
    mode: Literal["job_specific", "generic"] = "generic"


class BulletRewrite(BaseModel):
    before: str
    after: str
    reason: str


class ResumeParsedData(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    links: list[str] = Field(default_factory=list)
    education: list[EducationEntry] = Field(default_factory=list)
    experience: list[ExperienceEntry] = Field(default_factory=list)
    internships: list[ExperienceEntry] = Field(default_factory=list)
    projects: list[ProjectEntry] = Field(default_factory=list)
    technical_skills: list[SkillScore] = Field(default_factory=list)
    soft_skills: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    employment_dates: list[str] = Field(default_factory=list)
    estimated_years_experience: float = 0.0
    detected_sections: list[str] = Field(default_factory=list)


class ResumeAnalysisResponse(BaseModel):
    id: str
    file_name: str
    file_size_bytes: int
    uploaded_at: str
    target_role: Optional[str] = None
    headline: str
    summary: str
    parsed_data: ResumeParsedData
    ats_score: int
    generic_quality_score: int
    job_specific_score: Optional[int] = None
    ats_disclaimer: str
    ats_breakdown: list[ATSCriterionBreakdown]
    compatibility: list[dict[str, Any]]
    coverage: list[dict[str, Any]]
    strengths: list[str]
    improvements: list[str]
    recommendations: list[str]
    recommended_titles: list[str]
    bullet_rewrites: list[BulletRewrite]
    analysis_metadata: dict[str, Any] = Field(default_factory=dict)


class ResumeReanalyzeRequest(BaseModel):
    target_role: Optional[str] = Field(default=None, max_length=200)
    job_description: Optional[str] = Field(default=None, max_length=15000)


# ---------------------------------------------------------------------------
# Jobs & Companies
# ---------------------------------------------------------------------------
class JobResponse(BaseModel):
    id: str
    company_id: Optional[str] = None
    company_name: str
    title: str
    department: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country_code: str
    location_display: str
    work_mode: str
    remote_country_scope: Optional[str] = None
    level: str
    employment_type: str
    min_experience_years: float = 0.0
    max_experience_years: Optional[float] = None
    currency: str = "INR"
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_period: str = "annual"
    salary_is_disclosed: bool = False
    description: str
    responsibilities: list[str] = Field(default_factory=list)
    requirements: list[str] = Field(default_factory=list)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    all_skills: list[str] = Field(default_factory=list)
    source: str
    source_platform: Optional[str] = None
    apply_url: str
    posted_at: str
    posted_days_ago: int
    match_score: int = 0
    semantic_similarity: float = 0.0
    skill_overlap: float = 0.0
    experience_compatibility: float = 0.0
    location_compatibility: float = 0.0
    match_explanation: str = ""
    score_disclaimer: str = "Relevance estimate based on semantic and profile overlap — not a probability of receiving an offer."
    is_saved: bool = False


class JobIngestResponse(BaseModel):
    sources_checked: int
    jobs_fetched: int
    jobs_upserted: int
    jobs_deactivated: int
    embeddings_generated: int
    errors: list[str] = Field(default_factory=list)


class CompanyResponse(BaseModel):
    id: str
    slug: str
    name: str
    tier: str
    industry: str
    size: str
    headquarters_city: str
    headquarters_country: str
    india_locations: list[str] = Field(default_factory=list)
    website_url: str
    careers_url: str
    overview: str
    products: list[str] = Field(default_factory=list)
    role_fit_notes: Optional[str] = None
    interview_stages: list[str] = Field(default_factory=list)
    reported_topics: list[str] = Field(default_factory=list)
    practice_questions: list[str] = Field(default_factory=list)
    is_saved: bool = False
    open_jobs_count: int = 0


# ---------------------------------------------------------------------------
# Applications & Interviews
# ---------------------------------------------------------------------------
ApplicationStatusLiteral = Literal["Saved", "Applied", "Assessment", "Interviewing", "Offer", "Rejected"]


class TimelineEvent(BaseModel):
    id: Optional[str] = None
    date: str
    label: str
    from_status: Optional[str] = None
    to_status: Optional[str] = None


class ApplicationCreate(BaseModel):
    job_id: Optional[str] = None
    company_id: Optional[str] = None
    role_title: str = Field(min_length=1, max_length=200)
    company_name: str = Field(min_length=1, max_length=150)
    status: ApplicationStatusLiteral = "Saved"
    match_score: int = Field(default=0, ge=0, le=100)
    applied_date: Optional[str] = None
    last_contact_date: Optional[str] = None
    next_action: str = Field(default="Tailor resume and apply", max_length=255)
    next_due_date: Optional[str] = None
    application_url: Optional[str] = None
    resume_used_id: Optional[str] = None
    resume_version_name: Optional[str] = None
    notes: str = ""
    recruiter_name: Optional[str] = Field(default=None, max_length=150)
    recruiter_email: Optional[str] = Field(default=None, max_length=255)
    assessment_deadline: Optional[str] = None
    interview_scheduled_at: Optional[str] = None
    follow_up_date: Optional[str] = None


class ApplicationUpdate(BaseModel):
    role_title: Optional[str] = Field(default=None, max_length=200)
    company_name: Optional[str] = Field(default=None, max_length=150)
    status: Optional[ApplicationStatusLiteral] = None
    applied_date: Optional[str] = None
    last_contact_date: Optional[str] = None
    next_action: Optional[str] = Field(default=None, max_length=255)
    next_due_date: Optional[str] = None
    application_url: Optional[str] = None
    resume_used_id: Optional[str] = None
    resume_version_name: Optional[str] = None
    notes: Optional[str] = None
    recruiter_name: Optional[str] = Field(default=None, max_length=150)
    recruiter_email: Optional[str] = Field(default=None, max_length=255)
    assessment_deadline: Optional[str] = None
    interview_scheduled_at: Optional[str] = None
    follow_up_date: Optional[str] = None
    salary_offered: Optional[int] = None


class ApplicationResponse(BaseModel):
    id: str
    user_id: str
    job_id: Optional[str] = None
    company_id: Optional[str] = None
    role_title: str
    company_name: str
    status: ApplicationStatusLiteral
    match_score: int
    applied_date: Optional[str] = None
    last_contact_date: Optional[str] = None
    next_action: str
    next_due_date: Optional[str] = None
    application_url: Optional[str] = None
    resume_used_id: Optional[str] = None
    resume_version_name: Optional[str] = None
    notes: str = ""
    recruiter_name: Optional[str] = None
    recruiter_email: Optional[str] = None
    assessment_deadline: Optional[str] = None
    interview_scheduled_at: Optional[str] = None
    follow_up_date: Optional[str] = None
    salary_offered: Optional[int] = None
    salary_currency: str = "INR"
    timeline: list[TimelineEvent] = Field(default_factory=list)
    created_at: str
    updated_at: str


class InterviewCreate(BaseModel):
    application_id: str
    company_name: str
    role_title: str
    round: str
    interview_date: str
    interview_time: str
    time_zone: str = "Asia/Kolkata"
    format: str = "Google Meet"
    prep_notes: Optional[str] = None


class InterviewResponse(BaseModel):
    id: str
    user_id: str
    application_id: str
    company_name: str
    role_title: str
    round: str
    interview_date: str
    interview_time: str
    time_zone: str
    format: str
    status: str
    prep_notes: Optional[str] = None


# ---------------------------------------------------------------------------
# Recruitment Email Intelligence
# ---------------------------------------------------------------------------
ExtractedCategoryLiteral = Literal[
    "Interview invitation",
    "Online assessment",
    "Application acknowledgement",
    "Recruiter follow-up",
    "Offer",
    "Rejection",
    "Rescheduling",
    "Other",
]


class ExtractedEmailSchema(BaseModel):
    category: ExtractedCategoryLiteral
    company: Optional[str] = None
    job_role: Optional[str] = None
    interview_date: Optional[str] = None
    interview_time: Optional[str] = None
    timezone: Optional[str] = None
    meeting_link: Optional[str] = None
    deadline: Optional[str] = None
    next_action: Optional[str] = None

    @field_validator("meeting_link")
    @classmethod
    def validate_meeting_link(cls, v: Optional[str]) -> Optional[str]:
        if not v:
            return None
        v = v.strip()
        if not (v.startswith("https://") or v.startswith("http://")):
            return None
        return v


class EmailAnalyzeRequest(BaseModel):
    sender_name: Optional[str] = Field(default=None, max_length=150)
    sender_email: Optional[str] = Field(default=None, max_length=255)
    subject: str = Field(min_length=1, max_length=400)
    body: str = Field(min_length=1, max_length=30000)
    received_at: Optional[str] = None


class EmailUpdateRequest(BaseModel):
    priority: Optional[Literal["P1", "P2", "P3", "P4", "P5"]] = None
    category: Optional[str] = None
    unread: Optional[bool] = None
    reviewed: Optional[bool] = None


class EmailConfirmRequest(BaseModel):
    application_id: Optional[str] = None
    create_new_application: bool = False
    apply_stage: Optional[ApplicationStatusLiteral] = None
    schedule_interview: bool = False
    interview_date: Optional[str] = None
    interview_time: Optional[str] = None
    interview_round: Optional[str] = None
    dismiss: bool = False


class EmailResponse(BaseModel):
    id: str
    user_id: str
    sender_name: str
    sender_email: str
    organization: str
    subject: str
    body: str
    summary: str
    received_at: str
    priority: str
    category: str
    reply_required: bool
    deadline_date: Optional[str] = None
    detected_intent: Optional[str] = None
    suggested_next_action: Optional[str] = None
    extracted_dates: list[str] = Field(default_factory=list)
    extracted_json: dict[str, Any] = Field(default_factory=dict)
    related_company_id: Optional[str] = None
    related_application_id: Optional[str] = None
    proposed_application_id: Optional[str] = None
    proposed_stage: Optional[str] = None
    proposed_interview_date: Optional[str] = None
    proposed_interview_time: Optional[str] = None
    confirmation_status: str = "none"
    source: str = "manual"
    unread: bool
    reviewed: bool


# ---------------------------------------------------------------------------
# Outreach
# ---------------------------------------------------------------------------
class OutreachGenerateRequest(BaseModel):
    job_id: Optional[str] = None
    application_id: Optional[str] = None
    reply_to_email_id: Optional[str] = None
    purpose: str = "Recruiter outreach"
    tone: Literal["Professional", "Concise", "Warm", "Confident"] = "Professional"
    recipient_name: Optional[str] = None
    recipient_email: Optional[str] = None


class OutreachSaveRequest(BaseModel):
    job_id: Optional[str] = None
    recipient_email: str = Field(default="", max_length=255)
    recipient_name: Optional[str] = Field(default=None, max_length=120)
    purpose: str = "Recruiter outreach"
    tone: str = "Professional"
    subject: str = Field(min_length=1, max_length=400)
    body: str = Field(min_length=1, max_length=15000)
    rationale: list[str] = Field(default_factory=list)
    status: Literal["Draft", "Approved"] = "Draft"


class OutreachDraftResponse(BaseModel):
    id: str
    user_id: str
    job_id: Optional[str] = None
    recipient_email: str
    recipient_name: Optional[str] = None
    purpose: str
    tone: str
    subject: str
    body: str
    rationale: list[str] = Field(default_factory=list)
    status: str
    model_used: Optional[str] = None
    created_at: str


# ---------------------------------------------------------------------------
# Interview Preparation
# ---------------------------------------------------------------------------
class InterviewPrepGenerateRequest(BaseModel):
    application_id: Optional[str] = None
    job_id: Optional[str] = None
    target_role: Optional[str] = Field(default=None, max_length=200)
    company_name: Optional[str] = Field(default=None, max_length=150)
    job_description: Optional[str] = Field(default=None, max_length=15000)
    difficulty: Literal["Entry", "Mid", "Senior", "Lead"] = "Mid"
    categories: list[Literal["technical", "behavioral", "coding", "system_design"]] = Field(
        default_factory=lambda: ["technical", "behavioral", "coding", "system_design"]
    )


class InterviewPrepItemResponse(BaseModel):
    id: str
    session_id: str
    category: str
    difficulty: str
    question: str
    suggested_answer: str
    key_points: list[str] = Field(default_factory=list)
    user_answer: str = ""
    completed: bool = False
    sort_order: int = 0


class InterviewPrepItemUpdate(BaseModel):
    user_answer: Optional[str] = None
    completed: Optional[bool] = None


class InterviewPrepSessionUpdate(BaseModel):
    checklist: Optional[dict[str, bool]] = None
    notes: Optional[str] = None


class InterviewPrepSessionResponse(BaseModel):
    id: str
    user_id: str
    application_id: Optional[str] = None
    job_id: Optional[str] = None
    target_role: str
    company_name: Optional[str] = None
    difficulty: str
    missing_skills: list[str] = Field(default_factory=list)
    checklist: dict[str, bool] = Field(default_factory=dict)
    notes: str = ""
    model_used: Optional[str] = None
    items: list[InterviewPrepItemResponse] = Field(default_factory=list)
    completed_count: int = 0
    total_count: int = 0
    created_at: str
    updated_at: str


# ---------------------------------------------------------------------------
# Notifications & Dashboard Summary
# ---------------------------------------------------------------------------
class NotificationResponse(BaseModel):
    id: str
    user_id: str
    type: str
    title: str
    description: str
    link: str
    read: bool
    created_at: str


class DashboardSummaryResponse(BaseModel):
    latest_resume: Optional[ResumeAnalysisResponse] = None
    top_jobs: list[JobResponse] = Field(default_factory=list)
    total_jobs_matched: int = 0
    active_applications_count: int = 0
    applications_sent_count: int = 0
    pipeline_counts: dict[str, int] = Field(default_factory=dict)
    upcoming_interviews: list[InterviewResponse] = Field(default_factory=list)
    pending_assessments: list[ApplicationResponse] = Field(default_factory=list)
    follow_up_deadlines: list[ApplicationResponse] = Field(default_factory=list)
    recent_emails: list[EmailResponse] = Field(default_factory=list)
    recruiter_replies_count: int = 0
    reply_needed_count: int = 0
    interview_prep_progress: dict[str, Any] = Field(default_factory=dict)
    activity_30d: list[dict[str, Any]] = Field(default_factory=list)
    unread_notifications_count: int = 0
